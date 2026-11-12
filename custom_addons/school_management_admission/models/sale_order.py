# -*- coding: utf-8 -*-

from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    school_admission_id = fields.Many2one(
        'school.admission',
        string='School Admission',
        copy=False,
        ondelete='set null',
        index=True,
    )
    school_admission_student_id = fields.Many2one(
        'school.admission.student',
        string='Admission Student',
        copy=False,
        ondelete='set null',
        index=True,
    )
    school_fee_type = fields.Selection(
        [
            ('admission', 'Admission Fees'),
            ('subscription', 'Optional Subscription'),
        ],
        string='School Fee Type',
        copy=False,
        index=True,
        help='Admission fee order vs recurring optional service subscription.',
    )

    @api.model
    def _school_ensure_partner_sale_ready(self, partner):
        """Fill partner fields required by local sale confirmation rules."""
        partner = partner.commercial_partner_id
        updates = {}
        seq = self.env['ir.sequence'].sudo().search([('code', '=', 'customer.number')], limit=1)
        prefix = (seq.prefix or '') if seq else ''
        if prefix and (not partner.ref or not str(partner.ref).startswith(prefix)):
            padding = seq.padding or 7
            updates['ref'] = '%s%s' % (prefix, str(partner.id).zfill(padding))
        if not partner.property_payment_term_id:
            term = self.env.ref('account.account_payment_term_immediate', raise_if_not_found=False)
            if not term:
                term = self.env['account.payment.term'].search([], limit=1)
            if term:
                updates['property_payment_term_id'] = term.id
        if updates:
            partner.sudo().write(updates)
        return partner

    @api.model
    def _school_sale_order_extra_vals(self, partner):
        """Extra vals so school fee orders confirm cleanly in this environment."""
        partner = self._school_ensure_partner_sale_ready(partner)
        vals = {}
        if partner.property_payment_term_id:
            vals['payment_term_id'] = partner.property_payment_term_id.id
        analytic = False
        if hasattr(type(self), '_get_analytic_account'):
            analytic = self._get_analytic_account(partner)
        if not analytic:
            analytic = self.env['account.analytic.account'].search([], limit=1)
        if analytic:
            vals['analytic_account_id'] = analytic.id
        return vals
