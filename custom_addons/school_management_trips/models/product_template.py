# -*- coding: utf-8 -*-

from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_school_trip_fee = fields.Boolean(
        string='School Trip Fee',
        help='Product used as fee for paid school trips.',
    )
