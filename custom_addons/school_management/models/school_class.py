# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SchoolClass(models.Model):
    _name = 'school.class'
    _description = 'School Class'
    _order = 'name'
    _check_company_auto = True

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    school_id = fields.Many2one(
        'school.school',
        required=True,
        ondelete='restrict',
        check_company=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    academic_year_id = fields.Many2one(
        'school.academic.year',
        required=True,
        ondelete='restrict',
        domain="[('school_id', '=', school_id)]",
    )
    grade_level_id = fields.Many2one(
        'school.grade.level',
        required=True,
        ondelete='restrict',
        domain="[('school_id', '=', school_id)]",
    )
    homeroom_teacher_id = fields.Many2one(
        'school.teacher',
        string='Homeroom Teacher',
        domain="[('school_id', '=', school_id)]",
    )
    active = fields.Boolean(default=True)
    max_students = fields.Integer(default=30)
    student_ids = fields.One2many('school.student', 'class_id', string='Students')
    student_count = fields.Integer(compute='_compute_student_count')
    seats_available = fields.Integer(compute='_compute_student_count')
    is_full = fields.Boolean(compute='_compute_student_count')
    subject_ids = fields.Many2many(
        related='grade_level_id.subject_ids',
        string='Subjects',
    )
    teaching_assignment_ids = fields.One2many(
        'school.teaching.assignment',
        'class_id',
        string='Teaching Assignments',
    )
    timetable_ids = fields.One2many(
        'school.timetable',
        'class_id',
        string='Timetables',
    )

    _sql_constraints = [
        (
            'code_year_uniq',
            'unique(school_id, academic_year_id, code)',
            'Class code must be unique per school and academic year.',
        ),
        (
            'max_students_positive',
            'CHECK(max_students > 0)',
            'Class capacity must be greater than zero.',
        ),
    ]

    @api.depends('student_ids', 'max_students')
    def _compute_student_count(self):
        for school_class in self:
            count = len(school_class.student_ids)
            school_class.student_count = count
            school_class.seats_available = max(school_class.max_students - count, 0)
            school_class.is_full = count >= school_class.max_students

    def has_available_seat(self):
        self.ensure_one()
        return self.seats_available > 0

    @api.constrains('academic_year_id', 'grade_level_id', 'school_id')
    def _check_school_consistency(self):
        for school_class in self:
            if school_class.academic_year_id.school_id != school_class.school_id:
                raise ValidationError('Academic year must belong to the same school.')
            if school_class.grade_level_id.school_id != school_class.school_id:
                raise ValidationError('Grade level must belong to the same school.')

    @api.constrains('student_ids', 'max_students')
    def _check_capacity(self):
        for school_class in self:
            if len(school_class.student_ids) > school_class.max_students:
                raise ValidationError(
                    'Class "%s" exceeds capacity (%s).'
                    % (school_class.name, school_class.max_students)
                )

    def action_view_students(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Students',
            'res_model': 'school.student',
            'view_mode': 'tree,form',
            'domain': [('class_id', '=', self.id)],
            'context': {
                'default_class_id': self.id,
                'default_school_id': self.school_id.id,
                'default_grade_level_id': self.grade_level_id.id,
            },
        }
