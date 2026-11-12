# -*- coding: utf-8 -*-

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    school_auto_portal_user = fields.Boolean(
        string='Auto-create Parent Portal Users',
        config_parameter='school.auto_portal_user',
        default=True,
        help='When a parent is linked to a student, create a portal user if the parent has an email.',
    )
    school_auto_portal_invite = fields.Boolean(
        string='Send Portal Invitation Email',
        config_parameter='school.auto_portal_invite',
        default=True,
        help='Send the standard portal welcome email when a parent portal user is created.',
    )
    school_clinic_portal_privacy = fields.Boolean(
        string='Clinic Portal Privacy',
        config_parameter='school.clinic_portal_privacy',
        default=True,
        help='Hide diagnosis, treatment notes and medical supplies from the parent portal.',
    )
    school_send_payment_links = fields.Boolean(
        string='Send Payment Links Automatically',
        config_parameter='school.send_payment_links',
        default=True,
        help='Email parents a portal payment link when admission or trip fee orders are created.',
    )
