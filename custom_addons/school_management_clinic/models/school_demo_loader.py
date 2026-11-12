# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import api, fields, models


class SchoolDemoLoaderClinic(models.AbstractModel):
    _inherit = 'school.demo.loader'

    @api.model
    def load_clinic_demo(self):
        self.load_core_demo()
        if self._ref('school_management_clinic.demo_doctor_jane'):
            return True

        school = self._ref('school_management.school_demo')
        student_02 = self._ref('school_management.demo_student_02')
        student_05 = self._ref('school_management.demo_student_05')
        student_08 = self._ref('school_management.demo_student_08')
        bandage = self._ref('school_management_clinic.product_school_medical_bandage')
        antiseptic = self._ref('school_management_clinic.product_school_medical_antiseptic')
        if not all((school, student_02, student_05, student_08, bandage, antiseptic)):
            return False

        company = school.company_id or self.env.company
        now = fields.Datetime.now()

        doctor = self._ensure(
            'school_management_clinic.demo_doctor_jane',
            'school.doctor',
            {
                'name': 'Dr. Jane Morales',
                'work_email': 'jane.morales@demo-school.example',
                'school_id': school.id,
                'company_id': company.id,
                'specialization': 'Pediatrics',
                'license_number': 'MD-DEMO-7788',
            },
        )

        self._ensure(
            'school_management_clinic.demo_visit_draft',
            'school.doctor.visit',
            {
                'school_id': school.id,
                'company_id': company.id,
                'doctor_id': doctor.id,
                'student_id': student_02.id,
                'visit_date': now,
                'reason': 'Headache after PE',
                'state': 'draft',
            },
        )

        visit_done = self._ensure(
            'school_management_clinic.demo_visit_done',
            'school.doctor.visit',
            {
                'school_id': school.id,
                'company_id': company.id,
                'doctor_id': doctor.id,
                'student_id': student_05.id,
                'visit_date': now - timedelta(days=2),
                'reason': 'Scraped knee on playground',
                'diagnosis': 'Minor abrasion',
                'treatment_notes': 'Cleaned and bandaged.',
                'state': 'draft',
                'line_ids': [
                    (0, 0, {
                        'product_id': antiseptic.id,
                        'quantity': 1.0,
                        'uom_id': antiseptic.uom_id.id,
                    }),
                    (0, 0, {
                        'product_id': bandage.id,
                        'quantity': 2.0,
                        'uom_id': bandage.uom_id.id,
                    }),
                ],
            },
        )
        if visit_done.state == 'draft':
            visit_done.action_confirm()
            # Skip action_done (stock scrap); mark completed for demo browsing
            visit_done.write({'state': 'done'})

        self._ensure(
            'school_management_clinic.demo_visit_cancelled',
            'school.doctor.visit',
            {
                'school_id': school.id,
                'company_id': company.id,
                'doctor_id': doctor.id,
                'student_id': student_08.id,
                'visit_date': now - timedelta(days=5),
                'reason': 'Scheduled checkup (cancelled)',
                'state': 'cancelled',
            },
        )
        return True
