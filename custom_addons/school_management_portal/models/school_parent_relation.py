# -*- coding: utf-8 -*-

from odoo import api, models


class SchoolParentRelation(models.Model):
    _inherit = 'school.parent.relation'

    @api.model_create_multi
    def create(self, vals_list):
        relations = super().create(vals_list)
        relations._school_maybe_grant_portal_access()
        return relations

    def write(self, vals):
        res = super().write(vals)
        if 'parent_id' in vals:
            self._school_maybe_grant_portal_access()
        return res

    def _school_maybe_grant_portal_access(self):
        if not self.env['res.partner']._school_auto_portal_enabled():
            return self.env['res.users']
        parents = self.mapped('parent_id').filtered('email')
        return self.env['res.partner'].school_ensure_portal_users(parents)
