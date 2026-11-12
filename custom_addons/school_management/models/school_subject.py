# -*- coding: utf-8 -*-

from odoo import fields, models


class SchoolSubject(models.Model):
    _name = 'school.subject'
    _description = 'Subject'
    _order = 'name'
    _check_company_auto = True

    name = fields.Char(required=True)
    code = fields.Char(required=True)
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
    active = fields.Boolean(default=True)
    description = fields.Text()
    teacher_ids = fields.Many2many(
        'school.teacher',
        'school_teacher_subject_rel',
        'subject_id',
        'teacher_id',
        string='Teachers',
    )

    _sql_constraints = [
        (
            'code_school_uniq',
            'unique(school_id, code)',
            'Subject code must be unique per school.',
        ),
    ]
