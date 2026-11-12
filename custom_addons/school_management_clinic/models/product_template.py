# -*- coding: utf-8 -*-

from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_school_medical_supply = fields.Boolean(
        string='School Medical Supply',
        help='Mark products that can be consumed during school doctor visits '
             '(medicines, bandages, first-aid items, etc.).',
    )


class ProductProduct(models.Model):
    _inherit = 'product.product'

    is_school_medical_supply = fields.Boolean(
        related='product_tmpl_id.is_school_medical_supply',
        store=True,
        readonly=False,
    )
