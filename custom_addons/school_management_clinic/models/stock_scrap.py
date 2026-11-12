# -*- coding: utf-8 -*-

from odoo import fields, models


class StockScrap(models.Model):
    _inherit = 'stock.scrap'

    school_doctor_visit_id = fields.Many2one(
        'school.doctor.visit',
        string='School Doctor Visit',
        index=True,
        copy=False,
        ondelete='set null',
    )
