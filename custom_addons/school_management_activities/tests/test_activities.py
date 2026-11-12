# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.school_management.tests.common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestSchoolActivities(SchoolManagementCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Activity = cls.env['school.activity']
        cls.Registration = cls.env['school.activity.registration']
        cls.product = cls.env['product.product'].create({
            'name': 'Football Fee', 'type': 'service', 'list_price': 50, 'invoice_policy': 'order',
        })
        today = fields.Date.today()
        cls.football = cls.Activity.create({
            'name': 'U8 Football',
            'category_id': cls.env.ref('school_management_activities.activity_category_football').id,
            'school_id': cls.school.id,
            'date_start': today,
            'date_end': today + timedelta(days=27),
            'capacity': 1,
            'product_id': cls.product.id,
            'fee_amount': 50,
            'location': 'Main Field',
            'grade_level_ids': [(6, 0, cls.grade.ids)],
            'schedule_ids': [(0, 0, {'weekday': str(today.weekday()), 'hour_from': 15, 'hour_to': 16.5})],
        })
        cls.football.action_open()
        cls.student2 = cls.Student.create({
            'name': 'Second Kid',
            'school_id': cls.school.id,
            'grade_level_id': cls.grade.id,
            'class_id': cls.school_class.id,
        })
        cls.ParentRelation.create({
            'student_id': cls.student2.id,
            'parent_id': cls.parent_partner.id,
            'relation_type': 'mother',
        })

    def _register(self, student, activity=None):
        return self.Registration.create({
            'activity_id': (activity or self.football).id,
            'student_id': student.id,
            'parent_id': self.parent_partner.id,
        })

    def test_paid_registration_creates_fee_order(self):
        registration = self._register(self.student)
        registration.action_confirm()
        self.assertEqual(registration.state, 'confirmed')
        self.assertTrue(registration.sale_order_id)
        self.assertEqual(registration.sale_order_id.partner_id, self.parent_partner)
        self.assertEqual(registration.sale_order_id.amount_untaxed, 50)
        self.assertEqual(self.student.activity_count, 1)

    def test_waitlist_and_promotion(self):
        first = self._register(self.student)
        first.action_confirm()
        second = self._register(self.student2)
        second.action_confirm()
        self.assertEqual(second.state, 'waitlisted')
        self.assertEqual(self.football.waitlist_count, 1)
        first.action_cancel()
        self.assertEqual(second.state, 'confirmed')
        self.assertTrue(second.sale_order_id)

    def test_eligibility_rules(self):
        other_grade = self.GradeLevel.create({'name': 'Grade 9', 'code': 'G9X', 'school_id': self.school.id})
        senior_class = self.Class.create({
            'name': 'G9', 'code': 'G9X', 'school_id': self.school.id,
            'academic_year_id': self.year.id, 'grade_level_id': other_grade.id,
        })
        senior = self.Student.create({
            'name': 'Senior', 'school_id': self.school.id,
            'grade_level_id': other_grade.id, 'class_id': senior_class.id,
        })
        with self.assertRaises(ValidationError):
            self.Registration.create({'activity_id': self.football.id, 'student_id': senior.id})
        self.football.gender = 'female'
        self.student.gender = 'male'
        with self.assertRaises(ValidationError):
            self._register(self.student)

    def test_consent_and_medical_clearance_required(self):
        self.football.write({'consent_text': '<p>Risks accepted</p>', 'requires_medical_clearance': True})
        registration = self._register(self.student)
        with self.assertRaises(UserError):
            registration.action_confirm()
        registration.consent_accepted = True
        with self.assertRaises(UserError):
            registration.action_confirm()
        registration.medical_clearance = True
        registration.action_confirm()
        self.assertEqual(registration.state, 'confirmed')
        self.assertTrue(registration.consent_date)

    def test_free_activity_has_no_order(self):
        chess = self.Activity.create({
            'name': 'Chess Club',
            'category_id': self.env.ref('school_management_activities.activity_category_chess').id,
            'school_id': self.school.id,
            'date_start': fields.Date.today(),
            'date_end': fields.Date.today() + timedelta(days=30),
            'is_free': True,
            'capacity': 0,
        })
        chess.action_open()
        registration = self._register(self.student, chess)
        registration.action_confirm()
        self.assertEqual(registration.state, 'confirmed')
        self.assertFalse(registration.sale_order_id)

    def test_sessions_and_attendance(self):
        self.football.action_generate_sessions()
        self.assertEqual(len(self.football.session_ids), 4)
        self.football.action_generate_sessions()
        self.assertEqual(len(self.football.session_ids), 4)
        registration = self._register(self.student)
        registration.action_confirm()
        session = self.football.session_ids[0]
        self.assertTrue(session.start < session.stop)
        session.action_done()
        self.assertEqual(session.attendance_ids.student_id, self.student)
        self.assertEqual(registration.attendance_rate, 100.0)

    def test_venue_clash(self):
        basketball = self.Activity.create({
            'name': 'Basketball',
            'category_id': self.env.ref('school_management_activities.activity_category_basketball').id,
            'school_id': self.school.id,
            'date_start': self.football.date_start,
            'date_end': self.football.date_end,
            'is_free': True,
        })
        with self.assertRaises(ValidationError):
            self.env['school.activity.schedule'].create({
                'activity_id': basketball.id,
                'weekday': self.football.schedule_ids.weekday,
                'hour_from': 16,
                'hour_to': 17,
                'location': 'main field',
            })
        self.env['school.activity.schedule'].create({
            'activity_id': basketball.id,
            'weekday': self.football.schedule_ids.weekday,
            'hour_from': 16,
            'hour_to': 17,
            'location': 'Gym',
        })

    def test_competition_squad_and_awards(self):
        registration = self._register(self.student)
        registration.action_confirm()
        event = self.env['school.activity.event'].create({
            'name': 'Cup final',
            'activity_id': self.football.id,
            'opponent': 'Rival School',
            'participant_ids': [(6, 0, self.student.ids)],
        })
        with self.assertRaises(ValidationError):
            event.participant_ids = [(4, self.student2.id)]
        event.write({'result': 'win', 'score': '3 - 1'})
        self.env['school.activity.achievement'].create({
            'student_id': self.student.id,
            'activity_id': self.football.id,
            'event_id': event.id,
            'name': 'Player of the match',
            'award': 'trophy',
        })
        self.assertEqual(len(self.student.achievement_ids), 1)

    def test_registration_closed_after_deadline(self):
        self.football.registration_deadline = fields.Date.today() - timedelta(days=1)
        registration = self._register(self.student)
        with self.assertRaises(UserError):
            registration.action_confirm()
