# -*- coding: utf-8 -*-

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged

from odoo.addons.school_management.tests.common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestSchoolTransport(SchoolManagementCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        product = cls.env['product.product'].create({'name': 'Bus', 'type': 'service', 'list_price': 100})
        structure = cls.env['school.fee.structure'].create({
            'name': 'Bus Fee',
            'fee_type': 'bus',
            'school_id': cls.school.id,
            'product_id': product.id,
            'amount_total': 100,
        })
        brand = cls.env['fleet.vehicle.model.brand'].create({'name': 'TransportBrand'})
        model = cls.env['fleet.vehicle.model'].create({'name': 'Coach', 'brand_id': brand.id})
        cls.vehicle = cls.env['fleet.vehicle'].create({
            'model_id': model.id,
            'license_plate': 'TRN-1',
            'seats': 20,
        })
        cls.driver_user = new_test_user(
            cls.env, login='bus_driver_user',
            groups='base.group_user,school_management_transport.group_school_bus_staff',
        )
        cls.driver = cls.env['hr.employee'].create({'name': 'Driver Dave', 'user_id': cls.driver_user.id})
        cls.route = cls.env['school.bus.route'].create({
            'name': 'North Route',
            'code': 'NR',
            'school_id': cls.school.id,
            'vehicle_id': cls.vehicle.id,
            'fee_structure_id': structure.id,
            'capacity': 20,
            'driver_employee_id': cls.driver.id,
        })
        cls.stop_a = cls.env['school.bus.stop'].create({'name': 'Stop A', 'route_id': cls.route.id, 'sequence': 1})
        cls.stop_b = cls.env['school.bus.stop'].create({'name': 'Stop B', 'route_id': cls.route.id, 'sequence': 2})
        cls.application = cls.env['school.bus.application'].create({
            'student_id': cls.student.id,
            'route_id': cls.route.id,
            'stop_id': cls.stop_a.id,
            'dropoff_stop_id': cls.stop_b.id,
        })
        cls.application.action_submit()
        cls.application.action_approve()

    def test_route_capacity_cannot_exceed_seats(self):
        with self.assertRaises(ValidationError):
            self.route.capacity = 25

    def test_generate_runs_with_stops_per_direction(self):
        trips = self.env['school.bus.trip']._generate_for_routes(self.route, fields.Date.today())
        self.assertEqual(set(trips.mapped('direction')), {'morning', 'afternoon'})
        morning = trips.filtered(lambda t: t.direction == 'morning')
        afternoon = trips - morning
        self.assertEqual(morning.line_ids.stop_id, self.stop_a)
        self.assertEqual(afternoon.line_ids.stop_id, self.stop_b)
        self.assertEqual(morning.driver_employee_id, self.driver)
        again = self.env['school.bus.trip']._generate_for_routes(self.route, fields.Date.today())
        self.assertFalse(again)

    def test_morning_only_students_skip_afternoon(self):
        self.application.uses_afternoon = False
        trips = self.env['school.bus.trip']._generate_for_routes(self.route, fields.Date.today())
        afternoon = trips.filtered(lambda t: t.direction == 'afternoon')
        self.assertFalse(afternoon.line_ids)

    def test_run_check_in_and_out(self):
        trip = self.env['school.bus.trip'].create({'route_id': self.route.id, 'direction': 'afternoon'})
        line = trip.line_ids
        with self.assertRaises(UserError):
            line.action_board()
        trip.action_start()
        line.action_board()
        self.assertEqual(trip.onboard_count, 1)
        self.assertTrue(line.parents_notified)
        with self.assertRaises(UserError):
            trip.action_finish()
        stranger = self.Partner.create({'name': 'Stranger'})
        with self.assertRaises(ValidationError):
            line.handed_to_id = stranger
        line.handed_to_id = self.parent_partner
        line.action_drop()
        trip.action_finish()
        self.assertEqual(line.status, 'dropped')
        self.assertEqual(trip.state, 'done')

    def test_no_show_marked_absent_on_finish(self):
        trip = self.env['school.bus.trip'].create({'route_id': self.route.id, 'direction': 'morning'})
        trip.action_start()
        trip.action_finish()
        self.assertEqual(trip.line_ids.status, 'absent')
        self.assertEqual(trip.absent_count, 1)

    def test_bus_staff_sees_only_own_runs(self):
        own = self.env['school.bus.trip'].create({'route_id': self.route.id, 'direction': 'morning'})
        other = self.env['school.bus.trip'].create({
            'route_id': self.route.id, 'direction': 'afternoon', 'driver_employee_id': False,
        })
        other.driver_employee_id = False
        Trip = self.env['school.bus.trip'].with_user(self.driver_user)
        visible = Trip.search([('route_id', '=', self.route.id)])
        self.assertEqual(visible, own)
        own.with_user(self.driver_user).action_start()
        with self.assertRaises(AccessError):
            other.with_user(self.driver_user).action_start()

    def test_gps_position_update(self):
        self.route.action_generate_tracking_token()
        trip = self.env['school.bus.trip'].create({'route_id': self.route.id, 'direction': 'morning'})
        trip.action_start()
        trip.update_position(52.52, 13.405)
        self.assertAlmostEqual(self.route.last_latitude, 52.52)
        self.assertTrue(trip.last_position_at)
