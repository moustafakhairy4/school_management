# -*- coding: utf-8 -*-

from odoo.tests import tagged
from odoo.addons.school_management.tests.common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestSchoolAutoPortal(SchoolManagementCase):

    def test_linking_parent_creates_portal_user(self):
        self.env['ir.config_parameter'].sudo().set_param('school.auto_portal_user', 'True')
        self.env['ir.config_parameter'].sudo().set_param('school.auto_portal_invite', 'False')

        parent = self.Partner.create({
            'name': 'Parent Dave',
            'email': 'dave.parent@example.com',
        })
        self.ParentRelation.create({
            'student_id': self.student.id,
            'parent_id': parent.id,
            'relation_type': 'father',
        })
        user = self.env['res.users'].with_context(active_test=False).search([
            ('partner_id', '=', parent.id),
        ], limit=1)
        self.assertTrue(user)
        self.assertTrue(user.has_group('base.group_portal'))
        self.assertEqual(user.login, 'dave.parent@example.com')

    def test_auto_portal_disabled(self):
        self.env['ir.config_parameter'].sudo().set_param('school.auto_portal_user', 'False')
        parent = self.Partner.create({
            'name': 'Parent Eve',
            'email': 'eve.parent@example.com',
        })
        self.ParentRelation.create({
            'student_id': self.student.id,
            'parent_id': parent.id,
            'relation_type': 'guardian',
        })
        user = self.env['res.users'].with_context(active_test=False).search([
            ('partner_id', '=', parent.id),
        ], limit=1)
        self.assertFalse(user)
