# -*- coding: utf-8 -*-
"""Idempotent workflow demo data for school_management (install + demo flag)."""

from datetime import date, timedelta

from odoo import api, fields, models


class SchoolDemoLoader(models.AbstractModel):
    _name = 'school.demo.loader'
    _description = 'School Demo Data Loader'

    @api.model
    def _ensure(self, xmlid, model, values):
        existing = self.env.ref(xmlid, raise_if_not_found=False)
        if existing:
            return existing
        module, name = xmlid.split('.', 1)
        record = self.env[model].sudo().with_context(install_mode=True).create(values)
        self.env['ir.model.data'].sudo().create({
            'name': name,
            'module': module,
            'model': model,
            'res_id': record.id,
            'noupdate': True,
        })
        return record

    @api.model
    def _set_invoice_on_order(self, product):
        # invoice_policy only exists once `sale` is installed.
        if 'invoice_policy' in product.product_tmpl_id._fields:
            product.product_tmpl_id.invoice_policy = 'order'

    @api.model
    def _ref(self, xmlid):
        return self.env.ref(xmlid, raise_if_not_found=False)

    @api.model
    def _fill_grade_fees(self, year, amounts_by_code, products, payment_term):
        """Add tuition, registration, books and optionals when a grade plan is empty."""
        product_tuition, product_registration, product_books, product_bus, product_sport = products
        year._sync_grade_fee_plans()
        for grade_fee in year.grade_fee_ids:
            code = grade_fee.grade_level_id.code
            if code not in amounts_by_code or grade_fee.fee_line_ids:
                continue
            tuition_amt, reg_amt, books_amt = amounts_by_code[code]
            grade_fee.write({
                'payment_term_id': payment_term.id if payment_term else False,
                'max_applicants': 40 if code.startswith('P') else 25,
                'fee_line_ids': [
                    (0, 0, {
                        'name': 'Tuition',
                        'product_id': product_tuition.id,
                        'amount': tuition_amt,
                        'sequence': 10,
                    }),
                    (0, 0, {
                        'name': 'Registration',
                        'product_id': product_registration.id,
                        'amount': reg_amt,
                        'sequence': 20,
                    }),
                    (0, 0, {
                        'name': 'Books',
                        'product_id': product_books.id,
                        'amount': books_amt,
                        'sequence': 30,
                    }),
                ],
                'optional_service_ids': [
                    (0, 0, {
                        'name': 'Bus subscription',
                        'product_id': product_bus.id,
                        'billing_period': 'monthly',
                        'amount': 90,
                    }),
                    (0, 0, {
                        'name': 'Sport activity',
                        'product_id': product_sport.id,
                        'billing_period': 'term',
                        'amount': 45,
                    }),
                ],
                'notes': 'Demo fee plan for %s' % grade_fee.grade_level_id.name,
            })

    @api.model
    def _fill_next_year_demo_fees(self):
        """Backfill 2027/2028 fees when core demo was loaded before that year was billed."""
        year = self._ref('school_management.demo_year_draft')
        products = (
            self._ref('school_management.demo_product_tuition'),
            self._ref('school_management.demo_product_registration'),
            self._ref('school_management.demo_product_books'),
            self._ref('school_management.demo_product_bus_opt'),
            self._ref('school_management.demo_product_sport'),
        )
        if not year or not all(products):
            return False
        fee_map = {
            'KG1': (1800, 200, 80),
            'KG2': (1900, 200, 90),
            'P1': (2200, 300, 120),
            'P2': (2300, 300, 130),
            'P3': (2400, 320, 140),
            'P4': (2500, 320, 150),
            'P5': (2600, 350, 160),
            'P6': (2700, 350, 170),
            'S1': (3000, 400, 200),
            'S2': (3100, 400, 210),
            'S3': (3200, 420, 220),
        }
        self._fill_grade_fees(
            year,
            {k: (a * 1.05, b, c) for k, (a, b, c) in fee_map.items()},
            products,
            self._ref('school_management.demo_payment_term_3'),
        )
        return True

    @api.model
    def _ensure_kindergarten_classes(self):
        """KG1-A and KG2-A in the current demo year (safe to re-run)."""
        school = self._ref('school_management.school_demo')
        year = self._ref('school_management.demo_year_current')
        if not school or not year:
            return False
        company = school.company_id or self.env.company
        specs = [
            ('demo_class_kg1a', 'Kindergarten 1 - A', 'KG1A',
             'school_management.grade_level_kg1', 'school_management.demo_teacher_brian'),
            ('demo_class_kg2a', 'Kindergarten 2 - A', 'KG2A',
             'school_management.grade_level_kg2', 'school_management.demo_teacher_alice'),
        ]
        for xml_name, name, code, grade_xmlid, teacher_xmlid in specs:
            grade = self._ref(grade_xmlid)
            if not grade:
                continue
            teacher = self._ref(teacher_xmlid)
            self._ensure(
                'school_management.%s' % xml_name,
                'school.class',
                {
                    'name': name,
                    'code': code,
                    'school_id': school.id,
                    'company_id': company.id,
                    'academic_year_id': year.id,
                    'grade_level_id': grade.id,
                    'homeroom_teacher_id': teacher.id if teacher else False,
                    'max_students': 20,
                },
            )
        return True

    @api.model
    def load_core_demo(self):
        """Academic years, teachers, classes, 10 students, all relation types, ops."""
        if self._ref('school_management.demo_student_01'):
            self._fill_next_year_demo_fees()
            self._ensure_kindergarten_classes()
            return True

        school = self._ref('school_management.school_demo')
        if not school:
            return False

        company = school.company_id or self.env.company

        product_tuition = self._ensure(
            'school_management.demo_product_tuition',
            'product.product',
            {
                'name': 'Demo Tuition Fee',
                'type': 'service',
                'list_price': 2500,
                'sale_ok': True,
                'is_school_admission_fee': True,
            },
        )
        self._set_invoice_on_order(product_tuition)
        product_registration = self._ensure(
            'school_management.demo_product_registration',
            'product.product',
            {
                'name': 'Demo Registration Fee',
                'type': 'service',
                'list_price': 350,
                'sale_ok': True,
                'is_school_admission_fee': True,
            },
        )
        self._set_invoice_on_order(product_registration)
        product_books = self._ensure(
            'school_management.demo_product_books',
            'product.product',
            {
                'name': 'Demo Books Fee',
                'type': 'service',
                'list_price': 180,
                'sale_ok': True,
                'is_school_admission_fee': True,
            },
        )
        self._set_invoice_on_order(product_books)
        product_bus = self._ensure(
            'school_management.demo_product_bus_opt',
            'product.product',
            {
                'name': 'Demo Bus Optional',
                'type': 'service',
                'list_price': 90,
                'sale_ok': True,
                'is_school_admission_fee': True,
            },
        )
        self._set_invoice_on_order(product_bus)
        product_sport = self._ensure(
            'school_management.demo_product_sport',
            'product.product',
            {
                'name': 'Demo Sport Activity',
                'type': 'service',
                'list_price': 45,
                'sale_ok': True,
                'is_school_admission_fee': True,
            },
        )
        self._set_invoice_on_order(product_sport)

        payment_term = self._ensure(
            'school_management.demo_payment_term_3',
            'account.payment.term',
            {
                'name': 'School Demo 3 Installments',
                'line_ids': [
                    (0, 0, {'value': 'percent', 'value_amount': 40, 'nb_days': 0}),
                    (0, 0, {'value': 'percent', 'value_amount': 30, 'nb_days': 90}),
                    (0, 0, {'value': 'percent', 'value_amount': 30, 'nb_days': 180}),
                ],
            },
        )

        # Academic years: current, 1 year before, 2 years before + draft next year
        year_current = self._ensure(
            'school_management.demo_year_current',
            'school.academic.year',
            {
                'name': '2026/2027',
                'school_id': school.id,
                'company_id': company.id,
                'date_start': date(2026, 8, 1),
                'date_end': date(2027, 7, 31),
                'state': 'running',
                'current': True,
            },
        )
        year_prev = self._ensure(
            'school_management.demo_year_prev',
            'school.academic.year',
            {
                'name': '2025/2026',
                'school_id': school.id,
                'company_id': company.id,
                'date_start': date(2025, 8, 1),
                'date_end': date(2026, 7, 31),
                'state': 'expired',
                'current': False,
            },
        )
        year_prev2 = self._ensure(
            'school_management.demo_year_prev2',
            'school.academic.year',
            {
                'name': '2024/2025',
                'school_id': school.id,
                'company_id': company.id,
                'date_start': date(2024, 8, 1),
                'date_end': date(2025, 7, 31),
                'state': 'expired',
                'current': False,
            },
        )
        year_next = self._ensure(
            'school_management.demo_year_draft',
            'school.academic.year',
            {
                'name': '2027/2028',
                'school_id': school.id,
                'company_id': company.id,
                'date_start': date(2027, 8, 1),
                'date_end': date(2028, 7, 31),
                'state': 'draft',
                'current': False,
            },
        )
        self._ensure(
            'school_management.demo_year_cancelled',
            'school.academic.year',
            {
                'name': '2023/2024 (Cancelled Plan)',
                'school_id': school.id,
                'company_id': company.id,
                'date_start': date(2023, 8, 1),
                'date_end': date(2024, 7, 31),
                'state': 'cancel',
                'current': False,
            },
        )

        products = (
            product_tuition,
            product_registration,
            product_books,
            product_bus,
            product_sport,
        )

        fee_map = {
            'KG1': (1800, 200, 80),
            'KG2': (1900, 200, 90),
            'P1': (2200, 300, 120),
            'P2': (2300, 300, 130),
            'P3': (2400, 320, 140),
            'P4': (2500, 320, 150),
            'P5': (2600, 350, 160),
            'P6': (2700, 350, 170),
            'S1': (3000, 400, 200),
            'S2': (3100, 400, 210),
            'S3': (3200, 420, 220),
        }
        self._fill_grade_fees(year_current, fee_map, products, payment_term)
        self._fill_grade_fees(year_prev, fee_map, products, payment_term)
        self._fill_grade_fees(
            year_prev2,
            {k: (a * 0.9, b, c) for k, (a, b, c) in fee_map.items()},
            products,
            payment_term,
        )
        self._fill_grade_fees(
            year_next,
            {k: (a * 1.05, b, c) for k, (a, b, c) in fee_map.items()},
            products,
            payment_term,
        )

        # Subjects
        subject_math = self._ensure(
            'school_management.demo_subject_math',
            'school.subject',
            {
                'name': 'Mathematics',
                'code': 'MATH',
                'school_id': school.id,
                'company_id': company.id,
            },
        )
        subject_eng = self._ensure(
            'school_management.demo_subject_eng',
            'school.subject',
            {
                'name': 'English',
                'code': 'ENG',
                'school_id': school.id,
                'company_id': company.id,
            },
        )
        subject_sci = self._ensure(
            'school_management.demo_subject_sci',
            'school.subject',
            {
                'name': 'Science',
                'code': 'SCI',
                'school_id': school.id,
                'company_id': company.id,
            },
        )

        grades = {
            'P1': self._ref('school_management.grade_level_p1'),
            'P2': self._ref('school_management.grade_level_p2'),
            'P3': self._ref('school_management.grade_level_p3'),
            'P4': self._ref('school_management.grade_level_p4'),
        }
        for grade in grades.values():
            if not grade:
                continue
            for subject in (subject_math, subject_eng, subject_sci):
                exists = self.env['school.grade.subject'].sudo().search([
                    ('grade_level_id', '=', grade.id),
                    ('subject_id', '=', subject.id),
                ], limit=1)
                if not exists:
                    self.env['school.grade.subject'].sudo().create({
                        'grade_level_id': grade.id,
                        'subject_id': subject.id,
                    })

        teacher_alice = self._ensure(
            'school_management.demo_teacher_alice',
            'school.teacher',
            {
                'name': 'Alice Thompson',
                'work_email': 'alice.thompson@demo-school.example',
                'school_id': school.id,
                'company_id': company.id,
                'subject_ids': [(6, 0, [subject_math.id, subject_sci.id])],
            },
        )
        teacher_brian = self._ensure(
            'school_management.demo_teacher_brian',
            'school.teacher',
            {
                'name': 'Brian Keller',
                'work_email': 'brian.keller@demo-school.example',
                'school_id': school.id,
                'company_id': company.id,
                'subject_ids': [(6, 0, [subject_eng.id])],
            },
        )

        class_p1a = self._ensure(
            'school_management.demo_class_p1a',
            'school.class',
            {
                'name': 'Primary 1 - A',
                'code': 'P1A',
                'school_id': school.id,
                'company_id': company.id,
                'academic_year_id': year_current.id,
                'grade_level_id': grades['P1'].id,
                'homeroom_teacher_id': teacher_alice.id,
                'max_students': 30,
            },
        )
        class_p2a = self._ensure(
            'school_management.demo_class_p2a',
            'school.class',
            {
                'name': 'Primary 2 - A',
                'code': 'P2A',
                'school_id': school.id,
                'company_id': company.id,
                'academic_year_id': year_current.id,
                'grade_level_id': grades['P2'].id,
                'homeroom_teacher_id': teacher_brian.id,
                'max_students': 30,
            },
        )
        class_p3a = self._ensure(
            'school_management.demo_class_p3a',
            'school.class',
            {
                'name': 'Primary 3 - A',
                'code': 'P3A',
                'school_id': school.id,
                'company_id': company.id,
                'academic_year_id': year_current.id,
                'grade_level_id': grades['P3'].id,
                'homeroom_teacher_id': teacher_alice.id,
                'max_students': 28,
            },
        )
        self._ensure_kindergarten_classes()

        for class_rec, subject, teacher in (
            (class_p1a, subject_math, teacher_alice),
            (class_p1a, subject_eng, teacher_brian),
            (class_p2a, subject_math, teacher_alice),
            (class_p2a, subject_eng, teacher_brian),
            (class_p3a, subject_sci, teacher_alice),
        ):
            self.env['school.teaching.assignment'].sudo().search([
                ('class_id', '=', class_rec.id),
                ('subject_id', '=', subject.id),
            ], limit=1) or self.env['school.teaching.assignment'].sudo().create({
                'school_id': school.id,
                'company_id': company.id,
                'class_id': class_rec.id,
                'subject_id': subject.id,
                'teacher_id': teacher.id,
            })

        # Parents covering every relation_type
        parents = {
            'father_james': ('James Wilson', 'james.wilson@example.com', '+1 555 0101'),
            'mother_sarah': ('Sarah Wilson', 'sarah.wilson@example.com', '+1 555 0102'),
            'mother_helen': ('Helen Carter', 'helen.carter@example.com', '+1 555 0103'),
            'father_mark': ('Mark Nguyen', 'mark.nguyen@example.com', '+1 555 0104'),
            'guardian_rita': ('Rita Gomez', 'rita.gomez@example.com', '+1 555 0105'),
            'grandmother_anna': ('Anna Petrova', 'anna.petrova@example.com', '+1 555 0106'),
            'uncle_david': ('David Petrova', 'david.petrova@example.com', '+1 555 0107'),
            'grandfather_omar': ('Omar Hassan', 'omar.hassan@example.com', '+1 555 0108'),
            'aunt_layla': ('Layla Hassan', 'layla.hassan@example.com', '+1 555 0109'),
            'brother_tom': ('Tom Brooks', 'tom.brooks@example.com', '+1 555 0110'),
            'sister_nina': ('Nina Brooks', 'nina.brooks@example.com', '+1 555 0111'),
            'guardian_paul': ('Paul Okonkwo', 'paul.okonkwo@example.com', '+1 555 0112'),
            'other_chris': ('Chris Delgado', 'chris.delgado@example.com', '+1 555 0113'),
            'mother_elena': ('Elena Rossi', 'elena.rossi@example.com', '+1 555 0114'),
            'father_hiro': ('Hiro Tanaka', 'hiro.tanaka@example.com', '+1 555 0115'),
        }
        parent_recs = {}
        for key, (pname, email, phone) in parents.items():
            parent_recs[key] = self._ensure(
                'school_management.demo_parent_%s' % key,
                'res.partner',
                {
                    'name': pname,
                    'email': email,
                    'phone': phone,
                    'company_id': company.id,
                },
            )

        # 10 students: mixed states, grades, unexpected cases
        students_spec = [
            # code, name, state, grade, class, birth, parents[(key, relation)]
            (
                '01', 'Emma Wilson', 'enrolled', grades['P1'], class_p1a,
                date(2019, 3, 12),
                [('father_james', 'father'), ('mother_sarah', 'mother')],
            ),
            (
                '02', 'Liam Carter', 'enrolled', grades['P1'], class_p1a,
                date(2019, 7, 4),
                [('mother_helen', 'mother')],
            ),
            (
                '03', 'Olivia Nguyen', 'enrolled', grades['P1'], class_p1a,
                date(2019, 11, 21),
                [('father_mark', 'father'), ('guardian_rita', 'guardian')],
            ),
            (
                '04', 'Noah Petrova', 'enrolled', grades['P2'], class_p2a,
                date(2018, 2, 18),
                [('grandmother_anna', 'grandmother'), ('uncle_david', 'uncle')],
            ),
            (
                '05', 'Ava Hassan', 'enrolled', grades['P2'], class_p2a,
                date(2018, 5, 9),
                [('grandfather_omar', 'grandfather'), ('aunt_layla', 'aunt')],
            ),
            (
                '06', 'Sophia Brooks', 'enrolled', grades['P2'], class_p2a,
                date(2018, 9, 30),
                [('brother_tom', 'brother'), ('sister_nina', 'sister')],
            ),
            (
                '07', 'Mason Okonkwo', 'enrolled', grades['P3'], class_p3a,
                date(2017, 1, 15),
                [('guardian_paul', 'guardian')],
            ),
            (
                '08', 'Isabella Delgado', 'enrolled', grades['P3'], class_p3a,
                date(2017, 6, 27),
                [('other_chris', 'other')],
            ),
            (
                '09', 'Lucas Rossi', 'alumni', grades['P4'], False,
                date(2012, 4, 8),
                [('mother_elena', 'mother')],
            ),
            (
                '10', 'Mia Tanaka', 'withdrawn', grades['P1'], False,
                date(2019, 12, 1),
                [('father_hiro', 'father')],
            ),
        ]

        student_recs = {}
        for code, name, state, grade, class_rec, birth, rels in students_spec:
            partner = self._ensure(
                'school_management.demo_student_partner_%s' % code,
                'res.partner',
                {
                    'name': name,
                    'email': 'student%s@demo-school.example' % code,
                    'company_id': company.id,
                },
            )
            vals = {
                'partner_id': partner.id,
                'school_id': school.id,
                'company_id': company.id,
                'student_code': 'DEMO-%s' % code,
                'state': state,
                'birth_date': birth,
                'admission_date': date(2024, 9, 1) if state == 'alumni' else date(2026, 8, 15),
                'grade_level_id': grade.id if grade else False,
                'class_id': class_rec.id if class_rec else False,
            }
            student = self._ensure(
                'school_management.demo_student_%s' % code,
                'school.student',
                vals,
            )
            student_recs[code] = student
            for pkey, rel_type in rels:
                self._ensure(
                    'school_management.demo_rel_%s_%s' % (code, rel_type),
                    'school.parent.relation',
                    {
                        'student_id': student.id,
                        'parent_id': parent_recs[pkey].id,
                        'relation_type': rel_type,
                    },
                )
            # Contacts hierarchy: responsible is family root, student is child contact.
            fee_payer = student.get_fee_payer()
            if fee_payer and fee_payer != student.partner_id:
                student.partner_id.write({'parent_id': fee_payer.id})

        # Timetable
        timetable = self._ensure(
            'school_management.demo_timetable_p1a',
            'school.timetable',
            {
                'name': 'P1-A Weekly Timetable',
                'school_id': school.id,
                'company_id': company.id,
                'class_id': class_p1a.id,
                'line_ids': [
                    (0, 0, {
                        'day_of_week': '0',
                        'hour_from': 8.0,
                        'hour_to': 9.0,
                        'subject_id': subject_math.id,
                        'teacher_id': teacher_alice.id,
                        'room': '101',
                    }),
                    (0, 0, {
                        'day_of_week': '0',
                        'hour_from': 9.0,
                        'hour_to': 10.0,
                        'subject_id': subject_eng.id,
                        'teacher_id': teacher_brian.id,
                        'room': '101',
                    }),
                    (0, 0, {
                        'day_of_week': '2',
                        'hour_from': 8.0,
                        'hour_to': 9.0,
                        'subject_id': subject_sci.id,
                        'teacher_id': teacher_alice.id,
                        'room': 'Lab-1',
                    }),
                ],
            },
        )
        _ = timetable

        # Exams + results
        exam_done = self._ensure(
            'school_management.demo_exam_math_mid',
            'school.exam',
            {
                'name': 'P1 Math Midterm',
                'school_id': school.id,
                'company_id': company.id,
                'class_id': class_p1a.id,
                'subject_id': subject_math.id,
                'teacher_id': teacher_alice.id,
                'exam_date': date(2026, 10, 15),
                'max_score': 100,
                'state': 'done',
            },
        )
        scores = {'01': 92, '02': 78, '03': 85}
        for code, score in scores.items():
            self._ensure(
                'school_management.demo_exam_result_%s' % code,
                'school.exam.result',
                {
                    'exam_id': exam_done.id,
                    'student_id': student_recs[code].id,
                    'score': score,
                },
            )
        self._ensure(
            'school_management.demo_exam_draft',
            'school.exam',
            {
                'name': 'P2 English Quiz (Draft)',
                'school_id': school.id,
                'company_id': company.id,
                'class_id': class_p2a.id,
                'subject_id': subject_eng.id,
                'teacher_id': teacher_brian.id,
                'exam_date': date(2026, 11, 20),
                'max_score': 50,
                'state': 'draft',
            },
        )

        # Attendance sheet with mixed statuses
        sheet = self._ensure(
            'school_management.demo_attendance_p1a',
            'school.attendance.sheet',
            {
                'school_id': school.id,
                'company_id': company.id,
                'class_id': class_p1a.id,
                'date': date(2026, 11, 10),
                'state': 'done',
                'line_ids': [
                    (0, 0, {'student_id': student_recs['01'].id, 'status': 'present'}),
                    (0, 0, {'student_id': student_recs['02'].id, 'status': 'late'}),
                    (0, 0, {'student_id': student_recs['03'].id, 'status': 'absent'}),
                ],
            },
        )
        # Add excused line on another sheet
        self._ensure(
            'school_management.demo_attendance_p1a_excused',
            'school.attendance.sheet',
            {
                'school_id': school.id,
                'company_id': company.id,
                'class_id': class_p1a.id,
                'date': date(2026, 11, 9),
                'state': 'draft',
                'line_ids': [
                    (0, 0, {'student_id': student_recs['01'].id, 'status': 'excused'}),
                    (0, 0, {'student_id': student_recs['02'].id, 'status': 'present'}),
                    (0, 0, {'student_id': student_recs['03'].id, 'status': 'present'}),
                ],
            },
        )
        _ = sheet

        # Parent requests — expected + unexpected states/types
        today = fields.Date.context_today(self)
        requests = [
            (
                'demo_request_sick',
                parent_recs['mother_sarah'], student_recs['01'],
                'sick_leave', 'Flu leave', 'Emma has fever.', 'approved',
                today - timedelta(days=3), today - timedelta(days=1),
            ),
            (
                'demo_request_absence',
                parent_recs['mother_helen'], student_recs['02'],
                'absence', 'Family travel', 'Leaving early Friday.', 'submitted',
                today + timedelta(days=2), today + timedelta(days=2),
            ),
            (
                'demo_request_question',
                parent_recs['father_mark'], student_recs['03'],
                'question', 'Homework clarification', 'Math worksheet page 4?', 'in_progress',
                False, False,
            ),
            (
                'demo_request_document',
                parent_recs['grandmother_anna'], student_recs['04'],
                'document', 'Attendance certificate', 'Need certificate for embassy.', 'answered',
                False, False,
            ),
            (
                'demo_request_meeting',
                parent_recs['guardian_paul'], student_recs['07'],
                'meeting', 'Progress meeting', 'Please schedule a call.', 'draft',
                False, False,
            ),
            (
                'demo_request_rejected',
                parent_recs['other_chris'], student_recs['08'],
                'other', 'Early dismissal every Friday', 'Standing request.', 'rejected',
                False, False,
            ),
            (
                'demo_request_cancelled',
                parent_recs['father_hiro'], student_recs['10'],
                'absence', 'Withdrawn leave (cancelled)', 'No longer needed.', 'cancelled',
                today, today,
            ),
        ]
        for xml_key, parent, student, rtype, subject, desc, state, dfrom, dto in requests:
            vals = {
                'parent_id': parent.id,
                'student_id': student.id,
                'request_type': rtype,
                'subject': subject,
                'description': desc,
                'state': state,
            }
            if dfrom:
                vals['date_from'] = dfrom
            if dto:
                vals['date_to'] = dto
            if state == 'answered':
                vals['response'] = 'Certificate prepared and emailed.'
                vals['response_date'] = fields.Datetime.now()
            self._ensure(
                'school_management.%s' % xml_key,
                'school.parent.request',
                vals,
            )

        return True
