# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields, http
from odoo.tests import HttpCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestActivitiesPortal(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school = cls.env['school.school'].create({'name': 'Portal Sports School', 'code': 'PSS'})
        cls.grade = cls.env['school.grade.level'].create({
            'name': 'Grade P', 'code': 'PSS-GP', 'school_id': cls.school.id,
        })
        cls.parent_user = new_test_user(
            cls.env, login='activity_parent', groups='base.group_portal', name='Activity Parent',
            email='activity.parent@example.com',
        )
        cls.child = cls.env['school.student'].create({
            'name': 'Sporty Child',
            'school_id': cls.school.id,
            'grade_level_id': cls.grade.id,
            'state': 'enrolled',
        })
        cls.env['school.parent.relation'].create({
            'student_id': cls.child.id,
            'parent_id': cls.parent_user.partner_id.id,
            'relation_type': 'mother',
        })
        cls.activity = cls.env['school.activity'].create({
            'name': 'Swimming Squad',
            'category_id': cls.env.ref('school_management_activities.activity_category_swimming').id,
            'school_id': cls.school.id,
            'date_start': fields.Date.today(),
            'date_end': fields.Date.today() + timedelta(days=60),
            'is_free': True,
        })
        cls.activity.action_open()
        cls.other_activity = cls.env['school.activity'].create({
            'name': 'Other School Club',
            'category_id': cls.env.ref('school_management_activities.activity_category_chess').id,
            'school_id': cls.env['school.school'].create({'name': 'Elsewhere', 'code': 'ELS'}).id,
            'date_start': fields.Date.today(),
            'date_end': fields.Date.today() + timedelta(days=60),
            'is_free': True,
        })
        cls.other_activity.action_open()

    def test_parent_lists_and_registers(self):
        self.authenticate('activity_parent', 'activity_parent')
        response = self.url_open('/my/activities')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Swimming Squad', response.text)
        self.assertNotIn('Other School Club', response.text)

        page = self.url_open('/my/activities/%s' % self.activity.id)
        self.assertIn('Sporty Child', page.text)

        response = self.url_open(
            '/my/activities/%s' % self.activity.id,
            data={'student_ids': self.child.id, 'csrf_token': http.Request.csrf_token(self)},
        )
        self.assertEqual(response.status_code, 200)
        registration = self.env['school.activity.registration'].search([
            ('activity_id', '=', self.activity.id), ('student_id', '=', self.child.id),
        ])
        self.assertEqual(registration.state, 'confirmed')
        self.assertEqual(registration.parent_id, self.parent_user.partner_id)

    def test_other_school_activity_redirects(self):
        self.authenticate('activity_parent', 'activity_parent')
        response = self.url_open('/my/activities/%s' % self.other_activity.id)
        self.assertTrue(response.url.endswith('/my/activities'))
