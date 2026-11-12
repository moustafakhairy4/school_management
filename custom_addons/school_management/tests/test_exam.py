# -*- coding: utf-8 -*-

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestSchoolExam(SchoolManagementCase):

    def _create_exam(self):
        return self.Exam.create({
            'name': 'Math Midterm',
            'school_id': self.school.id,
            'class_id': self.school_class.id,
            'subject_id': self.subject_math.id,
            'teacher_id': self.teacher.id,
            'max_score': 100,
        })

    def test_action_generate_results(self):
        exam = self._create_exam()
        exam.action_generate_results()
        self.assertEqual(len(exam.result_ids), 1)
        self.assertEqual(exam.result_ids.student_id, self.student)

    def test_score_range(self):
        exam = self._create_exam()
        exam.action_generate_results()
        with self.assertRaises(ValidationError):
            exam.result_ids.score = 120

    def test_mark_done_requires_results(self):
        exam = self._create_exam()
        with self.assertRaises(UserError):
            exam.action_mark_done()

    def test_send_results_requires_done(self):
        exam = self._create_exam()
        exam.action_generate_results()
        with self.assertRaises(UserError):
            exam.action_send_exam_results()

    def test_send_exam_results_success(self):
        exam = self._create_exam()
        exam.action_generate_results()
        exam.result_ids.score = 85
        exam.action_mark_done()
        exam.action_send_exam_results()
        self.assertEqual(exam.state, 'sent')
        self.assertTrue(exam.results_sent)
        self.assertTrue(exam.result_ids.parents_notified)

    def test_subject_must_belong_to_grade(self):
        other_subject = self.Subject.create({
            'name': 'History',
            'code': 'HIST',
            'school_id': self.school.id,
        })
        with self.assertRaises(ValidationError):
            self.Exam.create({
                'name': 'History Exam',
                'school_id': self.school.id,
                'class_id': self.school_class.id,
                'subject_id': other_subject.id,
                'teacher_id': self.teacher.id,
            })

    def test_action_reset_draft(self):
        exam = self._create_exam()
        exam.action_generate_results()
        exam.result_ids.score = 70
        exam.action_mark_done()
        exam.action_reset_draft()
        self.assertEqual(exam.state, 'draft')
