# -*- coding: utf-8 -*-

from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    school_student_id = fields.Many2one(
        'school.student',
        string='Student',
        copy=False,
        ondelete='set null',
        index=True,
        help='Student this next-year tuition order was created for.',
    )
    school_academic_year_id = fields.Many2one(
        'school.academic.year',
        string='Academic Year',
        copy=False,
        ondelete='set null',
        index=True,
        help='Academic year billed by this next-year tuition order.',
    )
