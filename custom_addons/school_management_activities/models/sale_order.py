# -*- coding: utf-8 -*-

from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    school_activity_registration_id = fields.Many2one(
        'school.activity.registration',
        string='Activity Registration',
        copy=False,
        index=True,
        ondelete='set null',
    )
