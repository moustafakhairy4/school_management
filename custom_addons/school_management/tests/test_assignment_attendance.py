# -*- coding: utf-8 -*-

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestTeachingAssignmentTimetableAttendance(SchoolManagementCase):

    def test_teaching_assignment_unique_and_name(self):
        assignment = self.env['school.teaching.assignment'].create({
            'school_id': self.school.id,
            'class_id': self.school_class.id,
            'subject_id': self.subject_math.id,
            'teacher_id': self.teacher.id,
        })
        self.assertIn(self.subject_math.name, assignment.name)
        self.assertIn(self.teacher.name, assignment.name)
        with self.assertRaises(Exception):
            self.env['school.teaching.assignment'].create({
                'school_id': self.school.id,
                'class_id': self.school_class.id,
                'subject_id': self.subject_math.id,
                'teacher_id': self.teacher.id,
            })

    def test_teaching_assignment_subject_must_be_in_grade(self):
        other = self.env['school.subject'].create({
            'name': 'History',
            'code': 'HIS',
            'school_id': self.school.id,
        })
        with self.assertRaises(ValidationError):
            self.env['school.teaching.assignment'].create({
                'school_id': self.school.id,
                'class_id': self.school_class.id,
                'subject_id': other.id,
                'teacher_id': self.teacher.id,
            })

    def test_timetable_slot_hours_and_assignment_link(self):
        assignment = self.env['school.teaching.assignment'].create({
            'school_id': self.school.id,
            'class_id': self.school_class.id,
            'subject_id': self.subject_eng.id,
            'teacher_id': self.teacher.id,
        })
        timetable = self.env['school.timetable'].create({
            'name': 'Week A',
            'school_id': self.school.id,
            'class_id': self.school_class.id,
            'line_ids': [(0, 0, {
                'day_of_week': '0',
                'hour_from': 8.0,
                'hour_to': 9.0,
                'subject_id': self.subject_eng.id,
                'teacher_id': self.teacher.id,
                'assignment_id': assignment.id,
            })],
        })
        self.assertEqual(timetable.line_count, 1)
        with self.assertRaises(ValidationError):
            self.env['school.timetable.line'].create({
                'timetable_id': timetable.id,
                'day_of_week': '1',
                'hour_from': 10.0,
                'hour_to': 9.0,
                'subject_id': self.subject_math.id,
                'teacher_id': self.teacher.id,
            })

    def test_attendance_generate_confirm_and_capacity(self):
        self.assertFalse(self.school_class.is_full)
        self.assertEqual(self.school_class.seats_available, 29)
        sheet = self.env['school.attendance.sheet'].create({
            'school_id': self.school.id,
            'class_id': self.school_class.id,
            'teacher_id': self.teacher.id,
            'subject_id': self.subject_math.id,
        })
        sheet.action_generate_lines()
        self.assertEqual(len(sheet.line_ids), 1)
        self.assertEqual(sheet.line_ids.status, 'present')
        sheet.line_ids.status = 'absent'
        sheet.action_confirm()
        self.assertEqual(sheet.state, 'done')
        self.assertEqual(sheet.absent_count, 1)

    def test_class_capacity_blocks_extra_students(self):
        small = self.env['school.class'].create({
            'name': 'Tiny',
            'code': 'TINY',
            'school_id': self.school.id,
            'academic_year_id': self.year.id,
            'grade_level_id': self.grade.id,
            'max_students': 1,
        })
        partner = self.env['res.partner'].create({'name': 'Overflow'})
        # Move existing student first then create another into the tiny class
        self.student.class_id = small
        with self.assertRaises(ValidationError):
            self.env['school.student'].create({
                'partner_id': partner.id,
                'school_id': self.school.id,
                'student_code': 'STU-OVER',
                'grade_level_id': self.grade.id,
                'class_id': small.id,
            })
