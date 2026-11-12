# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolGradeScale(models.Model):
    _name = 'school.grade.scale'
    _description = 'Grade Scale'
    _order = 'sequence, name'

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    school_id = fields.Many2one(
        'school.school',
        help='Leave empty to share the scale across all schools.',
    )
    pass_percentage = fields.Float(default=50.0)
    line_ids = fields.One2many('school.grade.scale.line', 'scale_id', string='Bands')
    active = fields.Boolean(default=True)

    def get_band(self, percentage):
        """Return the band matching a percentage (0-100), highest threshold first."""
        self.ensure_one()
        for line in self.line_ids.sorted('min_percentage', reverse=True):
            if percentage >= line.min_percentage:
                return line
        return self.env['school.grade.scale.line']


class SchoolGradeScaleLine(models.Model):
    _name = 'school.grade.scale.line'
    _description = 'Grade Scale Band'
    _order = 'min_percentage desc'

    scale_id = fields.Many2one('school.grade.scale', required=True, ondelete='cascade')
    name = fields.Char(string='Grade', required=True, help='e.g. A+, B, Excellent')
    min_percentage = fields.Float(required=True)
    gpa_points = fields.Float(string='GPA Points')
    description = fields.Char()

    @api.constrains('min_percentage')
    def _check_min_percentage(self):
        for line in self:
            if not 0 <= line.min_percentage <= 100:
                raise ValidationError(_('Band thresholds must be between 0 and 100.'))
