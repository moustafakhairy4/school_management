# -*- coding: utf-8 -*-

from odoo import fields, models


class SchoolLegalCaseType(models.Model):
    _name = 'school.legal.case.type'
    _description = 'Legal Case Type'
    _order = 'sequence, name'

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    party_type = fields.Selection(
        [
            ('student', 'Student'),
            ('teacher', 'Teacher'),
            ('both', 'Student & Teacher'),
        ],
        default='both',
        required=True,
        string='Applies To',
    )
    severity_default = fields.Selection(
        [
            ('low', 'Low'),
            ('medium', 'Medium'),
            ('high', 'High'),
            ('critical', 'Critical'),
        ],
        default='medium',
        required=True,
    )
    active = fields.Boolean(default=True)
    description = fields.Text()

    _sql_constraints = [
        ('code_uniq', 'unique(code)', 'Case type code must be unique.'),
    ]
