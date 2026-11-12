# -*- coding: utf-8 -*-

from odoo.tests import tagged

from .common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestSchoolSchool(SchoolManagementCase):

    def test_compute_counts(self):
        self.school._compute_counts()
        self.assertEqual(self.school.student_count, 1)
        self.assertEqual(self.school.teacher_count, 1)
        self.assertEqual(self.school.class_count, 1)
        # Default KG/Primary/Secondary grades + test Grade 1
        self.assertGreaterEqual(self.school.grade_level_count, 11)

    def test_action_views(self):
        self.assertEqual(self.school.action_view_students()['res_model'], 'school.student')
        self.assertEqual(self.school.action_view_teachers()['res_model'], 'school.teacher')
        self.assertEqual(self.school.action_view_classes()['res_model'], 'school.class')
        action = self.school.action_view_grades()
        self.assertEqual(action['res_model'], 'school.grade.level')
        self.assertEqual(action['domain'], [('school_id', '=', self.school.id)])

    def test_school_code_unique(self):
        with self.assertRaises(Exception):
            self.School.create({'name': 'Dup', 'code': 'DS1'})

    def test_school_belongs_to_company(self):
        self.assertTrue(self.school.company_id)
        self.assertEqual(self.school.company_id, self.env.company)
        school = self.School.create({
            'name': 'Company School',
            'code': 'CS1',
            'company_id': self.env.company.id,
        })
        self.assertEqual(school.company_id, self.env.company)
        self.assertEqual(self.student.company_id, self.school.company_id)
        self.assertEqual(self.teacher.company_id, self.school.company_id)
        self.assertEqual(self.teacher.employee_id.company_id, self.school.company_id)
