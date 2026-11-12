# -*- coding: utf-8 -*-

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestSchoolParentRelation(SchoolManagementCase):

    def test_parent_cannot_be_student(self):
        with self.assertRaises(ValidationError):
            self.ParentRelation.create({
                'student_id': self.student.id,
                'parent_id': self.student.partner_id.id,
                'relation_type': 'guardian',
            })

    def test_unique_parent_link(self):
        with self.assertRaises(Exception):
            self.ParentRelation.create({
                'student_id': self.student.id,
                'parent_id': self.parent_partner.id,
                'relation_type': 'father',
            })
