# -*- coding: utf-8 -*-

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestAcademicYearFees(SchoolManagementCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Product = cls.env['product.product']
        cls.product_tuition = Product.create({
            'name': 'Tuition Fee Test',
            'type': 'service',
            'list_price': 123,
            'sale_ok': True,
            'is_school_admission_fee': True,
        })
        cls.product_registration = Product.create({
            'name': 'Registration Fee Test',
            'type': 'service',
            'list_price': 456,
            'sale_ok': True,
            'is_school_admission_fee': True,
        })
        cls.product_books = Product.create({
            'name': 'Books Fee Test',
            'type': 'service',
            'list_price': 321,
            'sale_ok': True,
            'is_school_admission_fee': True,
        })
        cls.product_bus = Product.create({
            'name': 'Bus Subscription Test',
            'type': 'service',
            'list_price': 80,
            'sale_ok': True,
            'is_school_admission_fee': True,
        })
        cls.product_sport = Product.create({
            'name': 'Sport Activity Test',
            'type': 'service',
            'list_price': 50,
            'sale_ok': True,
            'is_school_admission_fee': True,
        })
        cls.grade2 = cls.env['school.grade.level'].create({
            'name': 'Grade 2',
            'code': 'G2',
            'school_id': cls.school.id,
            'stage': 'primary',
        })
        # Include grades created after the academic year.
        cls.year._sync_grade_fee_plans()

    def _fee_lines(self, amounts):
        products = [self.product_tuition, self.product_books, self.product_registration]
        lines = []
        for index, amount in enumerate(amounts):
            product = products[index % len(products)]
            lines.append((0, 0, {
                'name': 'Fee %s' % (index + 1),
                'product_id': product.id,
                'amount': amount,
                'sequence': (index + 1) * 10,
            }))
        return lines

    def _optional_services(self):
        return [
            (0, 0, {
                'name': 'Bus subscription',
                'product_id': self.product_bus.id,
                'billing_period': 'monthly',
                'amount': 80,
            }),
            (0, 0, {
                'name': 'Sport activity',
                'product_id': self.product_sport.id,
                'billing_period': 'monthly',
                'amount': 50,
            }),
        ]

    def _grade_fee(self, grade):
        return self.year.grade_fee_ids.filtered(
            lambda gf: gf.grade_level_id == grade
        )[:1]

    def test_sync_grade_fee_plans_from_school(self):
        self.assertTrue(self.year.grade_fee_ids)
        self.assertEqual(
            set(self.year.grade_fee_ids.mapped('grade_level_id').ids),
            set(self.school.grade_level_ids.ids),
        )

    def test_grade_fee_plans_and_optional_services_totals(self):
        grade_fee_1 = self._grade_fee(self.grade)
        grade_fee_2 = self._grade_fee(self.grade2)
        self.assertTrue(grade_fee_1)
        self.assertTrue(grade_fee_2)
        grade_fee_1.write({
            'fee_line_ids': [(5, 0, 0)] + self._fee_lines([123, 321, 456]),
            'optional_service_ids': [(5, 0, 0)] + self._optional_services(),
        })
        grade_fee_2.write({
            'fee_line_ids': [(5, 0, 0)] + self._fee_lines([123, 321, 456]),
            'optional_service_ids': [(5, 0, 0)] + self._optional_services(),
        })
        self.assertEqual(grade_fee_1.amount_untaxed, 900)
        self.assertEqual(grade_fee_1.amount_tax, 0)
        self.assertEqual(grade_fee_1.amount_fee_total, 900)
        self.assertEqual(grade_fee_1.amount_optional, 130)
        self.assertEqual(grade_fee_1.amount_total, 900)
        self.assertEqual(grade_fee_2.amount_total, 900)

    def test_fee_line_taxes_compute_total(self):
        tax = self.env['account.tax'].create({
            'name': 'School Fee Tax 10%',
            'amount': 10,
            'amount_type': 'percent',
            'type_tax_use': 'sale',
            'company_id': self.env.company.id,
        })
        grade_fee = self._grade_fee(self.grade)
        grade_fee.write({
            'fee_line_ids': [(5, 0, 0), (0, 0, {
                'name': 'Fee 1',
                'product_id': self.product_tuition.id,
                'amount': 100,
                'tax_ids': [(6, 0, tax.ids)],
            })],
            'optional_service_ids': [(5, 0, 0), (0, 0, {
                'name': 'Bus subscription',
                'product_id': self.product_bus.id,
                'billing_period': 'monthly',
                'amount': 80,
            })],
        })
        line = grade_fee.fee_line_ids
        self.assertEqual(line.amount, 100)
        self.assertAlmostEqual(line.amount_tax, 10)
        self.assertAlmostEqual(line.price_total, 110)
        self.assertAlmostEqual(grade_fee.amount_untaxed, 100)
        self.assertAlmostEqual(grade_fee.amount_tax, 10)
        self.assertAlmostEqual(grade_fee.amount_fee_total, 110)
        self.assertAlmostEqual(grade_fee.amount_optional, 80)
        self.assertAlmostEqual(grade_fee.amount_total, 110)

    def test_unique_grade_per_year(self):
        with self.assertRaises(ValidationError):
            self.env['school.academic.year.grade.fee'].create({
                'academic_year_id': self.year.id,
                'grade_level_id': self.grade.id,
                'fee_line_ids': self._fee_lines([200]),
            })

    def test_unique_grade_on_year_write(self):
        with self.assertRaises(ValidationError):
            self.year.write({
                'grade_fee_ids': [
                    (0, 0, {
                        'grade_level_id': self.grade.id,
                        'fee_line_ids': self._fee_lines([100]),
                    }),
                    (0, 0, {
                        'grade_level_id': self.grade.id,
                        'fee_line_ids': self._fee_lines([200]),
                    }),
                ],
            })

    def test_fee_line_amount_cannot_be_negative(self):
        grade_fee = self._grade_fee(self.grade)
        with self.assertRaises(ValidationError):
            self.env['school.academic.year.fee.line'].create({
                'grade_fee_id': grade_fee.id,
                'name': 'Bad fee',
                'product_id': self.product_tuition.id,
                'amount': -10,
            })

    def test_grade_fee_plan_payment_terms(self):
        term = self.env['account.payment.term'].create({
            'name': 'Grade Plan 2 Installments',
            'line_ids': [
                (0, 0, {'value': 'percent', 'value_amount': 40, 'nb_days': 0}),
                (0, 0, {'value': 'percent', 'value_amount': 60, 'nb_days': 120}),
            ],
        })
        grade_fee = self._grade_fee(self.grade)
        grade_fee.payment_term_id = term
        self.assertEqual(grade_fee.payment_term_id, term)

    def test_grade_fee_max_applicants(self):
        grade_fee = self._grade_fee(self.grade)
        self.assertEqual(grade_fee.max_applicants, 0)
        grade_fee.max_applicants = 25
        self.assertEqual(grade_fee.max_applicants, 25)
        with self.assertRaises(ValidationError):
            grade_fee.max_applicants = -1


    def test_academic_year_state_workflow(self):
        self.assertEqual(self.year.state, 'draft')
        self.year.action_approve()
        self.assertEqual(self.year.state, 'approved')
        self.year.action_start()
        self.assertEqual(self.year.state, 'running')
        self.assertTrue(self.year.current)
        self.year.action_expire()
        self.assertEqual(self.year.state, 'expired')
        self.assertFalse(self.year.current)

        year2 = self.year.copy({'name': '2027/2028 Copy', 'current': False})
        self.assertEqual(year2.state, 'draft')
        year2.action_approve()
        year2.action_cancel()
        self.assertEqual(year2.state, 'cancel')
        year2.action_reset_draft()
        self.assertEqual(year2.state, 'draft')

        with self.assertRaises(UserError):
            self.year.action_approve()
