# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.tests.common import TransactionCase


class SchoolManagementCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.School = cls.env['school.school']
        cls.Year = cls.env['school.academic.year']
        cls.GradeLevel = cls.env['school.grade.level']
        cls.Subject = cls.env['school.subject']
        cls.Teacher = cls.env['school.teacher']
        cls.Class = cls.env['school.class']
        cls.Student = cls.env['school.student']
        cls.ParentRelation = cls.env['school.parent.relation']
        cls.Exam = cls.env['school.exam']
        cls.ExamResult = cls.env['school.exam.result']
        cls.Partner = cls.env['res.partner']

        cls.school = cls.School.create({
            'name': 'Demo School',
            'code': 'DS1',
            'email': 'school@example.com',
        })
        today = fields.Date.today()
        cls.year = cls.Year.create({
            'name': '2026/2027',
            'school_id': cls.school.id,
            'date_start': today,
            'date_end': today + timedelta(days=365),
            'current': True,
        })
        cls.grade = cls.GradeLevel.create({
            'name': 'Grade 1',
            'code': 'G1',
            'school_id': cls.school.id,
        })
        cls.subject_math = cls.Subject.create({
            'name': 'Mathematics',
            'code': 'MATH',
            'school_id': cls.school.id,
        })
        cls.subject_eng = cls.Subject.create({
            'name': 'English',
            'code': 'ENG',
            'school_id': cls.school.id,
        })
        cls.env['school.grade.subject'].create({
            'grade_level_id': cls.grade.id,
            'subject_id': cls.subject_math.id,
        })
        cls.env['school.grade.subject'].create({
            'grade_level_id': cls.grade.id,
            'subject_id': cls.subject_eng.id,
        })

        cls.teacher = cls.Teacher.create({
            'name': 'Teacher Alice',
            'work_email': 'teacher@example.com',
            'school_id': cls.school.id,
            'subject_ids': [(6, 0, [cls.subject_math.id])],
        })
        cls.employee = cls.teacher.employee_id
        cls.school_class = cls.Class.create({
            'name': 'Grade 1 - A',
            'code': 'G1A',
            'school_id': cls.school.id,
            'academic_year_id': cls.year.id,
            'grade_level_id': cls.grade.id,
            'homeroom_teacher_id': cls.teacher.id,
            'max_students': 30,
        })

        cls.student_partner = cls.Partner.create({
            'name': 'Student Bob',
            'email': 'bob@example.com',
        })
        cls.parent_partner = cls.Partner.create({
            'name': 'Parent Carol',
            'email': 'carol@example.com',
        })
        cls.student = cls.Student.create({
            'partner_id': cls.student_partner.id,
            'school_id': cls.school.id,
            'student_code': 'STU-001',
            'grade_level_id': cls.grade.id,
            'class_id': cls.school_class.id,
        })
        cls.parent_relation = cls.ParentRelation.create({
            'student_id': cls.student.id,
            'parent_id': cls.parent_partner.id,
            'relation_type': 'mother',
        })
