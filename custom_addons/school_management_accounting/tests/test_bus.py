# -*- coding: utf-8 -*-

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestSchoolBus(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school = cls.env['school.school'].create({
            'name': 'Bus School',
            'code': 'BUS-S',
        })
        cls.partner = cls.env['res.partner'].create({'name': 'Bus Student'})
        cls.responsible = cls.env['res.partner'].create({
            'name': 'Bus Responsible',
            'email': 'bus.resp@example.com',
        })
        cls.student = cls.env['school.student'].create({
            'partner_id': cls.partner.id,
            'school_id': cls.school.id,
            'student_code': 'BUS-001',
        })
        cls.env['school.parent.relation'].create({
            'student_id': cls.student.id,
            'parent_id': cls.responsible.id,
            'relation_type': 'guardian',
        })
        cls.product = cls.env['product.product'].create({
            'name': 'Bus Fee',
            'type': 'service',
            'list_price': 300,
        })
        cls.payment_term = cls.env['account.payment.term'].create({
            'name': 'Bus 2 Installments',
            'line_ids': [
                (0, 0, {'value': 'percent', 'value_amount': 50, 'nb_days': 0}),
                (0, 0, {'value': 'percent', 'value_amount': 50, 'nb_days': 90}),
            ],
        })
        cls.bus_structure = cls.env['school.fee.structure'].create({
            'name': 'Annual Bus Fee',
            'fee_type': 'bus',
            'school_id': cls.school.id,
            'product_id': cls.product.id,
            'amount_total': 300,
            'payment_term_id': cls.payment_term.id,
        })
        brand = cls.env['fleet.vehicle.model.brand'].create({'name': 'SchoolBusBrand'})
        model = cls.env['fleet.vehicle.model'].create({
            'name': 'School Bus',
            'brand_id': brand.id,
        })
        cls.vehicle = cls.env['fleet.vehicle'].create({
            'model_id': model.id,
            'license_plate': 'SCH-BUS-1',
            'seats': 2,
        })
        cls.route = cls.env['school.bus.route'].create({
            'name': 'North Route',
            'code': 'N1',
            'school_id': cls.school.id,
            'vehicle_id': cls.vehicle.id,
            'fee_structure_id': cls.bus_structure.id,
            'capacity': 2,
        })
        cls.stop = cls.env['school.bus.stop'].create({
            'name': 'Main Stop',
            'route_id': cls.route.id,
            'pickup_time': 7.5,
        })

    def test_route_requires_bus_fee_structure(self):
        tuition = self.env['school.fee.structure'].create({
            'name': 'Tuition',
            'fee_type': 'tuition',
            'school_id': self.school.id,
            'product_id': self.product.id,
            'amount_total': 100,
        })
        with self.assertRaises(ValidationError):
            self.env['school.bus.route'].create({
                'name': 'Bad Route',
                'code': 'BAD',
                'school_id': self.school.id,
                'vehicle_id': self.vehicle.id,
                'fee_structure_id': tuition.id,
                'capacity': 10,
            })

    def test_student_apply_and_approve_creates_fee_order(self):
        application = self.env['school.bus.application'].create({
            'student_id': self.student.id,
            'route_id': self.route.id,
            'stop_id': self.stop.id,
        })
        application.action_submit()
        self.assertEqual(application.state, 'submitted')
        application.action_approve()
        self.assertEqual(application.state, 'approved')
        self.assertTrue(application.fee_id)
        self.assertEqual(application.fee_id.fee_type, 'bus')
        self.assertEqual(application.fee_id.bus_route_id, self.route)
        self.assertEqual(application.fee_id.amount_total, 300)
        self.assertTrue(application.fee_id.sale_order_id)
        self.assertEqual(application.fee_id.sale_order_id.payment_term_id, self.payment_term)
        self.route.invalidate_recordset()
        self.assertEqual(self.route.seats_taken, 1)
        self.assertEqual(self.route.seats_available, 1)

    def test_capacity_blocks_submit(self):
        self.route.capacity = 1
        first = self.env['school.bus.application'].create({
            'student_id': self.student.id,
            'route_id': self.route.id,
            'stop_id': self.stop.id,
        })
        first.action_submit()
        first.action_approve()

        other_partner = self.env['res.partner'].create({'name': 'Second Bus Student'})
        other_student = self.env['school.student'].create({
            'partner_id': other_partner.id,
            'school_id': self.school.id,
            'student_code': 'BUS-002',
        })
        second = self.env['school.bus.application'].create({
            'student_id': other_student.id,
            'route_id': self.route.id,
        })
        with self.assertRaises(UserError):
            second.action_submit()

    def test_unique_student_route_application(self):
        self.env['school.bus.application'].create({
            'student_id': self.student.id,
            'route_id': self.route.id,
        })
        with self.assertRaises(Exception):
            self.env['school.bus.application'].create({
                'student_id': self.student.id,
                'route_id': self.route.id,
            })

    def test_student_actions(self):
        action = self.student.action_apply_bus_route()
        self.assertEqual(action['res_model'], 'school.bus.application')
        self.env['school.bus.application'].create({
            'student_id': self.student.id,
            'route_id': self.route.id,
        })
        self.student.invalidate_recordset()
        self.assertEqual(self.student.bus_application_count, 1)
        view_action = self.student.action_view_bus_applications()
        self.assertEqual(view_action['res_model'], 'school.bus.application')

    def test_fleet_vehicle_routes(self):
        self.assertEqual(self.vehicle.school_bus_route_count, 1)
        action = self.vehicle.action_view_school_bus_routes()
        self.assertEqual(action['res_model'], 'school.bus.route')
