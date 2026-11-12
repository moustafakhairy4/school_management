# -*- coding: utf-8 -*-

from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_school_admission_fee = fields.Boolean(
        string='School Admission Fee',
        help='When checked, this product can be selected on admissions and academic year fee plans.',
    )
