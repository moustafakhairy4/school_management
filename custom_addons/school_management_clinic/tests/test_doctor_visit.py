# -*- coding: utf-8 -*-

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestSchoolDoctorVisit(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school = cls.env['school.school'].create({
            'name': 'Clinic School',
            'code': 'CLINIC-S',
        })
        cls.grade = cls.env['school.grade.level'].create({
            'name': 'Grade C',
            'code': 'GC',
            'school_id': cls.school.id,
        })
        cls.student = cls.env['school.student'].create({
            'partner_id': cls.env['res.partner'].create({'name': 'Clinic Student'}).id,
            'school_id': cls.school.id,
            'student_code': 'CLINIC-001',
            'grade_level_id': cls.grade.id,
        })
        cls.doctor = cls.env['school.doctor'].create({
            'name': 'Dr. House',
            'school_id': cls.school.id,
            'work_email': 'doctor@example.com',
            'specialization': 'General',
        })
        cls.product_consu = cls.env.ref(
            'school_management_clinic.product_school_medical_bandage'
        )
        cls.product_storable = cls.env.ref(
            'school_management_clinic.product_school_medical_paracetamol'
        )
        warehouse = cls.env['stock.warehouse'].search(
            [('company_id', '=', cls.school.company_id.id)],
            limit=1,
        )
        cls.stock_location = warehouse.lot_stock_id
        cls.doctor.stock_location_id = cls.stock_location
        # Ensure storable product has stock for consumption
        cls.env['stock.quant'].with_context(inventory_mode=True).create({
            'product_id': cls.product_storable.id,
            'location_id': cls.stock_location.id,
            'inventory_quantity': 20,
        }).action_apply_inventory()

    def _create_visit(self, lines=None):
        vals = {
            'school_id': self.school.id,
            'doctor_id': self.doctor.id,
            'student_id': self.student.id,
            'reason': 'Headache',
            'location_id': self.stock_location.id,
        }
        if lines:
            vals['line_ids'] = lines
        return self.env['school.doctor.visit'].create(vals)

    def test_doctor_creates_employee(self):
        self.assertTrue(self.doctor.employee_id)
        self.assertEqual(self.doctor.employee_id.name, 'Dr. House')

    def test_visit_sequence(self):
        visit = self._create_visit()
        self.assertTrue(visit.name.startswith('VIS/'))

    def test_consume_consumable_product(self):
        visit = self._create_visit(lines=[(0, 0, {
            'product_id': self.product_consu.id,
            'quantity': 2,
        })])
        visit.action_done()
        self.assertEqual(visit.state, 'done')
        line = visit.line_ids
        self.assertTrue(line.consumed)
        self.assertTrue(line.scrap_id)
        self.assertEqual(line.scrap_id.state, 'done')
        self.assertEqual(line.scrap_id.scrap_qty, 2)
        self.assertEqual(visit.scrap_count, 1)

    def test_consume_storable_product(self):
        visit = self._create_visit(lines=[(0, 0, {
            'product_id': self.product_storable.id,
            'quantity': 1,
        })])
        visit.action_done()
        self.assertEqual(visit.state, 'done')
        self.assertTrue(visit.line_ids.scrap_id)
        self.assertEqual(visit.line_ids.scrap_id.product_id, self.product_storable)

    def test_service_product_no_scrap(self):
        service = self.env['product.product'].create({
            'name': 'Consultation',
            'type': 'service',
            'is_school_medical_supply': True,
        })
        visit = self._create_visit(lines=[(0, 0, {
            'product_id': service.id,
            'quantity': 1,
        })])
        visit.action_done()
        self.assertTrue(visit.line_ids.consumed)
        self.assertFalse(visit.line_ids.scrap_id)
        self.assertEqual(visit.scrap_count, 0)

    def test_cannot_cancel_done_with_scraps(self):
        visit = self._create_visit(lines=[(0, 0, {
            'product_id': self.product_consu.id,
            'quantity': 1,
        })])
        visit.action_done()
        with self.assertRaises(UserError):
            visit.action_cancel()

    def test_line_quantity_constraint(self):
        with self.assertRaises(ValidationError):
            self._create_visit(lines=[(0, 0, {
                'product_id': self.product_consu.id,
                'quantity': 0,
            })])

    def test_student_visit_count(self):
        self._create_visit()
        self.student.invalidate_recordset()
        self.assertEqual(self.student.doctor_visit_count, 1)
