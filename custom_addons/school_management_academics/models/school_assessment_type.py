# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolAssessmentType(models.Model):
    _name = 'school.assessment.type'
    _description = 'Assessment Type'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    code = fields.Char()
    sequence = fields.Integer(default=10)
    weight = fields.Float(
        default=1.0,
        help='Relative weight in the term grade. Weights are normalized per subject, '
             'so 20/30/50 and 2/3/5 give the same result.',
    )
    active = fields.Boolean(default=True)

    @api.constrains('weight')
    def _check_weight(self):
        for assessment_type in self:
            if assessment_type.weight < 0:
                raise ValidationError(_('Assessment weight cannot be negative.'))
