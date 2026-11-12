# -*- coding: utf-8 -*-

import logging

from odoo import api, fields, models
from odoo.tools.mail import email_normalize

_logger = logging.getLogger(__name__)


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # Students whose contact is this partner. Used by the portal record rule
    # school_partner_portal_student_rule (school.student _inherits res.partner,
    # so a parent must also be allowed to read the child's contact).
    school_student_ids = fields.One2many('school.student', 'partner_id', string='School Students')

    def _school_auto_portal_enabled(self):
        return self.env['ir.config_parameter'].sudo().get_param(
            'school.auto_portal_user', 'True'
        ) == 'True'

    def _school_auto_portal_invite_enabled(self):
        return self.env['ir.config_parameter'].sudo().get_param(
            'school.auto_portal_invite', 'True'
        ) == 'True'

    def school_ensure_portal_user(self, send_invite=None):
        """Create a portal user for this parent partner when missing."""
        self.ensure_one()
        if send_invite is None:
            send_invite = self._school_auto_portal_invite_enabled()

        email = email_normalize(self.email or '')
        if not email:
            return self.env['res.users']

        if email_normalize(self.email) != email:
            self.sudo().write({'email': email})

        Users = self.env['res.users'].with_context(active_test=False).sudo()
        user = Users.search([('partner_id', '=', self.id)], limit=1)
        if not user:
            conflict = Users.search([('login', '=', email)], limit=1)
            if conflict:
                # Login already belongs to another partner — do not hijack
                return self.env['res.users']

        group_portal = self.env.ref('base.group_portal')
        group_public = self.env.ref('base.group_public')

        if user:
            vals = {}
            if not user.active:
                vals['active'] = True
            if not user.has_group('base.group_portal') and not user.has_group('base.group_user'):
                vals['groups_id'] = [(4, group_portal.id), (3, group_public.id)]
            if vals:
                user.write(vals)
            return user

        company = self.company_id or self.env.company
        user = Users.with_context(no_reset_password=True)._create_user_from_template({
            'name': self.name,
            'email': email,
            'login': email,
            'partner_id': self.id,
            'company_id': company.id,
            'company_ids': [(6, 0, company.ids)],
        })
        user.write({
            'active': True,
            'groups_id': [(4, group_portal.id), (3, group_public.id)],
        })
        self.sudo().signup_prepare()
        if send_invite:
            try:
                self._school_send_portal_invite(user)
            except Exception:
                _logger.exception(
                    'Could not send school portal invite to partner %s', self.id
                )
        return user

    def _school_send_portal_invite(self, user):
        """Send the standard portal welcome mail via portal.wizard.user."""
        self.ensure_one()
        template = self.env.ref(
            'portal.mail_template_data_portal_welcome',
            raise_if_not_found=False,
        )
        if not template or not user:
            return False

        wizard = self.env['portal.wizard'].sudo().create({
            'partner_ids': [(6, 0, self.ids)],
        })
        wizard_user = wizard.user_ids.filtered(lambda u: u.partner_id == self)[:1]
        if not wizard_user:
            wizard.unlink()
            return False

        lang = user.lang or self.env.user.lang
        partner = user.partner_id
        portal_url = partner.with_context(
            signup_force_type_in_url='',
            lang=lang,
        )._get_signup_url_for_action()[partner.id]
        partner.signup_prepare()
        try:
            template.with_context(
                dbname=self._cr.dbname,
                portal_url=portal_url,
                lang=lang,
            ).send_mail(wizard_user.id, force_send=False)
        finally:
            wizard.unlink()
        return True

    @api.model
    def school_ensure_portal_users(self, partners, send_invite=None):
        users = self.env['res.users']
        for partner in partners:
            users |= partner.school_ensure_portal_user(send_invite=send_invite)
        return users
