# -*- coding: utf-8 -*-

from odoo import api, fields, models

# Kindergarten (2) + Primary (6) + Secondary (3)
DEFAULT_GRADE_LEVELS = [
    {'name': 'Kindergarten (1)', 'code': 'KG1', 'stage': 'kindergarten', 'sequence': 10},
    {'name': 'Kindergarten (2)', 'code': 'KG2', 'stage': 'kindergarten', 'sequence': 20},
    {'name': 'Primary 1', 'code': 'P1', 'stage': 'primary', 'sequence': 30},
    {'name': 'Primary 2', 'code': 'P2', 'stage': 'primary', 'sequence': 40},
    {'name': 'Primary 3', 'code': 'P3', 'stage': 'primary', 'sequence': 50},
    {'name': 'Primary 4', 'code': 'P4', 'stage': 'primary', 'sequence': 60},
    {'name': 'Primary 5', 'code': 'P5', 'stage': 'primary', 'sequence': 70},
    {'name': 'Primary 6', 'code': 'P6', 'stage': 'primary', 'sequence': 80},
    {'name': 'Secondary 1', 'code': 'S1', 'stage': 'secondary', 'sequence': 90},
    {'name': 'Secondary 2', 'code': 'S2', 'stage': 'secondary', 'sequence': 100},
    {'name': 'Secondary 3', 'code': 'S3', 'stage': 'secondary', 'sequence': 110},
]


class SchoolGradeLevel(models.Model):
    _name = 'school.grade.level'
    _description = 'Grade Level'
    _order = 'sequence, name'
    _check_company_auto = True

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    stage = fields.Selection(
        [
            ('kindergarten', 'Kindergarten'),
            ('primary', 'Primary'),
            ('secondary', 'Secondary'),
        ],
        required=True,
        default='primary',
        index=True,
    )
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

    @api.model
    def _prepare_default_grade_vals(self, school):
        """Return vals list for the standard school grade structure."""
        return [
            {
                'name': grade['name'],
                'code': grade['code'],
                'stage': grade['stage'],
                'sequence': grade['sequence'],
                'school_id': school.id,
                'company_id': school.company_id.id,
            }
            for grade in DEFAULT_GRADE_LEVELS
        ]

    @api.model
    def _create_default_grades_for_school(self, school):
        """Create KG/Primary/Secondary grades when the school has none yet."""
        if not school or school.grade_level_ids:
            return self.browse()
        return self.create(self._prepare_default_grade_vals(school))

    subject_line_ids = fields.One2many(
        'school.grade.subject',
        'grade_level_id',
        string='Subject Lines',
    )
    subject_ids = fields.Many2many(
        'school.subject',
        string='Subjects',
        compute='_compute_subject_ids',
    )

    _sql_constraints = [
        (
            'code_school_uniq',
            'unique(school_id, code)',
            'Grade level code must be unique per school.',
        ),
    ]

    @api.depends('subject_line_ids.subject_id')
    def _compute_subject_ids(self):
        for grade in self:
            grade.subject_ids = grade.subject_line_ids.mapped('subject_id')


class SchoolGradeSubject(models.Model):
    _name = 'school.grade.subject'
    _description = 'Subject in Grade Level'
    _rec_name = 'subject_id'
    _order = 'sequence, id'

    grade_level_id = fields.Many2one(
        'school.grade.level',
        required=True,
        ondelete='cascade',
    )
    subject_id = fields.Many2one('school.subject', required=True, ondelete='restrict')
    sequence = fields.Integer(default=10)
    hours_per_week = fields.Float(default=1.0)
    school_id = fields.Many2one(
        related='grade_level_id.school_id',
        store=True,
        readonly=True,
    )

    _sql_constraints = [
        (
            'grade_subject_uniq',
            'unique(grade_level_id, subject_id)',
            'A subject can only be assigned once to a grade level.',
        ),
    ]
