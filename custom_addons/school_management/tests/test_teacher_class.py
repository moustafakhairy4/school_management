# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestTeacherClass(SchoolManagementCase):

    def test_grade_subjects(self):
        self.assertEqual(
            set(self.grade.subject_ids.ids),
            {self.subject_math.id, self.subject_eng.id},
        )

    def test_academic_year_unique_current(self):
        today = fields.Date.today()
        with self.assertRaises(ValidationError):
            self.Year.create({
                'name': 'Other Year',
                'school_id': self.school.id,
                'date_start': today,
                'date_end': today + timedelta(days=30),
                'current': True,
            })

    def test_class_capacity(self):
        self.school_class.max_students = 1
        partner = self.Partner.create({'name': 'Extra Student'})
        with self.assertRaises(ValidationError):
            self.Student.create({
                'partner_id': partner.id,
                'school_id': self.school.id,
                'student_code': 'STU-002',
                'grade_level_id': self.grade.id,
                'class_id': self.school_class.id,
            })

    def test_teacher_creates_employee_automatically(self):
        teacher = self.Teacher.create({
            'name': 'Auto Employee Teacher',
            'work_email': 'auto.teacher@example.com',
            'school_id': self.school.id,
        })
        self.assertTrue(teacher.employee_id)
        self.assertEqual(teacher.employee_id.name, 'Auto Employee Teacher')
        self.assertEqual(teacher.employee_id.work_email, 'auto.teacher@example.com')

    def test_teacher_employee_unique(self):
        with self.assertRaises(Exception):
            self.Teacher.create({
                'employee_id': self.employee.id,
                'school_id': self.school.id,
            })

    def test_teacher_requires_name_without_employee(self):
        with self.assertRaises(ValidationError):
            self.Teacher.create({
                'school_id': self.school.id,
            })

    def test_action_view_students(self):
        action = self.school_class.action_view_students()
        self.assertEqual(action['res_model'], 'school.student')
