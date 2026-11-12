# -*- coding: utf-8 -*-

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import new_test_user, tagged

from .common import SchoolManagementCase


@tagged('post_install', '-at_install')
class TestCoreEnhancements(SchoolManagementCase):

    def _new_student(self, name, **vals):
        values = {
            'name': name,
            'school_id': self.school.id,
            'grade_level_id': self.grade.id,
            'class_id': self.school_class.id,
        }
        values.update(vals)
        return self.Student.create(values)

    def test_student_code_from_sequence(self):
        student = self._new_student('Sequenced Student')
        self.assertTrue(student.student_code)
        self.assertNotEqual(student.student_code, 'New')
        other = self._new_student('Sequenced Student 2')
        self.assertNotEqual(student.student_code, other.student_code)

    def test_siblings_share_a_responsible(self):
        sibling = self._new_student('Sibling Dan')
        self.ParentRelation.create({
            'student_id': sibling.id,
            'parent_id': self.parent_partner.id,
            'relation_type': 'mother',
        })
        self.assertEqual(self.student.sibling_ids, sibling)
        self.assertEqual(sibling.sibling_ids, self.student)
        self.assertEqual(self.student.sibling_count, 1)

    def test_fee_payer_flag(self):
        father = self.Partner.create({'name': 'Father Ed'})
        self.ParentRelation.create({
            'student_id': self.student.id,
            'parent_id': father.id,
            'relation_type': 'father',
            'is_fee_payer': True,
        })
        self.assertEqual(self.student.get_fee_payer(), father)
        with self.assertRaises(ValidationError):
            self.parent_relation.is_fee_payer = True

    def test_responsible_search(self):
        Relation = self.ParentRelation
        name = self.parent_partner.name
        self.assertIn(self.parent_relation, Relation.search([('display_name', 'ilike', name)]))
        found = Relation.name_search(self.student.name)
        self.assertIn(self.parent_relation.id, [rid for rid, _label in found])
        self.assertIn(name, self.parent_relation.display_name)
        view = self.env.ref('school_management.view_school_parent_relation_search')
        self.assertEqual(
            self.env.ref('school_management.action_school_parent_relation').search_view_id, view
        )

    def test_pickup_authorization(self):
        self.assertIn(self.parent_partner, self.student.get_authorized_pickup_partners())
        self.parent_relation.is_pickup_authorized = False
        self.assertFalse(self.student.get_authorized_pickup_partners())

    def _timetable_line(self, timetable, teacher, hour_from, hour_to, room=False):
        return self.env['school.timetable.line'].create({
            'timetable_id': timetable.id,
            'day_of_week': '0',
            'hour_from': hour_from,
            'hour_to': hour_to,
            'subject_id': self.subject_math.id,
            'teacher_id': teacher.id,
            'room': room,
        })

    def test_timetable_conflicts(self):
        timetable = self.env['school.timetable'].create({
            'name': 'TT A',
            'school_id': self.school.id,
            'class_id': self.school_class.id,
        })
        self._timetable_line(timetable, self.teacher, 8.0, 9.0, room='R1')
        other_class = self.Class.create({
            'name': 'Grade 1 - B',
            'code': 'G1B',
            'school_id': self.school.id,
            'academic_year_id': self.year.id,
            'grade_level_id': self.grade.id,
        })
        other_tt = self.env['school.timetable'].create({
            'name': 'TT B',
            'school_id': self.school.id,
            'class_id': other_class.id,
        })
        with self.assertRaises(ValidationError):
            self._timetable_line(other_tt, self.teacher, 8.5, 9.5)
        teacher_b = self.Teacher.create({'name': 'Teacher Bea', 'school_id': self.school.id})
        with self.assertRaises(ValidationError):
            self._timetable_line(other_tt, teacher_b, 8.5, 9.5, room='r1')
        with self.assertRaises(ValidationError):
            self._timetable_line(timetable, teacher_b, 8.5, 9.5)
        # Adjacent slots are fine.
        self._timetable_line(other_tt, self.teacher, 9.0, 10.0, room='R1')

    def test_school_restriction_rule(self):
        other_school = self.School.create({'name': 'Other School', 'code': 'OS1'})
        user = new_test_user(
            self.env, login='school_restricted_user',
            groups='base.group_user,school_management.group_school_user',
        )
        Student = self.Student.with_user(user)
        self.assertIn(self.student, Student.search([]))
        user.school_ids = [(6, 0, [other_school.id])]
        self.assertNotIn(self.student, Student.search([]))
        with self.assertRaises(AccessError):
            self.student.with_user(user).read(['name'])

    def test_teacher_can_only_edit_own_class_exams(self):
        teacher_user = new_test_user(
            self.env, login='school_teacher_rule_user',
            groups='base.group_user,school_management.group_school_teacher',
        )
        exam = self.Exam.create({
            'name': 'Quiz 1',
            'school_id': self.school.id,
            'class_id': self.school_class.id,
            'subject_id': self.subject_math.id,
            'teacher_id': self.teacher.id,
            'max_score': 20,
        })
        with self.assertRaises(AccessError):
            exam.with_user(teacher_user).write({'name': 'Hacked'})
        self.teacher.employee_id.user_id = teacher_user
        exam.with_user(teacher_user).write({'name': 'Quiz 1 (edited)'})
        self.assertEqual(exam.name, 'Quiz 1 (edited)')

    def test_reports_render(self):
        for xmlid in (
            'school_management.action_report_student_id_card',
            'school_management.action_report_student_enrollment_certificate',
        ):
            html, _fmt = self.env['ir.actions.report']._render_qweb_html(xmlid, self.student.ids)
            self.assertIn(self.student.name, html.decode())
