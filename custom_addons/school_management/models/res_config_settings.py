# -*- coding: utf-8 -*-

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    module_school_management_admission = fields.Boolean(string='Admissions')
    module_school_management_accounting = fields.Boolean(string='Fees & Bus')
    module_school_management_clinic = fields.Boolean(string='Clinic')
    module_school_management_portal = fields.Boolean(string='Parent Portal')
    module_school_management_trips = fields.Boolean(string='Trips / Events')
    module_school_management_legal = fields.Boolean(string='Legal')
    module_school_management_library = fields.Boolean(string='Library')
    module_school_management_admission_ai = fields.Boolean(
        string='Admission AI Import',
    )
