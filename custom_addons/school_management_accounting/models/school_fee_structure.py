# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SchoolFeeStructure(models.Model):
    _name = 'school.fee.structure'
    _description = 'School Fee Structure'
    _order = 'name'
    _check_company_auto = True

    name = fields.Char(required=True)
    fee_type = fields.Selection(
        [
            ('tuition', 'Tuition'),
            ('bus', 'Bus Fee'),
            ('other', 'Other'),
        ],
        default='tuition',
        required=True,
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
    grade_level_id = fields.Many2one(
        'school.grade.level',
        domain="[('school_id', '=', school_id)]",
        check_company=True,
    )
    academic_year_id = fields.Many2one(
        'school.academic.year',
        domain="[('school_id', '=', school_id)]",
    )
    product_id = fields.Many2one(
        'product.product',
        string='Fee Product',
        required=True,
        domain="[('type', '=', 'service')]",
    )
    amount_total = fields.Monetary(required=True)
    currency_id = fields.Many2one(
        'res.currency',
        default=lambda self: self.env.company.currency_id,
        required=True,
    )
    payment_term_id = fields.Many2one(
        'account.payment.term',
        string='Payment Terms',
        check_company=True,
        help='Standard Odoo payment terms assigned on the sales order. '
             'Use multiple due dates on the payment term for installment schedules.',
    )
    active = fields.Boolean(default=True)
    description = fields.Text()

    @api.constrains('amount_total')
    def _check_amounts(self):
        for structure in self:
            if structure.amount_total <= 0:
                raise ValidationError('Fee amount must be greater than zero.')
