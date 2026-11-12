# -*- coding: utf-8 -*-

from odoo import http, _
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.http import request

from odoo.addons.portal.controllers.portal import CustomerPortal, pager as portal_pager


class SchoolParentPortal(CustomerPortal):

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        partner = request.env.user.partner_id
        if 'school_student_count' in counters:
            students = self._get_parent_students()
            values['school_student_count'] = len(students)
        if 'school_request_count' in counters:
            Request = request.env['school.parent.request']
            values['school_request_count'] = Request.search_count([
                ('parent_id', 'child_of', partner.commercial_partner_id.id),
            ]) if Request.check_access_rights('read', raise_exception=False) else 0
        return values

    def _get_parent_requests(self, student=None):
        partner = request.env.user.partner_id
        domain = [('parent_id', 'child_of', partner.commercial_partner_id.id)]
        if student:
            domain.append(('student_id', '=', student.id))
        return request.env['school.parent.request'].search(domain, order='id desc')

    def _get_accessible_request(self, request_id):
        parent_request = request.env['school.parent.request'].browse(request_id).exists()
        if not parent_request or parent_request not in self._get_parent_requests():
            raise AccessError(_("You do not have access to this request."))
        return parent_request

    def _request_type_selection(self):
        return request.env['school.parent.request']._fields['request_type'].selection

    def _get_parent_students(self):
        partner = request.env.user.partner_id
        Student = request.env['school.student']
        if not Student.check_access_rights('read', raise_exception=False):
            return Student.browse()
        return Student.search([
            ('parent_relation_ids.parent_id', 'child_of', partner.commercial_partner_id.id),
        ])

    @staticmethod
    def _staff_names(staff):
        """Map teacher/doctor ids to their names for portal templates.

        school.teacher and school.doctor delegate `name` to hr.employee
        (_inherits), and portal users may not read employees at all, so
        `record.teacher_id.name` raises AccessError in a portal page. Only the
        name is read with sudo; nothing else of the employee is exposed.
        """
        return {member.id: member.name for member in staff.sudo()}

    def _get_accessible_student(self, student_id):
        student = request.env['school.student'].browse(student_id).exists()
        if not student or student not in self._get_parent_students():
            raise AccessError(_("You do not have access to this student."))
        return student

    @http.route(['/my/students', '/my/students/page/<int:page>'], type='http', auth='user', website=True)
    def portal_my_students(self, page=1, **kw):
        students = self._get_parent_students()
        step = self._items_per_page
        pager_values = portal_pager(
            url='/my/students',
            total=len(students),
            page=page,
            step=step,
        )
        students_page = students[pager_values['offset']:pager_values['offset'] + step]
        values = self._prepare_portal_layout_values()
        values.update({
            'students': students_page,
            'page_name': 'school_students',
            'pager': pager_values,
            'default_url': '/my/students',
        })
        return request.render('school_management_portal.portal_my_students', values)

    @http.route(['/my/students/<int:student_id>'], type='http', auth='user', website=True)
    def portal_my_student(self, student_id, **kw):
        try:
            student = self._get_accessible_student(student_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        values = self._prepare_portal_layout_values()
        values.update({
            'student': student,
            'page_name': 'school_student',
        })
        return request.render('school_management_portal.portal_my_student', values)

    @http.route(['/my/students/<int:student_id>/exams'], type='http', auth='user', website=True)
    def portal_my_student_exams(self, student_id, **kw):
        try:
            student = self._get_accessible_student(student_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        exams = request.env['school.exam'].search([
            ('result_ids.student_id', '=', student.id),
            ('state', 'in', ('done', 'sent')),
        ], order='exam_date desc')
        exam_rows = []
        for exam in exams:
            result = exam.result_ids.filtered(lambda r: r.student_id == student)[:1]
            exam_rows.append({
                'exam': exam,
                'result': result,
            })
        values = self._prepare_portal_layout_values()
        values.update({
            'student': student,
            'exam_rows': exam_rows,
            'teacher_names': self._staff_names(exams.teacher_id),
            'page_name': 'school_exams',
        })
        return request.render('school_management_portal.portal_my_student_exams', values)

    @http.route(['/my/students/<int:student_id>/grades'], type='http', auth='user', website=True)
    def portal_my_student_grades(self, student_id, **kw):
        try:
            student = self._get_accessible_student(student_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        results = request.env['school.exam.result'].search([
            ('student_id', '=', student.id),
            ('exam_id.state', 'in', ('done', 'sent')),
        ], order='create_date desc')
        values = self._prepare_portal_layout_values()
        values.update({
            'student': student,
            'results': results,
            'page_name': 'school_grades',
        })
        return request.render('school_management_portal.portal_my_student_grades', values)

    @http.route(['/my/students/<int:student_id>/fees'], type='http', auth='user', website=True)
    def portal_my_student_fees(self, student_id, **kw):
        try:
            student = self._get_accessible_student(student_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        fees = request.env['school.fee'].search([
            ('student_id', '=', student.id),
        ], order='id desc')
        values = self._prepare_portal_layout_values()
        values.update({
            'student': student,
            'fees': fees,
            # Portal users cannot read account.payment.term; show its name only.
            'payment_term_names': {
                term.id: term.display_name for term in fees.payment_term_id.sudo()
            },
            'page_name': 'school_fees',
        })
        return request.render('school_management_portal.portal_my_student_fees', values)

    @http.route(['/my/students/<int:student_id>/attendance'], type='http', auth='user', website=True)
    def portal_my_student_attendance(self, student_id, **kw):
        try:
            student = self._get_accessible_student(student_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        lines = request.env['school.attendance.line'].search([
            ('student_id', '=', student.id),
            ('sheet_id.state', '=', 'done'),
        ], order='date desc', limit=60)
        values = self._prepare_portal_layout_values()
        values.update({
            'student': student,
            'attendance_lines': lines,
            'page_name': 'school_attendance',
        })
        return request.render('school_management_portal.portal_my_student_attendance', values)

    @http.route(['/my/students/<int:student_id>/clinic'], type='http', auth='user', website=True)
    def portal_my_student_clinic(self, student_id, **kw):
        try:
            student = self._get_accessible_student(student_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        visits = request.env['school.doctor.visit'].search([
            ('student_id', '=', student.id),
            ('state', 'in', ('confirmed', 'done')),
        ], order='visit_date desc')
        clinic_privacy = request.env['ir.config_parameter'].sudo().get_param(
            'school.clinic_portal_privacy', 'True'
        ) == 'True'
        values = self._prepare_portal_layout_values()
        values.update({
            'student': student,
            'clinic_visits': visits,
            'doctor_names': self._staff_names(visits.doctor_id),
            'clinic_privacy': clinic_privacy,
            'page_name': 'school_clinic',
        })
        return request.render('school_management_portal.portal_my_student_clinic', values)

    @http.route(['/my/students/<int:student_id>/timetable'], type='http', auth='user', website=True)
    def portal_my_student_timetable(self, student_id, **kw):
        try:
            student = self._get_accessible_student(student_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        Timetable = request.env['school.timetable']
        timetables = Timetable.search([
            ('class_id', '=', student.class_id.id),
            ('active', '=', True),
        ]) if student.class_id else Timetable.browse()
        values = self._prepare_portal_layout_values()
        values.update({
            'student': student,
            'timetables': timetables,
            'teacher_names': self._staff_names(timetables.line_ids.teacher_id),
            'page_name': 'school_timetable',
        })
        return request.render('school_management_portal.portal_my_student_timetable', values)

    @http.route(['/my/requests', '/my/requests/page/<int:page>'], type='http', auth='user', website=True)
    def portal_my_requests(self, page=1, **kw):
        requests_rs = self._get_parent_requests()
        step = self._items_per_page
        pager_values = portal_pager(
            url='/my/requests',
            total=len(requests_rs),
            page=page,
            step=step,
        )
        page_records = requests_rs[pager_values['offset']:pager_values['offset'] + step]
        values = self._prepare_portal_layout_values()
        values.update({
            'parent_requests': page_records,
            'page_name': 'school_requests',
            'pager': pager_values,
            'default_url': '/my/requests',
            'request_types': dict(self._request_type_selection()),
        })
        return request.render('school_management_portal.portal_my_requests', values)

    @http.route(['/my/students/<int:student_id>/requests'], type='http', auth='user', website=True)
    def portal_my_student_requests(self, student_id, **kw):
        try:
            student = self._get_accessible_student(student_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        values = self._prepare_portal_layout_values()
        values.update({
            'student': student,
            'parent_requests': self._get_parent_requests(student=student),
            'page_name': 'school_student_requests',
            'request_types': dict(self._request_type_selection()),
        })
        return request.render('school_management_portal.portal_my_student_requests', values)

    @http.route(['/my/requests/<int:request_id>'], type='http', auth='user', website=True)
    def portal_my_request(self, request_id, **kw):
        try:
            parent_request = self._get_accessible_request(request_id)
        except (AccessError, MissingError):
            return request.redirect('/my/requests')
        values = self._prepare_portal_layout_values()
        values.update({
            'parent_request': parent_request,
            'student': parent_request.student_id,
            'page_name': 'school_request',
            'request_types': dict(self._request_type_selection()),
        })
        return request.render('school_management_portal.portal_my_request', values)

    @http.route(['/my/requests/new'], type='http', auth='user', website=True, methods=['GET', 'POST'])
    def portal_my_request_new(self, **post):
        students = self._get_parent_students()
        error = None
        values = self._prepare_portal_layout_values()
        default_student_id = int(post.get('student_id') or request.params.get('student_id') or 0)

        if request.httprequest.method == 'POST':
            try:
                student = self._get_accessible_student(int(post.get('student_id') or 0))
                request_type = post.get('request_type') or 'question'
                vals = {
                    'parent_id': request.env.user.partner_id.id,
                    'student_id': student.id,
                    'request_type': request_type,
                    'subject': (post.get('subject') or '').strip(),
                    'description': (post.get('description') or '').strip(),
                    'date_from': post.get('date_from') or False,
                    'date_to': post.get('date_to') or False,
                }
                if not vals['subject'] or not vals['description']:
                    raise UserError(_('Subject and description are required.'))
                parent_request = request.env['school.parent.request'].create(vals)
                if post.get('submit'):
                    parent_request.action_submit()
                return request.redirect('/my/requests/%s' % parent_request.id)
            except (AccessError, MissingError, UserError, ValidationError, ValueError) as exc:
                error = str(exc)
                default_student_id = int(post.get('student_id') or 0)

        values.update({
            'students': students,
            'page_name': 'school_request_new',
            'request_types': self._request_type_selection(),
            'error': error,
            'default_student_id': default_student_id,
            'form': post,
        })
        return request.render('school_management_portal.portal_my_request_new', values)

    @http.route(['/my/requests/<int:request_id>/submit'], type='http', auth='user', website=True, methods=['POST'])
    def portal_my_request_submit(self, request_id, **post):
        try:
            parent_request = self._get_accessible_request(request_id)
            if parent_request.state == 'draft':
                parent_request.action_submit()
        except (AccessError, MissingError, UserError):
            pass
        return request.redirect('/my/requests/%s' % request_id)

    @http.route(['/my/requests/<int:request_id>/cancel'], type='http', auth='user', website=True, methods=['POST'])
    def portal_my_request_cancel(self, request_id, **post):
        try:
            parent_request = self._get_accessible_request(request_id)
            if parent_request.state in ('draft', 'submitted'):
                parent_request.action_cancel()
        except (AccessError, MissingError, UserError):
            pass
        return request.redirect('/my/requests/%s' % request_id)
