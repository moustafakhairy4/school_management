# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestSchoolMedicalProfile(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school = cls.env['school.school'].create({'name': 'Med School', 'code': 'MED-S'})
        cls.grade = cls.env['school.grade.level'].create({
            'name': 'Grade M', 'code': 'GM', 'school_id': cls.school.id,
        })
        cls.student = cls.env['school.student'].create({
            'name': 'Allergic Kid',
            'school_id': cls.school.id,
            'grade_level_id': cls.grade.id,
        })
        cls.parent = cls.env['res.partner'].create({'name': 'Med Parent', 'email': 'medparent@example.com'})
        cls.env['school.parent.relation'].create({
            'student_id': cls.student.id,
            'parent_id': cls.parent.id,
            'relation_type': 'father',
        })
        cls.doctor = cls.env['school.doctor'].create({
            'name': 'Dr. Med',
            'school_id': cls.school.id,
            'work_email': 'drmed@example.com',
        })

    def test_medical_alert_summarises_severe_shared_conditions(self):
        Condition = self.env['school.medical.condition']
        Condition.create({
            'student_id': self.student.id, 'name': 'Hay fever', 'severity': 'mild',
        })
        self.assertFalse(self.student.has_medical_alert)
        Condition.create({
            'student_id': self.student.id, 'name': 'Peanut allergy',
            'severity': 'life_threatening', 'action_plan': 'EpiPen in bag',
        })
        Condition.create({
            'student_id': self.student.id, 'name': 'Private condition',
            'severity': 'severe', 'share_with_staff': False,
        })
        self.assertTrue(self.student.has_medical_alert)
        self.assertEqual(self.student.medical_alert, 'Peanut allergy')

    def test_clearance_and_vaccination_dates(self):
        today = fields.Date.today()
        self.assertFalse(self.student.is_medically_cleared())
        self.student.medical_clearance_expiry = today + timedelta(days=30)
        self.assertTrue(self.student.is_medically_cleared())
        self.assertFalse(self.student.is_medically_cleared(today + timedelta(days=31)))
        with self.assertRaises(ValidationError):
            self.env['school.vaccination'].create({
                'student_id': self.student.id,
                'name': 'MMR',
                'date': today,
                'next_due_date': today,
            })

    def test_visit_completion_notifies_parents(self):
        visit = self.env['school.doctor.visit'].create({
            'school_id': self.school.id,
            'doctor_id': self.doctor.id,
            'student_id': self.student.id,
            'reason': 'Headache',
            'temperature': 38.2,
            'outcome': 'sent_home',
        })
        visit.action_done()
        self.assertTrue(visit.parent_notified)
        mail = self.env['mail.mail'].search([('model', '=', 'school.doctor.visit'), ('res_id', '=', visit.id)])
        self.assertTrue(mail)
        self.assertIn(self.parent, mail.recipient_ids)
