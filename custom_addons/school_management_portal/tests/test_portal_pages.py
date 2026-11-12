# -*- coding: utf-8 -*-
"""Open every parent portal page as a real portal user.

Teachers and doctors are hr.employee records (_inherits) and fees point to
account.payment.term; portal users may read neither, so templates that read
them directly answered "403 Forbidden". Each page is filled with data that
touches those relations, so a regression shows up here.
"""

from odoo.tests import HttpCase, tagged

from odoo.addons.school_management.tests.common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestSchoolPortalPages(HttpCase, SchoolManagementCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.parent_partner.email = 'carol.portal@example.com'

        # Portal user for the parent (reuse one created by the auto-portal option)
        Users = env['res.users'].with_context(active_test=False, no_reset_password=True)
        cls.portal_user = Users.search([('partner_id', '=', cls.parent_partner.id)], limit=1)
        if not cls.portal_user:
            cls.portal_user = Users.create({
                'name': cls.parent_partner.name,
                'login': 'carol.portal@example.com',
                'partner_id': cls.parent_partner.id,
                'groups_id': [(6, 0, [env.ref('base.group_portal').id])],
            })
        cls.portal_password = 'portal-test-password'
        cls.portal_user.write({'active': True, 'password': cls.portal_password})
        cls.portal_login = cls.portal_user.login

        # Exam with a result -> /exams shows the teacher
        exam = cls.Exam.create({
            'name': 'Portal Quiz',
            'school_id': cls.school.id,
            'class_id': cls.school_class.id,
            'subject_id': cls.subject_math.id,
            'teacher_id': cls.teacher.id,
            'max_score': 20,
        })
        cls.ExamResult.create({'exam_id': exam.id, 'student_id': cls.student.id, 'score': 15})
        exam.state = 'done'

        # Timetable slot -> /timetable shows the teacher
        env['school.timetable'].create({
            'name': 'Portal Week',
            'school_id': cls.school.id,
            'class_id': cls.school_class.id,
            'line_ids': [(0, 0, {
                'day_of_week': '0',
                'hour_from': 8.0,
                'hour_to': 9.0,
                'subject_id': cls.subject_math.id,
                'teacher_id': cls.teacher.id,
            })],
        })

        # Attendance
        sheet = env['school.attendance.sheet'].create({
            'school_id': cls.school.id,
            'class_id': cls.school_class.id,
            'teacher_id': cls.teacher.id,
            'subject_id': cls.subject_math.id,
        })
        sheet.action_generate_lines()

        # Clinic visit -> /clinic shows the doctor
        doctor = env['school.doctor'].create({
            'name': 'Dr. Portal',
            'school_id': cls.school.id,
            'work_email': 'dr.portal@example.com',
        })
        warehouse = env['stock.warehouse'].search([('company_id', '=', env.company.id)], limit=1)
        visit = env['school.doctor.visit'].create({
            'school_id': cls.school.id,
            'doctor_id': doctor.id,
            'student_id': cls.student.id,
            'reason': 'Headache',
            'location_id': warehouse.lot_stock_id.id,
        })
        visit.state = 'confirmed'

        # Fee with payment terms and a posted invoice -> /fees
        payment_term = env['account.payment.term'].create({
            'name': 'Portal 2 Installments',
            'line_ids': [
                (0, 0, {'value': 'percent', 'value_amount': 50, 'nb_days': 0}),
                (0, 0, {'value': 'percent', 'value_amount': 50, 'nb_days': 90}),
            ],
        })
        product = env['product.product'].create({
            'name': 'Portal Tuition',
            'type': 'service',
            'list_price': 1000,
            'sale_ok': True,
        })
        structure = env['school.fee.structure'].create({
            'name': 'Portal Tuition',
            'fee_type': 'tuition',
            'school_id': cls.school.id,
            'product_id': product.id,
            'amount_total': 1000,
            'payment_term_id': payment_term.id,
        })
        fee = env['school.fee'].create({
            'student_id': cls.student.id,
            'fee_structure_id': structure.id,
            'amount_total': 1000,
        })
        fee.action_create_sale_order()
        fee.action_create_invoice()

    def _get(self, url):
        response = self.url_open(url, allow_redirects=False)
        self.assertEqual(
            response.status_code, 200,
            '%s answered %s: %s' % (url, response.status_code, response.text[:500]),
        )
        self.assertNotIn('You are not allowed to access', response.text, url)
        return response.text

    def test_all_student_pages_open_for_parent(self):
        # The child's contact is NOT under the parent's contact (like a second
        # parent or a guardian); the parent must still see the student.
        user = self.portal_user
        self.assertFalse(self.student.partner_id.parent_id)
        visible = self.env['school.student'].with_user(user).search([])
        self.assertIn(self.student, visible)
        self.authenticate(self.portal_login, self.portal_password)
        sid = self.student.id
        self._get('/my/students')
        self._get('/my/students/%s' % sid)
        self.assertIn('Teacher Alice', self._get('/my/students/%s/exams' % sid))
        self._get('/my/students/%s/grades' % sid)
        self.assertIn('Portal 2 Installments', self._get('/my/students/%s/fees' % sid))
        self._get('/my/students/%s/attendance' % sid)
        self.assertIn('Dr. Portal', self._get('/my/students/%s/clinic' % sid))
        self.assertIn('Teacher Alice', self._get('/my/students/%s/timetable' % sid))
        self._get('/my/students/%s/requests' % sid)
        self._get('/my/requests')
        self._get('/my/requests/new')
        self._get('/my')

    def test_other_student_is_not_visible(self):
        other_partner = self.Partner.create({'name': 'Other Kid'})
        other = self.Student.create({
            'partner_id': other_partner.id,
            'school_id': self.school.id,
            'student_code': 'STU-OTHER',
            'grade_level_id': self.grade.id,
            'class_id': self.school_class.id,
        })
        self.authenticate(self.portal_login, self.portal_password)
        response = self.url_open('/my/students/%s/exams' % other.id, allow_redirects=False)
        self.assertIn(response.status_code, (302, 303))
