# -*- coding: utf-8 -*-

from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestSchoolFeeFinance(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school = cls.env['school.school'].create({'name': 'Finance School', 'code': 'FIN-S'})
        cls.grade = cls.env['school.grade.level'].create({
            'name': 'Grade 2', 'code': 'FIN-G2', 'school_id': cls.school.id,
        })
        cls.parent = cls.env['res.partner'].create({'name': 'Family Parent', 'email': 'family@example.com'})
        cls.older = cls._make_student('Older Kid', date(2016, 3, 1))
        cls.younger = cls._make_student('Younger Kid', date(2018, 6, 1))
        cls.product = cls.env['product.product'].create({
            'name': 'Tuition Finance', 'type': 'service', 'list_price': 1000,
        })
        cls.structure = cls.env['school.fee.structure'].create({
            'name': 'Tuition Finance 2026',
            'fee_type': 'tuition',
            'school_id': cls.school.id,
            'product_id': cls.product.id,
            'amount_total': 1000,
        })
        cls.sibling_rule = cls.env['school.fee.discount'].create({
            'name': 'Second child -10%',
            'discount_type': 'sibling',
            'sibling_position': 2,
            'percentage': 10,
            'school_id': cls.school.id,
        })

    @classmethod
    def _make_student(cls, name, birth_date):
        student = cls.env['school.student'].create({
            'name': name,
            'school_id': cls.school.id,
            'grade_level_id': cls.grade.id,
            'birth_date': birth_date,
            'state': 'enrolled',
        })
        cls.env['school.parent.relation'].create({
            'student_id': student.id,
            'parent_id': cls.parent.id,
            'relation_type': 'mother',
        })
        return student

    def _fee(self, student):
        return self.env['school.fee'].create({
            'student_id': student.id,
            'fee_structure_id': self.structure.id,
            'amount_total': 1000,
        })

    def test_sibling_discount_only_for_younger_child(self):
        self.assertEqual(self.older._get_sibling_rank(), 1)
        self.assertEqual(self.younger._get_sibling_rank(), 2)
        older_fee = self._fee(self.older)
        younger_fee = self._fee(self.younger)
        self.assertEqual(older_fee.amount_total, 1000)
        self.assertFalse(older_fee.discount_line_ids)
        self.assertEqual(younger_fee.amount_gross, 1000)
        self.assertEqual(younger_fee.discount_amount, 100)
        self.assertEqual(younger_fee.amount_total, 900)

    def test_scholarship_stacks_with_sibling(self):
        scholarship = self.env['school.fee.discount'].create({
            'name': 'Merit scholarship',
            'discount_type': 'scholarship',
            'compute_mode': 'fixed',
            'fixed_amount': 250,
            'student_ids': [(6, 0, self.younger.ids)],
        })
        self.assertIn(scholarship, self.younger.fee_discount_ids)
        fee = self._fee(self.younger)
        self.assertEqual(fee.discount_amount, 350)
        self.assertEqual(fee.amount_total, 650)
        fee.action_create_sale_order()
        self.assertEqual(fee.sale_order_id.amount_untaxed, 650)
        self.assertIn('Merit scholarship', fee.sale_order_id.order_line.name)
        with self.assertRaises(UserError):
            fee.action_recompute_discounts()

    def test_discount_skips_other_fee_types(self):
        self.structure.fee_type = 'other'
        fee = self._fee(self.younger)
        self.assertFalse(fee.discount_line_ids)
        self.assertEqual(fee.amount_total, 1000)

    def test_bulk_billing_wizard_skips_existing(self):
        self._fee(self.older)
        wizard = self.env['school.fee.billing.wizard'].create({
            'school_id': self.school.id,
            'fee_structure_ids': [(6, 0, self.structure.ids)],
            'create_orders': True,
        })
        self.assertEqual(wizard.fee_count, 1)
        action = wizard.action_generate()
        fees = self.env['school.fee'].search(action['domain'])
        self.assertEqual(fees.student_id, self.younger)
        self.assertEqual(fees.state, 'open')
        self.assertEqual(fees.amount_total, 900)
        with self.assertRaises(UserError):
            wizard.action_generate()

    def test_overdue_reminder(self):
        immediate = self.env.ref('account.account_payment_term_immediate')
        self.structure.payment_term_id = immediate
        fee = self._fee(self.older)
        fee.action_create_sale_order()
        fee.action_create_invoice()
        invoice = fee.invoice_ids
        self.assertTrue(invoice)
        self.assertEqual(fee.date_due, invoice.invoice_date_due)
        invoice.line_ids.filtered(lambda l: l.display_type == 'payment_term').date_maturity = (
            fields.Date.today() - timedelta(days=10)
        )
        self.assertTrue(fee.is_overdue)
        self.assertIn(fee, self.env['school.fee'].search([('is_overdue', '=', True)]))
        self.env['school.fee']._cron_send_overdue_reminders()
        self.assertEqual(fee.reminder_count, 1)
        self.assertEqual(fee.last_reminder_date, fields.Date.today())
        self.env['school.fee']._cron_send_overdue_reminders()
        self.assertEqual(fee.reminder_count, 1)
        self.assertEqual(self.older.fee_balance, fee.amount_residual)
