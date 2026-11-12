# -*- coding: utf-8 -*-

from odoo import _, http
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.http import request

from odoo.addons.portal.controllers.portal import CustomerPortal


class SchoolActivitiesPortal(CustomerPortal):

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'school_activity_count' in counters:
            values['school_activity_count'] = len(self._get_parent_activities())
        return values

    def _get_activity_children(self):
        partner = request.env.user.partner_id.commercial_partner_id
        return request.env['school.student'].sudo().search([
            ('parent_relation_ids.parent_id', 'child_of', partner.id),
            ('state', '=', 'enrolled'),
        ])

    def _get_parent_activities(self):
        children = self._get_activity_children()
        if not children:
            return request.env['school.activity']
        return request.env['school.activity'].sudo().search([
            ('school_id', 'in', children.mapped('school_id').ids),
            ('state', 'in', ('open', 'running')),
        ], order='date_start')

    @http.route(['/my/activities'], type='http', auth='user', website=True)
    def portal_my_activities(self, **kw):
        children = self._get_activity_children()
        registrations = request.env['school.activity.registration'].sudo().search([
            ('student_id', 'in', children.ids),
            ('state', '!=', 'cancelled'),
        ])
        values = self._prepare_portal_layout_values()
        values.update({
            'activities': self._get_parent_activities(),
            'registrations': registrations,
            'page_name': 'school_activities',
        })
        return request.render('school_management_activities.portal_my_activities', values)

    @http.route(['/my/activities/<int:activity_id>'], type='http', auth='user', website=True,
                methods=['GET', 'POST'])
    def portal_my_activity(self, activity_id, **post):
        activity = request.env['school.activity'].sudo().browse(activity_id).exists()
        if not activity or activity not in self._get_parent_activities():
            return request.redirect('/my/activities')
        parent = request.env.user.partner_id
        children = self._get_activity_children().filtered(
            lambda s: not activity.check_student_eligibility(s)
        )
        Registration = request.env['school.activity.registration'].sudo()
        existing = {
            r.student_id.id: r for r in Registration.search([
                ('activity_id', '=', activity.id),
                ('student_id', 'in', children.ids),
            ])
        }
        error = success = None
        if request.httprequest.method == 'POST':
            try:
                if not activity.is_registration_open():
                    raise UserError(_('Registration for this activity is closed.'))
                selected = [int(x) for x in request.httprequest.form.getlist('student_ids')]
                students = children.filtered(lambda s: s.id in selected)
                if not selected or len(students) != len(selected):
                    raise UserError(_('Select at least one of your children.'))
                if activity.consent_text and not post.get('consent_accepted'):
                    raise UserError(_('Please accept the consent / terms.'))
                for student in students:
                    registration = existing.get(student.id)
                    if registration and registration.state in ('confirmed', 'waitlisted'):
                        continue
                    vals = {'consent_accepted': bool(post.get('consent_accepted'))}
                    if registration:
                        registration.action_reset_draft()
                        registration.write(vals)
                    else:
                        registration = Registration.create(dict(
                            vals, activity_id=activity.id, student_id=student.id, parent_id=parent.id,
                        ))
                    if activity.requires_medical_clearance and not registration.medical_clearance:
                        registration.message_post(body=_('Awaiting medical clearance before confirmation.'))
                        continue
                    registration.action_confirm()
                return request.redirect('/my/activities/%s?success=1' % activity.id)
            except (AccessError, MissingError, UserError, ValidationError, ValueError) as exc:
                error = str(exc)
        if request.params.get('success'):
            success = _('Thank you! Confirmed registrations of paid activities receive a payment link by email.')
        values = self._prepare_portal_layout_values()
        values.update({
            'activity': activity,
            'children': children,
            'existing': existing,
            'error': error,
            'success': success,
            'registration_open': activity.is_registration_open(),
            'page_name': 'school_activity',
        })
        return request.render('school_management_activities.portal_my_activity', values)
