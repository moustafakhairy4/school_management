# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestSchoolLibrary(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school = cls.env['school.school'].create({
            'name': 'Library School',
            'code': 'LIB-S',
        })
        partner = cls.env['res.partner'].create({'name': 'Library Student'})
        cls.student = cls.env['school.student'].create({
            'partner_id': partner.id,
            'school_id': cls.school.id,
            'student_code': 'LIB-STU-001',
            'state': 'enrolled',
        })
        cls.book = cls.env['school.library.book'].create({
            'name': 'Python Basics',
            'author': 'Ada Lovelace',
            'isbn': '978-0000000001',
            'school_id': cls.school.id,
        })
        cls.copy = cls.env['school.library.copy'].create({
            'book_id': cls.book.id,
            'name': 'CPY-TEST-001',
            'location': 'A1',
        })

    def test_borrow_and_return_workflow(self):
        borrow = self.env['school.library.borrow'].create({
            'school_id': self.school.id,
            'student_id': self.student.id,
            'book_id': self.book.id,
            'copy_id': self.copy.id,
        })
        self.assertEqual(borrow.state, 'draft')
        borrow.action_confirm_borrow()
        self.assertEqual(borrow.state, 'borrowed')
        self.assertEqual(self.copy.state, 'borrowed')
        self.assertEqual(self.book.available_count, 0)
        self.assertEqual(self.student.library_active_borrow_count, 1)

        borrow.action_return()
        self.assertEqual(borrow.state, 'returned')
        self.assertTrue(borrow.return_date)
        self.assertEqual(self.copy.state, 'available')
        self.assertEqual(self.student.library_active_borrow_count, 0)

    def test_cannot_borrow_unavailable_copy(self):
        first = self.env['school.library.borrow'].create({
            'school_id': self.school.id,
            'student_id': self.student.id,
            'book_id': self.book.id,
            'copy_id': self.copy.id,
        })
        first.action_confirm_borrow()
        second_partner = self.env['res.partner'].create({'name': 'Second Student'})
        second_student = self.env['school.student'].create({
            'partner_id': second_partner.id,
            'school_id': self.school.id,
            'student_code': 'LIB-STU-002',
            'state': 'enrolled',
        })
        second = self.env['school.library.borrow'].create({
            'school_id': self.school.id,
            'student_id': second_student.id,
            'book_id': self.book.id,
            'copy_id': self.copy.id,
        })
        with self.assertRaises(UserError):
            second.action_confirm_borrow()

    def test_cron_marks_overdue(self):
        borrow = self.env['school.library.borrow'].create({
            'school_id': self.school.id,
            'student_id': self.student.id,
            'book_id': self.book.id,
            'copy_id': self.copy.id,
            'borrow_date': fields.Date.today() - timedelta(days=20),
            'due_date': fields.Date.today() - timedelta(days=5),
        })
        borrow.action_confirm_borrow()
        self.env['school.library.borrow']._cron_mark_overdue()
        self.assertEqual(borrow.state, 'overdue')

    def _overdue_borrow(self, days_late):
        borrow = self.env['school.library.borrow'].create({
            'school_id': self.school.id,
            'student_id': self.student.id,
            'book_id': self.book.id,
            'copy_id': self.copy.id,
            'borrow_date': fields.Date.today() - timedelta(days=14 + days_late),
            'due_date': fields.Date.today() - timedelta(days=days_late),
        })
        borrow.action_confirm_borrow()
        return borrow

    def test_late_return_fine(self):
        self.env['ir.config_parameter'].sudo().set_param('school_management_library.fine_per_day', '0.5')
        borrow = self._overdue_borrow(4)
        borrow.action_return()
        self.assertEqual(borrow.fine_amount, 2.0)
        self.assertEqual(borrow.fine_state, 'due')
        borrow.action_mark_fine_paid()
        self.assertEqual(borrow.fine_state, 'paid')

    def test_no_fine_when_disabled_and_lost_fee(self):
        borrow = self._overdue_borrow(3)
        borrow.action_return()
        self.assertEqual(borrow.fine_state, 'none')
        self.env['ir.config_parameter'].sudo().set_param('school_management_library.lost_book_fee', '25')
        lost = self.env['school.library.borrow'].create({
            'school_id': self.school.id,
            'student_id': self.student.id,
            'book_id': self.book.id,
            'copy_id': self.copy.id,
        })
        lost.action_confirm_borrow()
        lost.action_mark_lost()
        self.assertEqual(lost.fine_amount, 25)
        lost.action_waive_fine()
        self.assertEqual(lost.fine_state, 'waived')
