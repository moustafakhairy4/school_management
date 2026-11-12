# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SchoolTeachingAssignment(models.Model):
    _name = 'school.teaching.assignment'
    _description = 'Teacher Subject Class Assignment'
    _order = 'class_id, subject_id'
    _check_company_auto = True

    name = fields.Char(compute='_compute_name', store=True)
    school_id = fields.Many2one(
        'school.school',
        required=True,
        ondelete='cascade',
        check_company=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    class_id = fields.Many2one(
        'school.class',
        required=True,
        ondelete='cascade',
        check_company=True,
        domain="[('school_id', '=', school_id)]",
    )
    subject_id = fields.Many2one(
        'school.subject',
        required=True,
        ondelete='restrict',
        check_company=True,
        domain="[('school_id', '=', school_id)]",
    )
    teacher_id = fields.Many2one(
        'school.teacher',
        required=True,
        ondelete='restrict',
        check_company=True,
        domain="[('school_id', '=', school_id)]",
    )
    academic_year_id = fields.Many2one(
        related='class_id.academic_year_id',
        store=True,
        readonly=True,
    )
    active = fields.Boolean(default=True)

    _sql_constraints = [
        (
            'class_subject_uniq',
            'unique(class_id, subject_id)',
            'A subject can only have one teacher assignment per class.',
        ),
    ]

    @api.depends('class_id', 'subject_id', 'teacher_id')
    def _compute_name(self):
        for assignment in self:
            assignment.name = '%s / %s / %s' % (
                assignment.class_id.name or '',
                assignment.subject_id.name or '',
                assignment.teacher_id.name or '',
            )

    @api.onchange('class_id')
    def _onchange_class_id(self):
        if self.class_id:
            self.school_id = self.class_id.school_id

    @api.constrains('class_id', 'subject_id', 'school_id')
    def _check_subject_in_grade(self):
        for assignment in self:
            if assignment.class_id.school_id != assignment.school_id:
                raise ValidationError('Class must belong to the selected school.')
            grade_subjects = assignment.class_id.grade_level_id.subject_ids
            if grade_subjects and assignment.subject_id not in grade_subjects:
                raise ValidationError(
                    'Subject "%s" is not part of grade "%s".'
                    % (assignment.subject_id.name, assignment.class_id.grade_level_id.name)
                )
