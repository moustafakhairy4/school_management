# -*- coding: utf-8 -*-

from odoo import api, fields, models


class SchoolSchool(models.Model):
    _name = 'school.school'
    _description = 'School / Training Center'
    _order = 'name'
    _check_company_auto = True

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    active = fields.Boolean(default=True)
    street = fields.Char()
    city = fields.Char()
    phone = fields.Char()
    email = fields.Char()
    student_ids = fields.One2many('school.student', 'school_id', string='Students')
    teacher_ids = fields.One2many('school.teacher', 'school_id', string='Teachers')
    class_ids = fields.One2many('school.class', 'school_id', string='Classes')
    grade_level_ids = fields.One2many(
        'school.grade.level',
        'school_id',
        string='Grade Levels',
    )
    student_count = fields.Integer(compute='_compute_counts')
    teacher_count = fields.Integer(compute='_compute_counts')
    class_count = fields.Integer(compute='_compute_counts')
    grade_level_count = fields.Integer(compute='_compute_counts')

    _sql_constraints = [
        (
            'code_company_uniq',
            'unique(company_id, code)',
            'School code must be unique per company.',
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals.setdefault('company_id', self.env.company.id)
        schools = super().create(vals_list)
        # Skip during XML data load so demo grade xmlids can be created explicitly.
        if not self.env.context.get('install_mode'):
            GradeLevel = self.env['school.grade.level']
            for school in schools:
                GradeLevel._create_default_grades_for_school(school)
        return schools

    @api.depends('student_ids', 'teacher_ids', 'class_ids', 'grade_level_ids')
    def _compute_counts(self):
        for school in self:
            school.student_count = len(school.student_ids)
            school.teacher_count = len(school.teacher_ids)
            school.class_count = len(school.class_ids)
            school.grade_level_count = len(school.grade_level_ids)

    def action_view_students(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Students',
            'res_model': 'school.student',
            'view_mode': 'tree,form',
            'domain': [('school_id', '=', self.id)],
            'context': {'default_school_id': self.id},
        }

    def action_view_teachers(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Teachers',
            'res_model': 'school.teacher',
            'view_mode': 'tree,form',
            'domain': [('school_id', '=', self.id)],
            'context': {'default_school_id': self.id},
        }

    def action_view_classes(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Classes',
            'res_model': 'school.class',
            'view_mode': 'tree,form',
            'domain': [('school_id', '=', self.id)],
            'context': {'default_school_id': self.id},
        }

    def action_view_grades(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Grade Levels',
            'res_model': 'school.grade.level',
            'view_mode': 'tree,form',
            'domain': [('school_id', '=', self.id)],
            'context': {
                'default_school_id': self.id,
                'default_company_id': self.company_id.id,
            },
        }
