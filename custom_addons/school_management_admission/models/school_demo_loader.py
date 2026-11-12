# -*- coding: utf-8 -*-

from odoo import api, fields, models

# 1x1 PNG — satisfies required admission student photo
_DEMO_IMAGE = (
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='
)


class SchoolDemoLoaderAdmission(models.AbstractModel):
    _inherit = 'school.demo.loader'

    @api.model
    def load_admission_demo(self):
        self.load_core_demo()
        if self._ref('school_management_admission.demo_admission_draft'):
            return True

        school = self._ref('school_management.school_demo')
        year = self._ref('school_management.demo_year_current')
        grade_p1 = self._ref('school_management.grade_level_p1')
        grade_p2 = self._ref('school_management.grade_level_p2')
        fee_product = self._ref('school_management_admission.product_school_admission_fee')
        if not all((school, year, grade_p1, grade_p2, fee_product)):
            return False

        company = school.company_id or self.env.company
        currency = company.currency_id
        image = _DEMO_IMAGE

        self._ensure(
            'school_management_admission.demo_admission_tag_priority',
            'school.admission.tag',
            {'name': 'Priority Review', 'color': 3},
        )
        tag_sibling = self._ensure(
            'school_management_admission.demo_admission_tag_sibling',
            'school.admission.tag',
            {'name': 'Sibling', 'color': 5},
        )

        self._ensure(
            'school_management_admission.demo_admission_draft',
            'school.admission',
            {
                'school_id': school.id,
                'company_id': company.id,
                'academic_year_id': year.id,
                'contact_name': 'Maria Santos',
                'relation_type': 'mother',
                'email_from': 'maria.santos@example.com',
                'phone': '+1 555 0201',
                'street': '12 Oak Street',
                'fee_product_id': fee_product.id,
                'currency_id': currency.id,
                'state': 'draft',
                'priority': '1',
                'student_line_ids': [
                    (0, 0, {
                        'name': 'Pedro Santos',
                        'image_1920': image,
                        'grade_level_id': grade_p1.id,
                        'birth_date': fields.Date.to_date('2020-04-02'),
                        'gender': 'male',
                    }),
                ],
            },
        )

        self._ensure(
            'school_management_admission.demo_admission_submitted',
            'school.admission',
            {
                'school_id': school.id,
                'company_id': company.id,
                'academic_year_id': year.id,
                'contact_name': 'John Baker',
                'relation_type': 'father',
                'email_from': 'john.baker@example.com',
                'phone': '+1 555 0202',
                'street': '88 Pine Avenue',
                'fee_product_id': fee_product.id,
                'currency_id': currency.id,
                'state': 'submitted',
                'priority': '2',
                'tag_ids': [(6, 0, [tag_sibling.id])],
                'student_line_ids': [
                    (0, 0, {
                        'name': 'Lucy Baker',
                        'image_1920': image,
                        'grade_level_id': grade_p1.id,
                        'birth_date': fields.Date.to_date('2019-08-14'),
                        'gender': 'female',
                    }),
                    (0, 0, {
                        'name': 'Jack Baker',
                        'image_1920': image,
                        'grade_level_id': grade_p2.id,
                        'birth_date': fields.Date.to_date('2018-01-22'),
                        'gender': 'male',
                    }),
                ],
            },
        )

        self._ensure(
            'school_management_admission.demo_admission_fee_pending',
            'school.admission',
            {
                'school_id': school.id,
                'company_id': company.id,
                'academic_year_id': year.id,
                'contact_name': 'Aisha Khan',
                'relation_type': 'guardian',
                'email_from': 'aisha.khan@example.com',
                'phone': '+1 555 0203',
                'street': '5 Cedar Road',
                'fee_product_id': fee_product.id,
                'currency_id': currency.id,
                'state': 'fee_pending',
                'priority': '0',
                'student_line_ids': [
                    (0, 0, {
                        'name': 'Yusuf Khan',
                        'image_1920': image,
                        'grade_level_id': grade_p2.id,
                        'birth_date': fields.Date.to_date('2018-12-05'),
                        'gender': 'male',
                    }),
                ],
            },
        )

        self._ensure(
            'school_management_admission.demo_admission_waitlisted',
            'school.admission',
            {
                'school_id': school.id,
                'company_id': company.id,
                'academic_year_id': year.id,
                'contact_name': 'Claire Dubois',
                'relation_type': 'mother',
                'email_from': 'claire.dubois@example.com',
                'phone': '+1 555 0204',
                'street': '3 Maple Lane',
                'fee_product_id': fee_product.id,
                'currency_id': currency.id,
                'state': 'waitlisted',
                'priority': '3',
                'student_line_ids': [
                    (0, 0, {
                        'name': 'Amelie Dubois',
                        'image_1920': image,
                        'grade_level_id': grade_p1.id,
                        'birth_date': fields.Date.to_date('2019-05-19'),
                        'gender': 'female',
                        'is_waitlisted': True,
                    }),
                ],
            },
        )

        self._ensure(
            'school_management_admission.demo_admission_cancelled',
            'school.admission',
            {
                'school_id': school.id,
                'company_id': company.id,
                'academic_year_id': year.id,
                'contact_name': 'Robert Lee',
                'relation_type': 'father',
                'email_from': 'robert.lee@example.com',
                'phone': '+1 555 0205',
                'street': '77 Birch Court',
                'fee_product_id': fee_product.id,
                'currency_id': currency.id,
                'state': 'cancelled',
                'student_line_ids': [
                    (0, 0, {
                        'name': 'Kevin Lee',
                        'image_1920': image,
                        'grade_level_id': grade_p2.id,
                        'birth_date': fields.Date.to_date('2018-03-11'),
                        'gender': 'male',
                    }),
                ],
            },
        )

        self._ensure(
            'school_management_admission.demo_admission_withdrawn',
            'school.admission',
            {
                'school_id': school.id,
                'company_id': company.id,
                'academic_year_id': year.id,
                'contact_name': 'Fatima Alvi',
                'relation_type': 'aunt',
                'email_from': 'fatima.alvi@example.com',
                'phone': '+1 555 0206',
                'street': '19 Willow Way',
                'fee_product_id': fee_product.id,
                'currency_id': currency.id,
                'state': 'withdrawn',
                'student_line_ids': [
                    (0, 0, {
                        'name': 'Sara Alvi',
                        'image_1920': image,
                        'grade_level_id': grade_p1.id,
                        'birth_date': fields.Date.to_date('2019-09-09'),
                        'gender': 'female',
                    }),
                ],
            },
        )
        return True
