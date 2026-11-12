# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import api, fields, models


class SchoolDemoLoaderLegal(models.AbstractModel):
    _inherit = 'school.demo.loader'

    @api.model
    def load_legal_demo(self):
        self.load_core_demo()
        if self._ref('school_management_legal.demo_case_misconduct'):
            return True

        school = self._ref('school_management.school_demo')
        student_06 = self._ref('school_management.demo_student_06')
        student_08 = self._ref('school_management.demo_student_08')
        teacher = self._ref('school_management.demo_teacher_brian')
        type_misc = self._ref('school_management_legal.case_type_misconduct')
        type_att = self._ref('school_management_legal.case_type_attendance')
        type_acad = self._ref('school_management_legal.case_type_academic_dishonesty')
        type_policy = self._ref('school_management_legal.case_type_policy_breach')
        if not all((school, student_06, student_08, teacher, type_misc, type_att, type_acad, type_policy)):
            return False

        company = school.company_id or self.env.company
        now = fields.Datetime.now()

        case_misc = self._ensure(
            'school_management_legal.demo_case_misconduct',
            'school.legal.case',
            {
                'school_id': school.id,
                'company_id': company.id,
                'party_type': 'student',
                'student_id': student_06.id,
                'case_type_id': type_misc.id,
                'severity': 'medium',
                'incident_date': now - timedelta(days=4),
                'summary': 'Disruptive behavior during class transition.',
                'state': 'under_review',
            },
        )
        self._ensure(
            'school_management_legal.demo_case_action_1',
            'school.legal.case.action',
            {
                'case_id': case_misc.id,
                'name': 'Parent contacted by phone',
                'action_date': fields.Datetime.now(),
                'user_id': self.env.user.id,
            },
        )

        self._ensure(
            'school_management_legal.demo_case_attendance',
            'school.legal.case',
            {
                'school_id': school.id,
                'company_id': company.id,
                'party_type': 'student',
                'student_id': student_08.id,
                'case_type_id': type_att.id,
                'severity': 'low',
                'incident_date': now - timedelta(days=12),
                'summary': 'Repeated unexplained absences.',
                'state': 'draft',
            },
        )

        self._ensure(
            'school_management_legal.demo_case_academic',
            'school.legal.case',
            {
                'school_id': school.id,
                'company_id': company.id,
                'party_type': 'student',
                'student_id': student_06.id,
                'case_type_id': type_acad.id,
                'severity': 'high',
                'incident_date': now - timedelta(days=20),
                'summary': 'Suspected copying during quiz.',
                'state': 'closed',
            },
        )

        self._ensure(
            'school_management_legal.demo_case_teacher_policy',
            'school.legal.case',
            {
                'school_id': school.id,
                'company_id': company.id,
                'party_type': 'teacher',
                'teacher_id': teacher.id,
                'case_type_id': type_policy.id,
                'severity': 'high',
                'incident_date': now - timedelta(days=8),
                'summary': 'Policy reminder after late grade submission.',
                'state': 'submitted',
            },
        )

        self._ensure(
            'school_management_legal.demo_case_cancelled',
            'school.legal.case',
            {
                'school_id': school.id,
                'company_id': company.id,
                'party_type': 'student',
                'student_id': student_08.id,
                'case_type_id': type_misc.id,
                'severity': 'low',
                'incident_date': now - timedelta(days=30),
                'summary': 'Opened in error — cancelled.',
                'state': 'cancelled',
            },
        )
        return True
