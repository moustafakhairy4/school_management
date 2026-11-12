# -*- coding: utf-8 -*-

from odoo import api, fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    school_id = fields.Many2one(
        'school.school',
        string='Preferred School',
        help='Default school used by the school switcher and admission forms.',
        domain="[('company_id', 'in', company_ids)]",
    )
    school_ids = fields.Many2many(
        'school.school',
        'res_users_school_school_rel',
        'user_id',
        'school_id',
        string='Restricted to Schools',
        help='When set, school users only see records of these schools. '
             'Leave empty to access every school of the allowed companies.',
    )

    @property
    def SELF_READABLE_FIELDS(self):
        return super().SELF_READABLE_FIELDS + ['school_id', 'school_ids']

    @property
    def SELF_WRITEABLE_FIELDS(self):
        return super().SELF_WRITEABLE_FIELDS + ['school_id']

    @api.model_create_multi
    def create(self, vals_list):
        users = super().create(vals_list)
        if any(vals.get('school_ids') for vals in vals_list):
            self.env.registry.clear_cache()
        return users

    def write(self, vals):
        res = super().write(vals)
        if 'school_ids' in vals:
            # Record rules are cached per user; school restrictions change their domain.
            self.env.registry.clear_cache()
        return res
