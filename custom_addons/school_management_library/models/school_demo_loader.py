# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import api, fields, models


class SchoolDemoLoaderLibrary(models.AbstractModel):
    _inherit = 'school.demo.loader'

    @api.model
    def load_library_demo(self):
        self.load_core_demo()
        if self._ref('school_management_library.demo_book_charlotte'):
            return True

        school = self._ref('school_management.school_demo')
        student_01 = self._ref('school_management.demo_student_01')
        student_04 = self._ref('school_management.demo_student_04')
        student_07 = self._ref('school_management.demo_student_07')
        if not all((school, student_01, student_04, student_07)):
            return False

        company = school.company_id or self.env.company
        today = fields.Date.context_today(self)

        book1 = self._ensure(
            'school_management_library.demo_book_charlotte',
            'school.library.book',
            {
                'name': "Charlotte's Web",
                'school_id': school.id,
                'company_id': company.id,
                'isbn': '978-0-06-440055-8',
                'author': 'E. B. White',
            },
        )
        book2 = self._ensure(
            'school_management_library.demo_book_hobbit',
            'school.library.book',
            {
                'name': 'The Hobbit',
                'school_id': school.id,
                'company_id': company.id,
                'isbn': '978-0-547-92822-7',
                'author': 'J. R. R. Tolkien',
            },
        )
        book3 = self._ensure(
            'school_management_library.demo_book_science',
            'school.library.book',
            {
                'name': 'Primary Science Lab Book',
                'school_id': school.id,
                'company_id': company.id,
                'author': 'Demo Curriculum',
            },
        )

        copy1a = self._ensure(
            'school_management_library.demo_copy_charlotte_a',
            'school.library.copy',
            {
                'name': 'LIB-DEMO-001',
                'book_id': book1.id,
                'location': 'Shelf A1',
                'state': 'available',
            },
        )
        copy1b = self._ensure(
            'school_management_library.demo_copy_charlotte_b',
            'school.library.copy',
            {
                'name': 'LIB-DEMO-002',
                'book_id': book1.id,
                'location': 'Shelf A1',
                'state': 'available',
            },
        )
        copy2a = self._ensure(
            'school_management_library.demo_copy_hobbit_a',
            'school.library.copy',
            {
                'name': 'LIB-DEMO-003',
                'book_id': book2.id,
                'location': 'Shelf B2',
                'state': 'available',
            },
        )
        self._ensure(
            'school_management_library.demo_copy_hobbit_maint',
            'school.library.copy',
            {
                'name': 'LIB-DEMO-004',
                'book_id': book2.id,
                'location': 'Repair desk',
                'state': 'maintenance',
            },
        )
        self._ensure(
            'school_management_library.demo_copy_science_lost',
            'school.library.copy',
            {
                'name': 'LIB-DEMO-005',
                'book_id': book3.id,
                'location': 'Missing',
                'state': 'lost',
            },
        )
        copy3a = self._ensure(
            'school_management_library.demo_copy_science_a',
            'school.library.copy',
            {
                'name': 'LIB-DEMO-006',
                'book_id': book3.id,
                'location': 'Shelf C3',
                'state': 'available',
            },
        )

        # Draft borrow
        self._ensure(
            'school_management_library.demo_borrow_draft',
            'school.library.borrow',
            {
                'school_id': school.id,
                'company_id': company.id,
                'student_id': student_01.id,
                'book_id': book1.id,
                'copy_id': copy1a.id,
                'borrow_date': today,
                'due_date': today + timedelta(days=14),
                'state': 'draft',
            },
        )

        # Active borrow
        borrow_active = self._ensure(
            'school_management_library.demo_borrow_active',
            'school.library.borrow',
            {
                'school_id': school.id,
                'company_id': company.id,
                'student_id': student_04.id,
                'book_id': book2.id,
                'copy_id': copy2a.id,
                'borrow_date': today - timedelta(days=5),
                'due_date': today + timedelta(days=9),
                'state': 'draft',
            },
        )
        if borrow_active.state == 'draft' and copy2a.state == 'available':
            borrow_active.action_confirm_borrow()

        # Overdue borrow
        borrow_overdue = self._ensure(
            'school_management_library.demo_borrow_overdue',
            'school.library.borrow',
            {
                'school_id': school.id,
                'company_id': company.id,
                'student_id': student_07.id,
                'book_id': book1.id,
                'copy_id': copy1b.id,
                'borrow_date': today - timedelta(days=30),
                'due_date': today - timedelta(days=10),
                'state': 'draft',
            },
        )
        if borrow_overdue.state == 'draft' and copy1b.state == 'available':
            borrow_overdue.action_confirm_borrow()
            borrow_overdue.write({'state': 'overdue'})

        # Returned borrow (use science copy)
        borrow_returned = self._ensure(
            'school_management_library.demo_borrow_returned',
            'school.library.borrow',
            {
                'school_id': school.id,
                'company_id': company.id,
                'student_id': student_01.id,
                'book_id': book3.id,
                'copy_id': copy3a.id,
                'borrow_date': today - timedelta(days=40),
                'due_date': today - timedelta(days=26),
                'state': 'draft',
            },
        )
        if borrow_returned.state == 'draft' and copy3a.state == 'available':
            borrow_returned.action_confirm_borrow()
            borrow_returned.action_return()

        return True
