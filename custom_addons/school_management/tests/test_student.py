# -*- coding: utf-8 -*-

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestSchoolStudent(SchoolManagementCase):

    def test_get_parents_with_email(self):
        self.assertEqual(self.student.get_parents_with_email(), self.parent_partner)

    def test_action_state_methods(self):
        self.student.action_withdraw()
        self.assertEqual(self.student.state, 'withdrawn')
        self.student.action_enroll()
        self.assertEqual(self.student.state, 'enrolled')
        self.student.action_set_alumni()
        self.assertEqual(self.student.state, 'alumni')

    def test_class_consistency(self):
        other_school = self.School.create({'name': 'Other', 'code': 'OT'})
        with self.assertRaises(ValidationError):
            self.student.write({'school_id': other_school.id})
