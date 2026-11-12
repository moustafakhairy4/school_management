# -*- coding: utf-8 -*-

from odoo import http, _
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.http import request

from odoo.addons.portal.controllers.portal import CustomerPortal, pager as portal_pager


class SchoolTripsPortal(CustomerPortal):

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'school_trip_count' in counters:
            trips = self._get_parent_trips()
            values['school_trip_count'] = len(trips)
        return values

    def _get_parent_students(self):
        partner = request.env.user.partner_id
        Student = request.env['school.student']
        if not Student.check_access_rights('read', raise_exception=False):
            return Student.browse()
        return Student.search([
            ('parent_relation_ids.parent_id', 'child_of', partner.commercial_partner_id.id),
        ])

    def _get_parent_trips(self):
        students = self._get_parent_students()
        class_ids = students.mapped('class_id').ids
        Trip = request.env['school.trip']
        if not class_ids or not Trip.check_access_rights('read', raise_exception=False):
            return Trip.browse()
        return Trip.search([
            ('state', '=', 'published'),
            ('class_ids', 'in', class_ids),
        ], order='date_start asc')

    def _get_accessible_trip(self, trip_id):
        trip = request.env['school.trip'].browse(trip_id).exists()
        if not trip or trip not in self._get_parent_trips():
            raise AccessError(_("You do not have access to this trip."))
        return trip

    def _eligible_children_for_trip(self, trip):
        students = self._get_parent_students()
        return students.filtered(
            lambda s: s.class_id in trip.class_ids and s.state == 'enrolled'
        )

    @http.route(['/my/trips', '/my/trips/page/<int:page>'], type='http', auth='user', website=True)
    def portal_my_trips(self, page=1, **kw):
        trips = self._get_parent_trips()
        step = self._items_per_page
        pager_values = portal_pager(
            url='/my/trips',
            total=len(trips),
            page=page,
            step=step,
        )
        trips_page = trips[pager_values['offset']:pager_values['offset'] + step]
        values = self._prepare_portal_layout_values()
        values.update({
            'trips': trips_page,
            'page_name': 'school_trips',
            'pager': pager_values,
            'default_url': '/my/trips',
        })
        return request.render('school_management_trips.portal_my_trips', values)

    @http.route(['/my/trips/<int:trip_id>'], type='http', auth='user', website=True, methods=['GET', 'POST'])
    def portal_my_trip(self, trip_id, **post):
        try:
            trip = self._get_accessible_trip(trip_id)
        except (AccessError, MissingError):
            return request.redirect('/my/trips')

        children = self._eligible_children_for_trip(trip)
        parent = request.env.user.partner_id
        existing = request.env['school.trip.registration'].search([
            ('trip_id', '=', trip.id),
            ('student_id', 'in', children.ids),
            ('parent_id', 'child_of', parent.commercial_partner_id.id),
        ])
        existing_by_student = {r.student_id.id: r for r in existing}
        error = None
        success = None

        if request.httprequest.method == 'POST':
            try:
                if not trip.is_registration_open():
                    raise UserError(_('Registration for this trip is closed.'))
                selected_ids = request.httprequest.form.getlist('student_ids')
                selected_ids = [int(x) for x in selected_ids]
                if not selected_ids:
                    raise UserError(_('Select at least one child to register.'))
                if not post.get('consent_accepted'):
                    raise UserError(_('You must accept the trip consent / terms.'))
                allowed = children.filtered(lambda s: s.id in selected_ids)
                if len(allowed) != len(selected_ids):
                    raise AccessError(_('Invalid student selection.'))
                created = request.env['school.trip.registration']
                for student in allowed:
                    reg = existing_by_student.get(student.id)
                    if reg and reg.state == 'approved':
                        continue
                    if not reg:
                        reg = request.env['school.trip.registration'].create({
                            'trip_id': trip.id,
                            'student_id': student.id,
                            'parent_id': parent.id,
                            'consent_accepted': True,
                        })
                    else:
                        reg.consent_accepted = True
                    reg.action_approve()
                    created |= reg
                if not created:
                    raise UserError(_('Selected children are already approved for this trip.'))
                return request.redirect('/my/trips/%s?success=1' % trip.id)
            except (AccessError, UserError, ValidationError, ValueError) as exc:
                error = str(exc)

        if request.params.get('success'):
            success = _('Registration approved successfully. Paid trips create a sales order for payment.')

        values = self._prepare_portal_layout_values()
        values.update({
            'trip': trip,
            'children': children,
            'existing_by_student': existing_by_student,
            'page_name': 'school_trip',
            'error': error,
            'success': success,
            'registration_open': trip.is_registration_open(),
        })
        return request.render('school_management_trips.portal_my_trip', values)
