# -*- coding: utf-8 -*-

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestSchoolParentRequest(SchoolManagementCase):

    def test_submit_question(self):
        req = self.env['school.parent.request'].create({
            'parent_id': self.parent_partner.id,
            'student_id': self.student.id,
            'request_type': 'question',
            'subject': 'Homework clarification',
            'description': 'Can you clarify the math homework?',
        })
        self.assertTrue(req.name.startswith('PREQ/'))
        req.action_submit()
        self.assertEqual(req.state, 'submitted')
        req.action_in_progress()
        req.response = 'Please check page 12.'
        req.action_answer()
        self.assertEqual(req.state, 'answered')

    def test_sick_leave_requires_dates(self):
        with self.assertRaises(ValidationError):
            self.env['school.parent.request'].create({
                'parent_id': self.parent_partner.id,
                'student_id': self.student.id,
                'request_type': 'sick_leave',
                'subject': 'Long sick leave',
                'description': 'Student needs two weeks leave.',
            })

    def test_sick_leave_approve(self):
        req = self.env['school.parent.request'].create({
            'parent_id': self.parent_partner.id,
            'student_id': self.student.id,
            'request_type': 'sick_leave',
            'subject': 'Long sick leave',
            'description': 'Doctor recommended rest.',
            'date_from': '2026-11-10',
            'date_to': '2026-11-24',
        })
        req.action_submit()
        req.action_approve()
        self.assertEqual(req.state, 'approved')

    def test_parent_must_be_linked(self):
        other = self.env['res.partner'].create({'name': 'Other Parent'})
        with self.assertRaises(ValidationError):
            self.env['school.parent.request'].create({
                'parent_id': other.id,
                'student_id': self.student.id,
                'request_type': 'question',
                'subject': 'Not allowed',
                'description': 'Should fail',
            })
