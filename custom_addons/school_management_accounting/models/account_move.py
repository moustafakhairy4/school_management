# -*- coding: utf-8 -*-

from odoo import models


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _invoice_paid_hook(self):
        res = super()._invoice_paid_hook()
        fees = self.mapped('invoice_line_ids.sale_line_ids.order_id.school_fee_id')
        if fees:
            fees._sync_payment_state()
        return res
