# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestSchoolTrip(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school = cls.env['school.school'].create({
            'name': 'Trip School',
            'code': 'TRIP-S',
        })
        today = fields.Date.today()
        cls.year = cls.env['school.academic.year'].create({
            'name': '2026 Trip Year',
            'school_id': cls.school.id,
            'date_start': today,
            'date_end': today + timedelta(days=365),
        })
        cls.grade = cls.env['school.grade.level'].create({
            'name': 'Grade T',
            'code': 'GT',
            'school_id': cls.school.id,
        })
        cls.school_class = cls.env['school.class'].create({
            'name': 'Grade T - A',
            'code': 'GTA',
            'school_id': cls.school.id,
            'academic_year_id': cls.year.id,
            'grade_level_id': cls.grade.id,
        })
        cls.parent = cls.env['res.partner'].create({
            'name': 'Trip Parent',
            'email': 'trip.parent@example.com',
        })
        cls.student1 = cls.env['school.student'].create({
            'partner_id': cls.env['res.partner'].create({'name': 'Child One'}).id,
            'school_id': cls.school.id,
            'student_code': 'TRIP-001',
            'grade_level_id': cls.grade.id,
            'class_id': cls.school_class.id,
        })
        cls.student2 = cls.env['school.student'].create({
            'partner_id': cls.env['res.partner'].create({'name': 'Child Two'}).id,
            'school_id': cls.school.id,
            'student_code': 'TRIP-002',
            'grade_level_id': cls.grade.id,
            'class_id': cls.school_class.id,
        })
        cls.env['school.parent.relation'].create({
            'student_id': cls.student1.id,
            'parent_id': cls.parent.id,
            'relation_type': 'father',
        })
        cls.env['school.parent.relation'].create({
            'student_id': cls.student2.id,
            'parent_id': cls.parent.id,
            'relation_type': 'father',
        })
        cls.product = cls.env.ref('school_management_trips.product_school_trip_fee')

    def _create_trip(self, **extra):
        vals = {
            'name': 'Museum Visit',
            'school_id': self.school.id,
            'class_ids': [(6, 0, [self.school_class.id])],
            'date_start': fields.Datetime.now() + timedelta(days=10),
            'destination': 'City Museum',
            'is_free': False,
            'fee_amount': 40.0,
            'product_id': self.product.id,
            'consent_text': '<p>I approve my child to join.</p>',
        }
        vals.update(extra)
        return self.env['school.trip'].create(vals)

    def test_paid_trip_requires_product_and_fee(self):
        with self.assertRaises(ValidationError):
            self._create_trip(product_id=False)

    def test_publish_and_approve_creates_sale_order(self):
        trip = self._create_trip()
        trip.action_publish()
        self.assertEqual(trip.state, 'published')
        reg = self.env['school.trip.registration'].create({
            'trip_id': trip.id,
            'student_id': self.student1.id,
            'parent_id': self.parent.id,
            'consent_accepted': True,
        })
        reg.action_approve()
        self.assertEqual(reg.state, 'approved')
        self.assertTrue(reg.sale_order_id)
        self.assertEqual(reg.sale_order_id.partner_id, self.parent)
        self.assertEqual(reg.sale_order_id.order_line[:1].price_unit, 40.0)
        self.assertEqual(trip.approved_count, 1)

    def test_free_trip_no_sale_order(self):
        trip = self._create_trip(is_free=True, fee_amount=0.0, product_id=False)
        trip.action_publish()
        reg = self.env['school.trip.registration'].create({
            'trip_id': trip.id,
            'student_id': self.student1.id,
            'parent_id': self.parent.id,
            'consent_accepted': True,
        })
        reg.action_approve()
        self.assertEqual(reg.state, 'approved')
        self.assertFalse(reg.sale_order_id)

    def test_parent_can_register_multiple_children_same_class(self):
        trip = self._create_trip(is_free=True, fee_amount=0.0, product_id=False)
        trip.action_publish()
        for student in (self.student1, self.student2):
            reg = self.env['school.trip.registration'].create({
                'trip_id': trip.id,
                'student_id': student.id,
                'parent_id': self.parent.id,
                'consent_accepted': True,
            })
            reg.action_approve()
        self.assertEqual(trip.approved_count, 2)

    def test_approve_requires_consent(self):
        trip = self._create_trip(is_free=True, fee_amount=0.0, product_id=False)
        trip.action_publish()
        reg = self.env['school.trip.registration'].create({
            'trip_id': trip.id,
            'student_id': self.student1.id,
            'parent_id': self.parent.id,
            'consent_accepted': False,
        })
        with self.assertRaises(UserError):
            reg.action_approve()

    def test_bulk_event_wizard_finds_parents(self):
        wizard = self.env['school.parent.event.wizard'].create({
            'school_id': self.school.id,
            'class_ids': [(6, 0, [self.school_class.id])],
            'subject': 'Trip reminder',
            'body': '<p>Please approve the trip.</p>',
        })
        self.assertEqual(wizard.parent_count, 1)
        self.assertIn(self.parent, wizard.recipient_ids)
