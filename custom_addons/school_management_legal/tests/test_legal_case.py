# -*- coding: utf-8 -*-

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestSchoolLegalCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school = cls.env['school.school'].create({
            'name': 'Legal School',
            'code': 'LEG-S',
        })
        cls.student = cls.env['school.student'].create({
            'name': 'Legal Student',
            'school_id': cls.school.id,
            'student_code': 'LEG-STU-1',
        })
        cls.teacher = cls.env['school.teacher'].create({
            'name': 'Legal Teacher',
            'school_id': cls.school.id,
            'work_email': 'legal.teacher@example.com',
        })
        cls.case_type_student = cls.env.ref(
            'school_management_legal.case_type_academic_dishonesty'
        )
        cls.case_type_teacher = cls.env.ref(
            'school_management_legal.case_type_policy_breach'
        )
        cls.case_type_both = cls.env.ref(
            'school_management_legal.case_type_misconduct'
        )

    def _create_student_case(self, **extra):
        vals = {
            'party_type': 'student',
            'school_id': self.school.id,
            'student_id': self.student.id,
            'case_type_id': self.case_type_student.id,
            'summary': 'Cheating during exam',
            'severity': 'high',
        }
        vals.update(extra)
        return self.env['school.legal.case'].create(vals)

    def _create_teacher_case(self, **extra):
        vals = {
            'party_type': 'teacher',
            'school_id': self.school.id,
            'teacher_id': self.teacher.id,
            'case_type_id': self.case_type_teacher.id,
            'summary': 'Policy breach',
            'severity': 'high',
        }
        vals.update(extra)
        return self.env['school.legal.case'].create(vals)

    def test_student_case_full_workflow(self):
        case = self._create_student_case()
        self.assertTrue(case.name.startswith('LEG/'))
        case.action_submit()
        self.assertEqual(case.state, 'submitted')
        case.action_start_review()
        self.assertEqual(case.state, 'under_review')
        case.action_schedule_hearing()
        self.assertEqual(case.state, 'hearing')
        case.write({
            'sanction': 'warning',
            'decision': '<p>Written warning issued.</p>',
        })
        case.action_record_decision()
        self.assertEqual(case.state, 'decision')
        self.assertTrue(case.decision_date)
        case.action_close()
        self.assertEqual(case.state, 'closed')
        self.assertTrue(case.closed_date)

    def test_teacher_case_workflow(self):
        case = self._create_teacher_case()
        case.action_submit()
        case.action_start_review()
        case.action_schedule_hearing()
        case.write({'sanction': 'suspension', 'decision': '<p>Suspended 3 days.</p>'})
        case.action_record_decision()
        case.action_close()
        self.assertEqual(case.state, 'closed')
        self.assertEqual(self.teacher.legal_case_count, 1)

    def test_party_constraints(self):
        with self.assertRaises(ValidationError):
            self._create_student_case(student_id=False)
        with self.assertRaises(ValidationError):
            self._create_teacher_case(teacher_id=False)

    def test_case_type_party_mismatch(self):
        with self.assertRaises(ValidationError):
            self._create_teacher_case(case_type_id=self.case_type_student.id)

    def test_decision_requires_content(self):
        case = self._create_student_case(case_type_id=self.case_type_both.id)
        case.action_submit()
        case.action_start_review()
        case.action_schedule_hearing()
        with self.assertRaises(UserError):
            case.action_record_decision()

    def test_action_log(self):
        case = self._create_student_case(case_type_id=self.case_type_both.id)
        self.env['school.legal.case.action'].create({
            'case_id': case.id,
            'name': 'Interviewed student',
            'notes': 'Student admitted the mistake.',
        })
        case.invalidate_recordset()
        self.assertEqual(case.action_count, 1)

    def test_student_create_case_action(self):
        action = self.student.action_create_legal_case()
        self.assertEqual(action['res_model'], 'school.legal.case')
        self.assertEqual(action['context']['default_student_id'], self.student.id)

    def test_cannot_cancel_closed(self):
        case = self._create_student_case(case_type_id=self.case_type_both.id)
        case.write({
            'state': 'closed',
            'sanction': 'none',
            'decision': '<p>Closed</p>',
        })
        with self.assertRaises(UserError):
            case.action_cancel()
