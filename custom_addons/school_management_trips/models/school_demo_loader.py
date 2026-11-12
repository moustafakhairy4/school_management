# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import api, fields, models


class SchoolDemoLoaderTrips(models.AbstractModel):
    _inherit = 'school.demo.loader'

    @api.model
    def load_trips_demo(self):
        self.load_core_demo()
        if self._ref('school_management_trips.demo_trip_museum'):
            return True

        school = self._ref('school_management.school_demo')
        class_p1a = self._ref('school_management.demo_class_p1a')
        class_p2a = self._ref('school_management.demo_class_p2a')
        student_01 = self._ref('school_management.demo_student_01')
        student_04 = self._ref('school_management.demo_student_04')
        parent_mother = self._ref('school_management.demo_parent_mother_sarah')
        parent_grandma = self._ref('school_management.demo_parent_grandmother_anna')
        trip_product = self._ref('school_management_trips.product_school_trip_fee')
        if not all((
            school, class_p1a, class_p2a, student_01, student_04,
            parent_mother, parent_grandma, trip_product,
        )):
            return False

        company = school.company_id or self.env.company
        now = fields.Datetime.now()

        trip_paid = self._ensure(
            'school_management_trips.demo_trip_museum',
            'school.trip',
            {
                'name': 'Natural History Museum',
                'school_id': school.id,
                'company_id': company.id,
                'class_ids': [(6, 0, [class_p1a.id, class_p2a.id])],
                'date_start': now + timedelta(days=21),
                'date_end': now + timedelta(days=21, hours=6),
                'registration_deadline': now + timedelta(days=14),
                'destination': 'City Natural History Museum',
                'is_free': False,
                'fee_amount': 35.0,
                'product_id': trip_product.id,
                'max_seats': 40,
                'consent_text': '<p>I authorize my child to attend this school trip.</p>',
                'state': 'published',
            },
        )
        trip_free = self._ensure(
            'school_management_trips.demo_trip_park',
            'school.trip',
            {
                'name': 'Local Park Nature Walk',
                'school_id': school.id,
                'company_id': company.id,
                'class_ids': [(6, 0, [class_p1a.id])],
                'date_start': now + timedelta(days=10),
                'date_end': now + timedelta(days=10, hours=3),
                'destination': 'Riverside Park',
                'is_free': True,
                'fee_amount': 0.0,
                'max_seats': 25,
                'consent_text': '<p>Free outdoor activity consent.</p>',
                'state': 'draft',
            },
        )
        self._ensure(
            'school_management_trips.demo_trip_cancelled',
            'school.trip',
            {
                'name': 'Zoo Visit (Cancelled)',
                'school_id': school.id,
                'company_id': company.id,
                'class_ids': [(6, 0, [class_p2a.id])],
                'date_start': now + timedelta(days=40),
                'is_free': True,
                'fee_amount': 0.0,
                'state': 'cancelled',
            },
        )

        self._ensure(
            'school_management_trips.demo_reg_draft',
            'school.trip.registration',
            {
                'trip_id': trip_paid.id,
                'student_id': student_01.id,
                'parent_id': parent_mother.id,
                'consent_accepted': False,
                'state': 'draft',
            },
        )
        reg_approved = self._ensure(
            'school_management_trips.demo_reg_approved',
            'school.trip.registration',
            {
                'trip_id': trip_paid.id,
                'student_id': student_04.id,
                'parent_id': parent_grandma.id,
                'consent_accepted': True,
                'state': 'draft',
            },
        )
        if reg_approved.state == 'draft' and hasattr(reg_approved, 'action_approve'):
            try:
                reg_approved.action_approve()
            except Exception:
                reg_approved.write({'state': 'approved', 'consent_accepted': True})

        self._ensure(
            'school_management_trips.demo_reg_cancelled',
            'school.trip.registration',
            {
                'trip_id': trip_free.id,
                'student_id': student_01.id,
                'parent_id': parent_mother.id,
                'consent_accepted': True,
                'state': 'cancelled',
            },
        )
        return True
