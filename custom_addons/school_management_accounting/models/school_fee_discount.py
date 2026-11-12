# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolFeeDiscount(models.Model):
    _name = 'school.fee.discount'
    _description = 'School Fee Discount Rule'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    discount_type = fields.Selection(
        [
            ('sibling', 'Sibling'),
            ('staff', 'Staff Child'),
            ('scholarship', 'Scholarship'),
            ('other', 'Other'),
        ],
        required=True,
        default='sibling',
        help='Sibling rules are applied automatically based on the number of enrolled '
             'siblings. All other types apply only to students they are assigned to.',
    )
    school_id = fields.Many2one(
        'school.school',
        help='Leave empty to apply in every school.',
    )
    fee_type_tuition = fields.Boolean(string='Tuition', default=True)
    fee_type_bus = fields.Boolean(string='Bus Fee')
    fee_type_other = fields.Boolean(string='Other Fees')
    sibling_position = fields.Integer(
        default=2,
        help='Applies to the Nth enrolled child of the same family and every younger one '
             '(siblings are ranked oldest first).',
    )
    compute_mode = fields.Selection(
        [('percentage', 'Percentage'), ('fixed', 'Fixed Amount')],
        default='percentage',
        required=True,
    )
    percentage = fields.Float()
    fixed_amount = fields.Monetary()
    currency_id = fields.Many2one(
        'res.currency',
        default=lambda self: self.env.company.currency_id,
        required=True,
    )
    student_ids = fields.Many2many(
        'school.student',
        'school_fee_discount_student_rel',
        'discount_id',
        'student_id',
        string='Beneficiaries',
    )
    date_start = fields.Date(string='Valid From')
    date_end = fields.Date(string='Valid Until')

    @api.constrains('percentage', 'fixed_amount', 'compute_mode', 'sibling_position', 'discount_type')
    def _check_values(self):
        for rule in self:
            if rule.compute_mode == 'percentage' and not 0 < rule.percentage <= 100:
                raise ValidationError(_('Discount percentage must be between 0 and 100.'))
            if rule.compute_mode == 'fixed' and rule.fixed_amount <= 0:
                raise ValidationError(_('Fixed discount must be greater than zero.'))
            if rule.discount_type == 'sibling' and rule.sibling_position < 2:
                raise ValidationError(_('Sibling discounts start from the second child.'))

    def _matches_fee_type(self, fee_type):
        self.ensure_one()
        return bool(self['fee_type_%s' % fee_type]) if fee_type else False

    @api.model
    def _get_applicable(self, student, fee_type, date=None):
        date = date or fields.Date.context_today(self)
        rules = self.search([
            '|', ('school_id', '=', False), ('school_id', '=', student.school_id.id),
            '|', ('date_start', '=', False), ('date_start', '<=', date),
            '|', ('date_end', '=', False), ('date_end', '>=', date),
        ])
        rank = student._get_sibling_rank()
        applicable = self.browse()
        for rule in rules.filtered(lambda r: r._matches_fee_type(fee_type)):
            if rule.discount_type == 'sibling':
                if rank >= rule.sibling_position:
                    applicable |= rule
            elif student in rule.student_ids:
                applicable |= rule
        sibling_rules = applicable.filtered(lambda r: r.discount_type == 'sibling')
        if len(sibling_rules) > 1:
            best = max(sibling_rules, key=lambda r: r.sibling_position)
            applicable -= sibling_rules - best
        return applicable

    def _compute_discount(self, amount):
        self.ensure_one()
        if self.compute_mode == 'percentage':
            return self.currency_id.round(amount * self.percentage / 100.0)
        return min(self.fixed_amount, amount)


class SchoolFeeDiscountLine(models.Model):
    _name = 'school.fee.discount.line'
    _description = 'Applied Fee Discount'
    _rec_name = 'discount_id'

    fee_id = fields.Many2one('school.fee', required=True, ondelete='cascade')
    discount_id = fields.Many2one('school.fee.discount', required=True, ondelete='restrict')
    discount_type = fields.Selection(related='discount_id.discount_type')
    currency_id = fields.Many2one(related='fee_id.currency_id')
    amount = fields.Monetary(required=True)
