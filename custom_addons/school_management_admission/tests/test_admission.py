# -*- coding: utf-8 -*-

from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

# 1x1 PNG
_TEST_IMAGE = (
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQ'
    'AAAABJRU5ErkJggg=='
)


@tagged('post_install', '-at_install')
class TestSchoolAdmission(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school = cls.env['school.school'].create({
            'name': 'Admission School',
            'code': 'ADM-S',
        })
        cls.grade = cls.env['school.grade.level'].create({
            'name': 'Grade 2',
            'code': 'G2',
            'school_id': cls.school.id,
        })
        cls.product = cls.env.ref(
            'school_management_admission.product_school_admission_fee'
        )
        cls.year = cls.env['school.academic.year'].create({
            'name': '2026 Admission',
            'school_id': cls.school.id,
            'date_start': '2026-01-01',
            'date_end': '2026-12-31',
        })
        cls.year.action_approve()
        cls.year.action_start()
        cls.year._sync_grade_fee_plans()
        cls.grade_fee = cls.year.grade_fee_ids.filtered(
            lambda g: g.grade_level_id == cls.grade
        )[:1]
        cls.env['school.academic.year.fee.line'].create({
            'grade_fee_id': cls.grade_fee.id,
            'name': 'Admission Fee',
            'product_id': cls.product.id,
            'amount': 500.0,
        })

    def _student_line(self, name='Child One', **extra):
        vals = {
            'name': name,
            'grade_level_id': self.grade.id,
            'phone': '+201000000003',
            'image_1920': _TEST_IMAGE,
        }
        vals.update(extra)
        return (0, 0, vals)

    def _admission_vals(self, **extra):
        vals = {
            'school_id': self.school.id,
            'academic_year_id': self.year.id,
            'contact_name': 'Responsible Person',
            'email_from': 'responsible@example.com',
            'function': 'Engineer',
            'phone': '+201000000001',
            'mobile': '+201000000002',
            'street': '12 Nile Street',
            'city': 'Cairo',
            'fee_product_id': self.product.id,
            'student_line_ids': [self._student_line()],
        }
        vals.update(extra)
        return vals

    def _create_admission(self, **extra):
        return self.env['school.admission'].create(self._admission_vals(**extra))

    def test_student_fee_from_grade_fee_plan(self):
        admission = self._create_admission()
        line = admission.student_line_ids
        self.assertEqual(line.grade_fee_id, self.grade_fee)
        self.assertEqual(line.fee_amount, 500.0)
        self.assertEqual(admission.fee_amount, 500.0)

    def test_optional_services_add_to_fee_and_order(self):
        bus = self.env['school.academic.year.optional.service'].create({
            'grade_fee_id': self.grade_fee.id,
            'name': 'Bus subscription',
            'product_id': self.product.id,
            'billing_period': 'monthly',
            'amount': 90.0,
        })
        sport = self.env['school.academic.year.optional.service'].create({
            'grade_fee_id': self.grade_fee.id,
            'name': 'Sport activity',
            'product_id': self.product.id,
            'billing_period': 'term',
            'amount': 45.0,
        })
        once = self.env['school.academic.year.optional.service'].create({
            'grade_fee_id': self.grade_fee.id,
            'name': 'Uniform kit',
            'product_id': self.product.id,
            'billing_period': 'once',
            'amount': 40.0,
        })
        admission = self._create_admission()
        line = admission.student_line_ids
        line.optional_service_ids = [(6, 0, [bus.id, sport.id, once.id])]
        self.assertEqual(line.fee_base_amount, 500.0)
        self.assertEqual(line.fee_optional_amount, 40.0)
        self.assertEqual(line.fee_recurring_amount, 135.0)
        self.assertEqual(line.fee_amount, 540.0)
        self.assertEqual(admission.fee_amount, 540.0)
        self.assertEqual(admission.fee_recurring_amount, 135.0)

        admission.action_submit()
        admission.action_create_fee_order()
        fee_names = admission.fee_order_ids.order_line.filtered(
            lambda l: not l.display_type
        ).mapped('name')
        self.assertTrue(any('Uniform kit' in n for n in fee_names))
        self.assertFalse(any('Bus subscription' in n for n in fee_names))
        self.assertEqual(admission.fee_order_ids.school_fee_type, 'admission')
        self.assertEqual(
            sum(admission.fee_order_ids.order_line.filtered(
                lambda l: not l.display_type
            ).mapped('price_unit')),
            540.0,
        )
        # Monthly/term → separate subscriptions ending at academic year end
        self.assertEqual(len(admission.subscription_order_ids), 2)
        for sub in admission.subscription_order_ids:
            self.assertEqual(sub.school_fee_type, 'subscription')
            self.assertTrue(sub.is_subscription)
            self.assertEqual(sub.end_date, self.year.date_end)
            self.assertEqual(sub.state, 'sale')
        sub_names = ' '.join(admission.subscription_order_ids.mapped('client_order_ref'))
        self.assertIn('Bus subscription', sub_names)
        self.assertIn('Sport activity', sub_names)

    def test_total_fee_sums_student_lines(self):
        admission = self._create_admission(student_line_ids=[
            self._student_line('Child One'),
            self._student_line('Child Two'),
        ])
        self.assertEqual(admission.student_count, 2)
        self.assertEqual(admission.fee_amount, 1000.0)
        self.assertEqual(set(admission.student_line_ids.mapped('fee_amount')), {500.0})

    def test_submit_creates_responsible_and_child_partners(self):
        admission = self._create_admission()
        admission.action_submit()
        self.assertEqual(admission.state, 'submitted')
        self.assertTrue(admission.payer_id)
        self.assertEqual(admission.payer_id.name, 'Responsible Person')
        self.assertEqual(admission.payer_id.email, 'responsible@example.com')
        self.assertEqual(admission.payer_id.function, 'Engineer')
        self.assertFalse(admission.payer_id.parent_id)
        self.assertEqual(len(admission.student_line_ids), 1)
        line = admission.student_line_ids
        self.assertTrue(line.partner_id)
        self.assertEqual(line.partner_id.name, 'Child One')
        # Responsible is family root; student contact hangs under responsible.
        self.assertEqual(line.partner_id.parent_id, admission.payer_id)
        self.assertFalse(admission.payer_id.child_ids.filtered(
            lambda c: c != line.partner_id and c.name == admission.payer_id.name
        ))
        self.assertIn(admission.payer_id, admission.parent_ids)

    def test_sibling_admission_reuses_existing_responsible(self):
        first = self._create_admission()
        first.action_submit()
        first.action_create_fee_order()
        first.write({'state': 'paid'})
        first.action_convert_to_student()
        payer = first.payer_id
        self.assertTrue(payer)

        sibling = self._create_admission(
            contact_name='Responsible Person',
            email_from='responsible@example.com',
            student_line_ids=[self._student_line('Child Two')],
        )
        sibling.action_submit()
        self.assertEqual(sibling.payer_id, payer)
        self.assertEqual(sibling.student_line_ids.partner_id.parent_id, payer)
        sibling.write({'state': 'paid'})
        sibling.action_convert_to_student()
        new_student = sibling.student_line_ids.student_id
        self.assertTrue(new_student)
        self.assertEqual(new_student.parent_relation_ids.parent_id, payer)
        # One portal/family account linked to both students
        linked = self.env['school.parent.relation'].search([
            ('parent_id', '=', payer.id),
        ]).mapped('student_id')
        self.assertEqual(len(linked), 2)

    def test_existing_responsible_checkbox_reuses_partner(self):
        parent = self.env['res.partner'].create({
            'name': 'Existing Parent',
            'email': 'existing.parent@example.com',
            'phone': '+201555000111',
            'street': '9 Palm Street',
            'is_company': False,
        })
        partner_count_before = self.env['res.partner'].search_count([])
        admission = self._create_admission(
            responsible_is_existing=True,
            existing_responsible_id=parent.id,
            contact_name=False,
            email_from=False,
            phone=False,
            street=False,
            student_line_ids=[self._student_line('Sibling Kid')],
        )
        admission.action_submit()
        self.assertEqual(admission.payer_id, parent)
        self.assertEqual(admission.existing_responsible_id, parent)
        self.assertEqual(
            self.env['res.partner'].search_count([]),
            partner_count_before + 1,  # only the new student partner
        )
        self.assertEqual(admission.student_line_ids.partner_id.parent_id, parent)

    def _existing_family(self):
        parent = self.env['res.partner'].create({
            'name': 'Family Root',
            'email': 'family.root@example.com',
            'phone': '+201555000222',
            'street': '1 Family Street',
        })
        kid = self.env['res.partner'].create({
            'name': 'Existing  Kid',
            'parent_id': parent.id,
            'email': 'kid@example.com',
        })
        return parent, kid

    def test_existing_responsible_reuses_child_contact_by_name(self):
        parent, kid = self._existing_family()
        partner_count_before = self.env['res.partner'].search_count([])
        admission = self._create_admission(
            responsible_is_existing=True,
            existing_responsible_id=parent.id,
            contact_name=False, email_from=False, phone=False, street=False,
            student_line_ids=[
                self._student_line('existing kid'),
                self._student_line('Brand New Kid'),
            ],
        )
        admission.action_submit()
        lines = admission.student_line_ids
        self.assertEqual(lines[0].partner_id, kid)
        self.assertEqual(kid.email, 'kid@example.com')
        self.assertEqual(lines[1].partner_id.parent_id, parent)
        self.assertEqual(self.env['res.partner'].search_count([]), partner_count_before + 1)
        self.assertEqual(len(parent.child_ids), 2)

        admission.action_create_fee_order()
        admission.write({'state': 'paid'})
        admission.action_convert_to_student()
        self.assertEqual(lines[0].student_id.partner_id, kid)

    def test_selected_child_contact_and_reenrollment(self):
        parent, kid = self._existing_family()
        old_student = self.env['school.student'].create({
            'partner_id': kid.id,
            'school_id': self.school.id,
            'student_code': 'OLD-KID-1',
            'state': 'withdrawn',
        })
        line = self._student_line('Renamed Kid')
        line[2]['partner_id'] = kid.id
        admission = self._create_admission(
            responsible_is_existing=True,
            existing_responsible_id=parent.id,
            contact_name=False, email_from=False, phone=False, street=False,
            student_line_ids=[line],
        )
        self.assertEqual(admission.student_line_ids.responsible_partner_id, parent)
        admission.action_submit()
        self.assertEqual(admission.student_line_ids.partner_id, kid)
        admission.action_create_fee_order()
        admission.write({'state': 'paid'})
        admission.action_convert_to_student()
        self.assertEqual(admission.student_line_ids.student_id, old_student)
        self.assertEqual(old_student.state, 'enrolled')
        self.assertEqual(old_student.student_code, 'OLD-KID-1')

    def test_enrolled_child_contact_is_rejected(self):
        parent, kid = self._existing_family()
        self.env['school.student'].create({
            'partner_id': kid.id,
            'school_id': self.school.id,
            'student_code': 'ENR-KID-1',
            'state': 'enrolled',
        })
        admission = self._create_admission(
            responsible_is_existing=True,
            existing_responsible_id=parent.id,
            contact_name=False, email_from=False, phone=False, street=False,
            student_line_ids=[self._student_line('Existing Kid')],
        )
        with self.assertRaises(UserError):
            admission.action_submit()

    def test_submit_multiple_students(self):
        admission = self._create_admission(student_line_ids=[
            self._student_line('Child One'),
            self._student_line('Child Two'),
        ])
        admission.action_submit()
        self.assertEqual(admission.student_count, 2)
        self.assertEqual(
            set(admission.student_line_ids.mapped('partner_id.name')),
            {'Child One', 'Child Two'},
        )

    def test_create_fee_order_uses_grade_fee_lines(self):
        self.env['school.academic.year.fee.line'].create({
            'grade_fee_id': self.grade_fee.id,
            'name': 'Stamps',
            'product_id': self.product.id,
            'amount': 100.0,
        })
        admission = self._create_admission()
        admission.action_submit()
        admission.action_create_fee_order()
        self.assertEqual(admission.state, 'fee_pending')
        order = admission.fee_order_ids
        self.assertTrue(order)
        self.assertEqual(order.partner_id, admission.payer_id)
        self.assertEqual(order.partner_invoice_id, admission.payer_id)
        # Default setup creates one "Admission Fee" line (500) + Stamps (100)
        product_lines = order.order_line.filtered(lambda l: not l.display_type)
        self.assertEqual(len(product_lines), 2)
        self.assertEqual(
            set(product_lines.mapped('name')),
            {'Admission Fee', 'Stamps'},
        )
        self.assertEqual(set(product_lines.mapped('price_unit')), {500.0, 100.0})

    def test_create_fee_order_one_order_per_student(self):
        admission = self._create_admission(student_line_ids=[
            self._student_line('Child One'),
            self._student_line('Child Two'),
        ])
        admission.action_submit()
        admission.action_create_fee_order()
        self.assertEqual(admission.fee_order_count, 2)
        for line in admission.student_line_ids:
            order = line.sale_order_id
            self.assertTrue(order)
            self.assertEqual(order.school_admission_student_id, line)
            self.assertEqual(order.partner_id, admission.payer_id)
            self.assertEqual(order.state, 'sale')
            product_lines = order.order_line.filtered(lambda l: not l.display_type)
            self.assertEqual(product_lines.mapped('name'), ['Admission Fee'])
            self.assertIn(line.name, order.client_order_ref)
        self.assertEqual(sum(admission.fee_order_ids.mapped('amount_untaxed')), 1000.0)

        # Rebuilding keeps one order per student and adds orders for new students.
        admission.write({'student_line_ids': [self._student_line('Child Three')]})
        orders_before = admission.fee_order_ids
        admission.action_create_fee_order()
        self.assertEqual(admission.fee_order_count, 3)
        self.assertTrue(orders_before <= admission.fee_order_ids)

    def test_legacy_shared_order_is_split(self):
        admission = self._create_admission(student_line_ids=[
            self._student_line('Child One'),
            self._student_line('Child Two'),
        ])
        admission.action_submit()
        admission.action_create_fee_order()
        shared = admission.student_line_ids[0].sale_order_id
        admission.student_line_ids[1].sale_order_id.with_context(
            disable_cancel_warning=True).action_cancel()
        admission.student_line_ids[1].sale_order_id = shared
        self.assertEqual(admission.fee_order_count, 1)
        admission.action_create_fee_order()
        self.assertEqual(shared.state, 'cancel')
        self.assertEqual(admission.fee_order_count, 2)
        self.assertNotIn(shared, admission.fee_order_ids)

    def test_admission_paid_only_when_every_student_order_paid(self):
        admission = self._create_admission(student_line_ids=[
            self._student_line('Child One'),
            self._student_line('Child Two'),
        ])
        admission.action_submit()
        admission.action_create_fee_order()
        first, second = admission.student_line_ids.mapped('sale_order_id')
        for order in (first, second):
            order._create_invoices().action_post()
        self._pay(first.invoice_ids)
        self.assertEqual(admission.state, 'fee_pending')
        self.assertFalse(admission._is_fee_fully_paid())
        self._pay(second.invoice_ids)
        self.assertTrue(admission._is_fee_fully_paid())
        self.assertIn(admission.state, ('paid', 'done', 'waitlisted'))

    def _pay(self, invoices):
        self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=invoices.ids,
        ).create({})._create_payments()

    def test_rebuild_fee_order_lines(self):
        admission = self._create_admission()
        admission.action_submit()
        admission.action_create_fee_order()
        self.env['school.academic.year.fee.line'].create({
            'grade_fee_id': self.grade_fee.id,
            'name': 'Stamps',
            'product_id': self.product.id,
            'amount': 100.0,
        })
        admission.action_create_fee_order()
        product_lines = admission.fee_order_ids.order_line.filtered(
            lambda l: not l.display_type
        )
        self.assertEqual(len(product_lines), 2)
        self.assertIn('Stamps', product_lines.mapped('name'))

    def test_create_fee_order_requires_submit(self):
        admission = self._create_admission()
        with self.assertRaises(UserError):
            admission.action_create_fee_order()

    def test_convert_requires_paid(self):
        admission = self._create_admission()
        admission.action_submit()
        with self.assertRaises(UserError):
            admission.action_convert_to_student()

    def test_submit_paid_assigns_student_serial(self):
        admission = self._create_admission()
        admission.action_submit()
        admission.action_create_fee_order()
        admission.write({'state': 'paid'})
        admission.action_convert_to_student()
        self.assertEqual(admission.state, 'done')
        line = admission.student_line_ids
        self.assertTrue(line.student_id)
        self.assertTrue(line.student_id.student_code.startswith('STU/'))
        self.assertEqual(line.student_id.partner_id, line.partner_id)
        self.assertTrue(line.student_id.parent_relation_ids)
        self.assertEqual(
            line.student_id.parent_relation_ids.parent_id,
            admission.payer_id,
        )

    def test_mark_paid_auto_converts(self):
        admission = self._create_admission()
        admission.action_submit()
        admission.action_create_fee_order()
        with patch.object(type(admission), '_is_fee_fully_paid', lambda self: True):
            admission.action_mark_paid()
        self.assertEqual(admission.state, 'done')
        self.assertTrue(admission.student_line_ids.student_id)

    def test_school_defaults_from_context(self):
        admission = self.env['school.admission'].with_context(
            school_id=self.school.id,
        ).create({
            'contact_name': 'Ctx Responsible',
            'email_from': 'ctx@example.com',
            'phone': '+201111111111',
            'street': 'Street 1',
            'fee_product_id': self.product.id,
            'student_line_ids': [self._student_line('Kid')],
        })
        self.assertEqual(admission.school_id, self.school)
        self.assertEqual(admission.academic_year_id, self.year)

    def test_grade_fee_capacity_blocks_submit(self):
        plan = self.grade_fee
        self.assertTrue(plan)
        plan.max_applicants = 1
        first = self._create_admission()
        first.action_submit()
        plan.invalidate_recordset()
        self.assertEqual(plan.applied_count, 1)
        self.assertEqual(plan.applicant_count, 1)
        self.assertTrue(plan.is_full)
        action = plan.action_view_applicants()
        self.assertEqual(action['res_model'], 'school.admission')
        self.assertIn(first.id, action['domain'][0][2])

        second = self._create_admission(
            contact_name='Other',
            student_line_ids=[self._student_line('Child Two')],
        )
        with self.assertRaises(UserError):
            second.action_submit()

    def test_capacity_counts_student_lines(self):
        plan = self.grade_fee
        plan.max_applicants = 2
        admission = self._create_admission(student_line_ids=[
            self._student_line('Child One'),
            self._student_line('Child Two'),
        ])
        admission.action_submit()
        plan.invalidate_recordset()
        self.assertEqual(plan.applicant_count, 2)
        self.assertTrue(plan.is_full)

    def test_waitlist_when_class_full(self):
        school_class = self.env['school.class'].create({
            'name': 'Full Class',
            'code': 'FULL',
            'school_id': self.school.id,
            'academic_year_id': self.year.id,
            'grade_level_id': self.grade.id,
            'max_students': 1,
        })
        filler_partner = self.env['res.partner'].create({'name': 'Seat Filler'})
        self.env['school.student'].create({
            'partner_id': filler_partner.id,
            'school_id': self.school.id,
            'student_code': 'FILL-001',
            'grade_level_id': self.grade.id,
            'class_id': school_class.id,
            'state': 'enrolled',
        })
        admission = self._create_admission(student_line_ids=[
            self._student_line(class_id=school_class.id),
        ])
        admission.action_submit()
        admission.write({'state': 'paid'})
        admission.action_convert_to_student()
        self.assertEqual(admission.state, 'waitlisted')
        self.assertFalse(admission.student_line_ids.student_id)
        self.assertTrue(admission.student_line_ids.is_waitlisted)

    def test_refund_creates_credit_note(self):
        admission = self._create_admission()
        admission.action_submit()
        admission.action_create_fee_order()
        order = admission.fee_order_ids
        invoices = order.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice')
        if not invoices:
            invoices = order._create_invoices()
        invoices.filtered(lambda m: m.state == 'draft').action_post()
        admission.write({'state': 'paid'})
        admission.action_request_refund()
        self.assertEqual(admission.state, 'refund_pending')
        self.assertTrue(admission.refund_move_id)
        admission.action_confirm_refund()
        self.assertEqual(admission.state, 'refunded')
