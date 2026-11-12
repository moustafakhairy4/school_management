# -*- coding: utf-8 -*-

from odoo import api, fields, models


class SchoolDemoLoaderAccounting(models.AbstractModel):
    _inherit = 'school.demo.loader'

    @api.model
    def load_accounting_demo(self):
        self.load_core_demo()
        if self._ref('school_management_accounting.demo_fee_structure_tuition'):
            return True

        school = self._ref('school_management.school_demo')
        year = self._ref('school_management.demo_year_current')
        grade_p1 = self._ref('school_management.grade_level_p1')
        student_01 = self._ref('school_management.demo_student_01')
        student_02 = self._ref('school_management.demo_student_02')
        student_04 = self._ref('school_management.demo_student_04')
        student_07 = self._ref('school_management.demo_student_07')
        product_tuition = self._ref('school_management.demo_product_tuition')
        product_bus = self._ref('school_management.demo_product_bus_opt')
        payment_term = self._ref('school_management.demo_payment_term_3')
        if not all((
            school, year, grade_p1, student_01, student_02, student_04, student_07,
            product_tuition, product_bus,
        )):
            return False

        company = school.company_id or self.env.company

        tuition_structure = self._ensure(
            'school_management_accounting.demo_fee_structure_tuition',
            'school.fee.structure',
            {
                'name': 'Demo Primary Tuition 2026/2027',
                'fee_type': 'tuition',
                'school_id': school.id,
                'company_id': company.id,
                'grade_level_id': grade_p1.id,
                'academic_year_id': year.id,
                'product_id': product_tuition.id,
                'amount_total': 2200,
                'payment_term_id': payment_term.id if payment_term else False,
            },
        )
        other_structure = self._ensure(
            'school_management_accounting.demo_fee_structure_other',
            'school.fee.structure',
            {
                'name': 'Demo Uniform Pack',
                'fee_type': 'other',
                'school_id': school.id,
                'company_id': company.id,
                'product_id': product_tuition.id,
                'amount_total': 120,
            },
        )
        bus_structure = self._ensure(
            'school_management_accounting.demo_fee_structure_bus',
            'school.fee.structure',
            {
                'name': 'Demo Annual Bus Fee',
                'fee_type': 'bus',
                'school_id': school.id,
                'company_id': company.id,
                'product_id': product_bus.id,
                'amount_total': 900,
                'payment_term_id': payment_term.id if payment_term else False,
            },
        )

        self._ensure(
            'school_management_accounting.demo_fee_draft',
            'school.fee',
            {
                'student_id': student_01.id,
                'fee_structure_id': tuition_structure.id,
                'amount_total': 2200,
                'payment_term_id': payment_term.id if payment_term else False,
                'state': 'draft',
            },
        )
        self._ensure(
            'school_management_accounting.demo_fee_open',
            'school.fee',
            {
                'student_id': student_04.id,
                'fee_structure_id': other_structure.id,
                'amount_total': 120,
                'state': 'open',
            },
        )
        self._ensure(
            'school_management_accounting.demo_fee_paid',
            'school.fee',
            {
                'student_id': student_07.id,
                'fee_structure_id': other_structure.id,
                'amount_total': 120,
                'state': 'paid',
            },
        )
        self._ensure(
            'school_management_accounting.demo_fee_cancelled',
            'school.fee',
            {
                'student_id': student_01.id,
                'fee_structure_id': other_structure.id,
                'amount_total': 120,
                'state': 'cancelled',
            },
        )

        brand = self._ensure(
            'school_management_accounting.demo_fleet_brand',
            'fleet.vehicle.model.brand',
            {'name': 'Demo School Bus Brand'},
        )
        model = self._ensure(
            'school_management_accounting.demo_fleet_model',
            'fleet.vehicle.model',
            {
                'name': 'Demo School Bus',
                'brand_id': brand.id,
            },
        )
        vehicle = self._ensure(
            'school_management_accounting.demo_fleet_vehicle',
            'fleet.vehicle',
            {
                'model_id': model.id,
                'license_plate': 'DEMO-BUS-1',
                'seats': 40,
            },
        )
        route = self._ensure(
            'school_management_accounting.demo_bus_route_north',
            'school.bus.route',
            {
                'name': 'North Campus Route',
                'code': 'N-DEMO',
                'school_id': school.id,
                'company_id': company.id,
                'vehicle_id': vehicle.id,
                'fee_structure_id': bus_structure.id,
                'capacity': 40,
            },
        )
        stop = self._ensure(
            'school_management_accounting.demo_bus_stop_main',
            'school.bus.stop',
            {
                'name': 'Main Gate Stop',
                'route_id': route.id,
                'pickup_time': 7.25,
                'dropoff_time': 15.5,
            },
        )
        self._ensure(
            'school_management_accounting.demo_bus_stop_park',
            'school.bus.stop',
            {
                'name': 'Central Park Stop',
                'route_id': route.id,
                'pickup_time': 7.5,
                'dropoff_time': 15.75,
            },
        )

        app_draft = self._ensure(
            'school_management_accounting.demo_bus_app_draft',
            'school.bus.application',
            {
                'student_id': student_01.id,
                'route_id': route.id,
                'stop_id': stop.id,
                'application_date': fields.Date.context_today(self),
                'state': 'draft',
            },
        )
        _ = app_draft

        app_submitted = self._ensure(
            'school_management_accounting.demo_bus_app_submitted',
            'school.bus.application',
            {
                'student_id': student_04.id,
                'route_id': route.id,
                'stop_id': stop.id,
                'application_date': fields.Date.context_today(self),
                'state': 'submitted',
            },
        )
        _ = app_submitted

        app_approved = self._ensure(
            'school_management_accounting.demo_bus_app_approved',
            'school.bus.application',
            {
                'student_id': student_07.id,
                'route_id': route.id,
                'stop_id': stop.id,
                'application_date': fields.Date.context_today(self),
                'state': 'draft',
            },
        )
        if app_approved.state == 'draft':
            app_approved.action_submit()
            app_approved.action_approve()

        self._ensure(
            'school_management_accounting.demo_bus_app_rejected',
            'school.bus.application',
            {
                'student_id': student_02.id,
                'route_id': route.id,
                'stop_id': stop.id,
                'application_date': fields.Date.context_today(self),
                'state': 'rejected',
            },
        )
        return True
