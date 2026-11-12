# -*- coding: utf-8 -*-

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestSchoolFeePaymentTerms(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school = cls.env['school.school'].create({
            'name': 'Fee School',
            'code': 'FEE-S',
        })
        cls.grade = cls.env['school.grade.level'].create({
            'name': 'Grade 1',
            'code': 'G1',
            'school_id': cls.school.id,
        })
        cls.partner = cls.env['res.partner'].create({
            'name': 'Fee Student Partner',
            'email': 'student@example.com',
        })
        cls.responsible = cls.env['res.partner'].create({
            'name': 'Fee Responsible',
            'email': 'responsible@example.com',
        })
        cls.student = cls.env['school.student'].create({
            'partner_id': cls.partner.id,
            'school_id': cls.school.id,
            'student_code': 'STU-FEE-001',
            'grade_level_id': cls.grade.id,
            'state': 'enrolled',
        })
        cls.env['school.parent.relation'].create({
            'student_id': cls.student.id,
            'parent_id': cls.responsible.id,
            'relation_type': 'guardian',
        })
        cls.product = cls.env['product.product'].create({
            'name': 'Tuition Service',
            'type': 'service',
            'list_price': 1200,
            'sale_ok': True,
        })
        cls.payment_term = cls.env['account.payment.term'].create({
            'name': 'School 3 Installments',
            'line_ids': [
                (0, 0, {'value': 'percent', 'value_amount': 30, 'nb_days': 0}),
                (0, 0, {'value': 'percent', 'value_amount': 35, 'nb_days': 90}),
                (0, 0, {'value': 'percent', 'value_amount': 35, 'nb_days': 180}),
            ],
        })
        cls.structure = cls.env['school.fee.structure'].create({
            'name': 'Tuition 2026',
            'fee_type': 'tuition',
            'school_id': cls.school.id,
            'product_id': cls.product.id,
            'amount_total': 1200,
            'payment_term_id': cls.payment_term.id,
        })

    def test_structure_rejects_zero_amount(self):
        with self.assertRaises(ValidationError):
            self.env['school.fee.structure'].create({
                'name': 'Bad',
                'fee_type': 'tuition',
                'school_id': self.school.id,
                'product_id': self.product.id,
                'amount_total': 0,
            })

    def test_create_sale_order_uses_payment_terms(self):
        fee = self.env['school.fee'].create({
            'student_id': self.student.id,
            'fee_structure_id': self.structure.id,
            'amount_total': 1200,
        })
        self.assertEqual(fee.payment_term_id, self.payment_term)
        fee.action_create_sale_order()
        self.assertTrue(fee.sale_order_id)
        self.assertEqual(fee.sale_order_id.payment_term_id, self.payment_term)
        self.assertEqual(fee.sale_order_id.partner_id, self.responsible)
        self.assertEqual(fee.sale_order_id.partner_invoice_id, self.responsible)
        self.assertEqual(fee.state, 'open')

    def test_cannot_create_order_twice(self):
        fee = self.env['school.fee'].create({
            'student_id': self.student.id,
            'fee_structure_id': self.structure.id,
            'amount_total': 1200,
        })
        fee.action_create_sale_order()
        with self.assertRaises(UserError):
            fee.action_create_sale_order()

    def test_create_invoice_from_fee_order(self):
        fee = self.env['school.fee'].create({
            'student_id': self.student.id,
            'fee_structure_id': self.structure.id,
            'amount_total': 1200,
        })
        fee.action_create_sale_order()
        fee.action_create_invoice()
        self.assertTrue(fee.invoice_ids)
        invoice = fee.invoice_ids[:1]
        self.assertEqual(invoice.state, 'posted')
        self.assertEqual(invoice.invoice_payment_term_id, self.payment_term)
