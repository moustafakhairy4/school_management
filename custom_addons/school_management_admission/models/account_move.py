# -*- coding: utf-8 -*-

from odoo import models


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _invoice_paid_hook(self):
        res = super()._invoice_paid_hook()
        admissions = self.env['school.admission']
        for move in self.filtered(lambda m: m.move_type == 'out_invoice'):
            orders = move.line_ids.sale_line_ids.order_id
            for order in orders.filtered('school_admission_id'):
                admission = order.school_admission_id
                if admission.state == 'fee_pending' and admission._is_fee_fully_paid():
                    admissions |= admission
        if admissions:
            admissions.action_mark_paid()
        return res
