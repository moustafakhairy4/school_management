# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.school_management.tests.common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestSchoolAcademics(SchoolManagementCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Term = cls.env['school.academic.term']
        cls.year.action_generate_terms(count=2)
        cls.term = cls.year.term_ids.sorted('date_start')[0]
        cls.quiz = cls.env.ref('school_management_academics.assessment_type_quiz')
        cls.final = cls.env.ref('school_management_academics.assessment_type_final')
        cls.env['school.teaching.assignment'].create({
            'school_id': cls.school.id,
            'class_id': cls.school_class.id,
            'subject_id': cls.subject_math.id,
            'teacher_id': cls.teacher.id,
        })

    def _exam(self, assessment_type, score, subject=None, max_score=100):
        subject = subject or self.subject_math
        exam = self.Exam.create({
            'name': '%s %s' % (assessment_type.name, subject.name),
            'school_id': self.school.id,
            'class_id': self.school_class.id,
            'subject_id': subject.id,
            'teacher_id': self.teacher.id,
            'exam_date': self.term.date_start,
            'max_score': max_score,
            'assessment_type_id': assessment_type.id,
        })
        exam.action_generate_results()
        exam.result_ids.filtered(lambda r: r.student_id == self.student).score = score
        exam.action_mark_done()
        return exam

    def test_generate_terms_cover_year(self):
        terms = self.year.term_ids.sorted('date_start')
        self.assertEqual(len(terms), 2)
        self.assertEqual(terms[0].date_start, self.year.date_start)
        self.assertEqual(terms[-1].date_end, self.year.date_end)
        self.assertEqual(terms[1].date_start, terms[0].date_end + timedelta(days=1))
        with self.assertRaises(ValidationError):
            self.Term.create({
                'name': 'Overlap',
                'academic_year_id': self.year.id,
                'date_start': terms[0].date_start,
                'date_end': terms[0].date_start + timedelta(days=5),
            })

    def test_resplit_terms_in_one_save_is_not_a_false_overlap(self):
        terms = self.year.term_ids.sorted('date_start')
        self.year.write({
            'term_ids': [
                (1, terms[0].id, {
                    'date_end': self.year.date_start + timedelta(days=200),
                }),
                (1, terms[1].id, {
                    'date_start': self.year.date_start + timedelta(days=201),
                }),
            ],
        })
        terms = self.year.term_ids.sorted('date_start')
        self.assertEqual(terms[1].date_start, terms[0].date_end + timedelta(days=1))

    def test_exam_gets_term_and_weight(self):
        exam = self._exam(self.quiz, 80)
        self.assertEqual(exam.term_id, self.term)
        self.assertEqual(exam.weight, self.quiz.weight)

    def test_weighted_report_card(self):
        self._exam(self.quiz, 50)    # weight 10
        self._exam(self.final, 90)   # weight 35
        wizard = self.env['school.report.card.generate'].create({
            'term_id': self.term.id,
            'class_ids': [(6, 0, self.school_class.ids)],
        })
        wizard.action_generate()
        card = self.env['school.report.card'].search([
            ('student_id', '=', self.student.id),
            ('term_id', '=', self.term.id),
        ])
        self.assertEqual(len(card), 1)
        math_line = card.line_ids.filtered(lambda l: l.subject_id == self.subject_math)
        expected = (50 * 10 + 90 * 35) / 45
        self.assertAlmostEqual(math_line.percentage, expected, places=2)
        self.assertEqual(math_line.grade, 'B')
        self.assertEqual(math_line.teacher_id, self.teacher)
        # English has no exams: it is listed but ignored in the average.
        eng_line = card.line_ids.filtered(lambda l: l.subject_id == self.subject_eng)
        self.assertFalse(eng_line.has_results)
        self.assertAlmostEqual(card.average_percentage, expected, places=2)
        self.assertTrue(card.is_passed)
        self.assertEqual(card.rank, 1)

    def test_report_card_publish_flow(self):
        self._exam(self.final, 40)
        card = self.env['school.report.card'].create({
            'student_id': self.student.id,
            'term_id': self.term.id,
            'class_id': self.school_class.id,
        })
        with self.assertRaises(UserError):
            card.action_validate()
        card.action_compute()
        self.assertFalse(card.is_passed)
        self.assertEqual(card.overall_grade, 'F')
        with self.assertRaises(UserError):
            card.action_publish()
        card.action_validate()
        card.action_publish()
        self.assertEqual(card.state, 'published')
        self.assertTrue(card.published_on)
        html, _fmt = self.env['ir.actions.report']._render_qweb_html(
            'school_management_academics.action_report_report_card', card.ids
        )
        self.assertIn(self.student.name, html.decode())

    def test_enrollment_history_tracks_class_changes(self):
        self.assertEqual(len(self.student.enrollment_ids), 1)
        current = self.student.enrollment_ids
        self.assertEqual(current.result, 'in_progress')
        class_b = self.Class.create({
            'name': 'Grade 1 - B',
            'code': 'G1B',
            'school_id': self.school.id,
            'academic_year_id': self.year.id,
            'grade_level_id': self.grade.id,
        })
        self.student.class_id = class_b
        self.assertEqual(current.result, 'transferred')
        self.assertEqual(len(self.student.enrollment_ids), 2)
        self.student.action_withdraw()
        self.assertFalse(self.student.enrollment_ids.filtered(lambda e: e.result == 'in_progress'))

    def test_promotion_wizard(self):
        grade2 = self.GradeLevel.create({
            'name': 'Grade 2', 'code': 'G2', 'school_id': self.school.id, 'sequence': 999,
        })
        self.grade.sequence = 998
        next_year = self.Year.create({
            'name': '2027/2028',
            'school_id': self.school.id,
            'date_start': self.year.date_end + timedelta(days=1),
            'date_end': self.year.date_end + timedelta(days=366),
        })
        class_g2 = self.Class.create({
            'name': 'Grade 2 - A', 'code': 'G2A', 'school_id': self.school.id,
            'academic_year_id': next_year.id, 'grade_level_id': grade2.id,
        })
        next_year._sync_grade_fee_plans()
        product = self.env['product.product'].create({
            'name': 'Next Year Tuition',
            'type': 'service',
            'list_price': 1200,
            'sale_ok': True,
        })
        product.product_tmpl_id.write({
            'is_school_admission_fee': True,
            'invoice_policy': 'order',
        })
        grade2_plan = next_year.grade_fee_ids.filtered(lambda g: g.grade_level_id == grade2)
        self.env['school.academic.year.fee.line'].create({
            'grade_fee_id': grade2_plan.id,
            'name': 'Tuition',
            'product_id': product.id,
            'amount': 1200.0,
        })
        senior = self.Student.create({
            'name': 'Senior Sam', 'school_id': self.school.id,
            'grade_level_id': grade2.id,
            'class_id': self.Class.create({
                'name': 'Grade 2 - Old', 'code': 'G2O', 'school_id': self.school.id,
                'academic_year_id': self.year.id, 'grade_level_id': grade2.id,
            }).id,
        })
        wizard = self.env['school.promotion.wizard'].create({
            'school_id': self.school.id,
            'source_year_id': self.year.id,
            'target_year_id': next_year.id,
        })
        wizard.action_load_students()
        line_bob = wizard.line_ids.filtered(lambda l: l.student_id == self.student)
        line_sam = wizard.line_ids.filtered(lambda l: l.student_id == senior)
        self.assertEqual(line_bob.decision, 'promote')
        self.assertEqual(line_bob.target_class_id, class_g2)
        self.assertEqual(line_sam.decision, 'graduate')
        wizard.action_apply()
        self.assertEqual(self.student.class_id, class_g2)
        self.assertEqual(self.student.academic_year_id, next_year)
        self.assertIn('promoted', self.student.enrollment_ids.mapped('result'))
        fee_order = self.env['sale.order'].search([
            ('school_student_id', '=', self.student.id),
            ('school_academic_year_id', '=', next_year.id),
            ('state', '=', 'sale'),
        ])
        self.assertEqual(len(fee_order), 1)
        self.assertEqual(fee_order.partner_id, self.parent_partner)
        self.assertEqual(fee_order.order_line[:1].price_unit, 1200.0)
        self.assertFalse(self.env['sale.order'].search([
            ('school_student_id', '=', senior.id),
        ]))
        self.assertEqual(senior.state, 'alumni')
        self.assertFalse(senior.class_id)
        self.assertIn('graduated', senior.enrollment_ids.mapped('result'))

    def test_homework_flow(self):
        homework = self.env['school.homework'].create({
            'name': 'Worksheet',
            'class_id': self.school_class.id,
            'subject_id': self.subject_math.id,
            'date_due': fields.Date.today(),
        })
        homework.action_publish()
        submission = homework.submission_ids
        self.assertEqual(submission.student_id, self.student)
        self.assertEqual(self.student.homework_pending_count, 1)
        submission.action_submit()
        submission.score = 8
        submission.action_grade()
        self.assertEqual(submission.state, 'graded')
        self.assertEqual(homework.submitted_count, 1)
        submission.score = 50
        with self.assertRaises(ValidationError):
            submission.action_grade()

    def test_behavior_points_and_parent_notification(self):
        positive = self.env.ref('school_management_academics.behavior_category_participation')
        negative = self.env.ref('school_management_academics.behavior_category_disruption')
        note = self.env['school.behavior.note'].create({
            'student_id': self.student.id,
            'category_id': positive.id,
        })
        self.env['school.behavior.note'].create({
            'student_id': self.student.id,
            'category_id': negative.id,
        })
        self.assertEqual(self.student.behavior_points, 0)
        self.assertTrue(note.parents_notified)

    def test_attendance_excuses_and_alerts(self):
        self.env['school.parent.request'].create({
            'parent_id': self.parent_partner.id,
            'student_id': self.student.id,
            'request_type': 'sick_leave',
            'subject': 'Flu',
            'description': 'Fever',
            'date_from': fields.Date.today(),
            'date_to': fields.Date.today(),
        }).write({'state': 'approved'})
        sheet = self.env['school.attendance.sheet'].create({
            'school_id': self.school.id,
            'class_id': self.school_class.id,
        })
        sheet.action_generate_lines()
        self.assertEqual(sheet.line_ids.status, 'excused')
        sheet.line_ids.status = 'absent'
        sheet.action_confirm()
        self.assertTrue(sheet.line_ids.parents_notified)
