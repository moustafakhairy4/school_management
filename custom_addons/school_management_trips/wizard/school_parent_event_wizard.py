# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SchoolParentEventWizard(models.TransientModel):
    _name = 'school.parent.event.wizard'
    _description = 'Bulk Parent Event Notification'
    _rec_name = 'trip_id'

    school_id = fields.Many2one('school.school', required=True)
    class_ids = fields.Many2many(
        'school.class',
        string='Classes',
        domain="[('school_id', '=', school_id)]",
    )
    student_ids = fields.Many2many(
        'school.student',
        string='Students',
        domain="[('school_id', '=', school_id), ('state', '=', 'enrolled')]",
    )
    trip_id = fields.Many2one('school.trip', string='Related Trip')
    subject = fields.Char(required=True)
    body = fields.Html(required=True)
    parent_count = fields.Integer(compute='_compute_recipients')
    recipient_ids = fields.Many2many(
        'res.partner',
        string='Recipients',
        compute='_compute_recipients',
    )

    @api.depends('school_id', 'class_ids', 'student_ids')
    def _compute_recipients(self):
        ParentRelation = self.env['school.parent.relation']
        for wizard in self:
            students = wizard.student_ids
            if wizard.class_ids:
                students |= self.env['school.student'].search([
                    ('class_id', 'in', wizard.class_ids.ids),
                    ('state', '=', 'enrolled'),
                ])
            if not students and wizard.school_id and not wizard.class_ids and not wizard.student_ids:
                students = self.env['school.student'].search([
                    ('school_id', '=', wizard.school_id.id),
                    ('state', '=', 'enrolled'),
                ])
            parents = ParentRelation.search([
                ('student_id', 'in', students.ids),
            ]).mapped('parent_id').filtered('email')
            wizard.recipient_ids = parents
            wizard.parent_count = len(parents)

    @api.onchange('school_id')
    def _onchange_school_id(self):
        self.class_ids = False
        self.student_ids = False

    def action_send(self):
        self.ensure_one()
        if not self.recipient_ids:
            raise UserError(_('No parent email recipients found for the selected criteria.'))
        template = self.env.ref(
            'school_management_trips.email_template_parent_bulk_event',
            raise_if_not_found=False,
        )
        Mail = self.env['mail.mail'].sudo()
        mails = self.env['mail.mail']
        for parent in self.recipient_ids:
            if template:
                mail_id = template.send_mail(
                    self.id,
                    force_send=False,
                    email_values={
                        'email_to': parent.email,
                        'recipient_ids': [],
                        'subject': self.subject,
                        'body_html': self.body,
                    },
                )
                mails |= Mail.browse(mail_id)
            else:
                mails |= Mail.create({
                    'subject': self.subject,
                    'body_html': self.body,
                    'email_to': parent.email,
                    'auto_delete': True,
                })
        if mails:
            mails.send()
        if self.trip_id:
            self.trip_id.message_post(
                body=_('Bulk event sent to %s parents.') % len(self.recipient_ids)
            )
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Events Sent'),
                'message': _('%s parents notified by email.') % len(self.recipient_ids),
                'type': 'success',
                'sticky': False,
            },
        }
