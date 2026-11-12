# -*- coding: utf-8 -*-

from odoo import api, fields, models


class SchoolStudent(models.Model):
    _inherit = 'school.student'

    bus_application_ids = fields.One2many(
        'school.bus.application',
        'student_id',
        string='Bus Applications',
    )
    bus_application_count = fields.Integer(compute='_compute_bus_application_count')
    fee_ids = fields.One2many('school.fee', 'student_id', string='Fees')
    fee_discount_ids = fields.Many2many(
        'school.fee.discount',
        'school_fee_discount_student_rel',
        'student_id',
        'discount_id',
        string='Fee Discounts',
        domain=[('discount_type', '!=', 'sibling')],
        help='Scholarships, staff-child and other personal discounts. '
             'Sibling discounts are applied automatically.',
    )
    fee_balance = fields.Monetary(
        compute='_compute_fee_balance',
        currency_field='fee_currency_id',
        string='Outstanding Fees',
    )
    fee_currency_id = fields.Many2one(
        'res.currency',
        compute='_compute_fee_balance',
    )

    def _compute_bus_application_count(self):
        for student in self:
            student.bus_application_count = len(student.bus_application_ids)

    @api.depends('fee_ids.amount_residual', 'fee_ids.state')
    def _compute_fee_balance(self):
        for student in self:
            fees = student.fee_ids.filtered(lambda f: f.state in ('open', 'partial'))
            student.fee_balance = sum(fees.mapped('amount_residual'))
            student.fee_currency_id = student.company_id.currency_id or self.env.company.currency_id

    def _get_sibling_rank(self):
        """1 for the oldest enrolled child of the family, 2 for the next one, ..."""
        self.ensure_one()
        family = (self | self.sibling_ids).filtered(
            lambda s: s.state == 'enrolled' or s == self
        )
        ordered = family.sorted(
            lambda s: (s.birth_date or fields.Date.today(), s.id)
        )
        return list(ordered).index(self) + 1

    def action_view_bus_applications(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Bus Applications',
            'res_model': 'school.bus.application',
            'view_mode': 'tree,form',
            'domain': [('student_id', '=', self.id)],
            'context': {
                'default_student_id': self.id,
            },
        }

    def action_apply_bus_route(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Apply for Bus',
            'res_model': 'school.bus.application',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_student_id': self.id,
            },
        }
