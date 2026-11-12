# -*- coding: utf-8 -*-

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    school_library_borrow_days = fields.Integer(
        string='Default Borrow Days',
        config_parameter='school_management_library.borrow_days',
        default=14,
    )
    school_library_max_active_borrows = fields.Integer(
        string='Max Active Borrows per Student',
        config_parameter='school_management_library.max_active_borrows',
        default=5,
    )
    school_library_fine_per_day = fields.Float(
        string='Late Fine per Day',
        config_parameter='school_management_library.fine_per_day',
        help='Charged per day a book is returned late. 0 disables fines.',
    )
    school_library_lost_book_fee = fields.Float(
        string='Lost Book Fee',
        config_parameter='school_management_library.lost_book_fee',
    )
