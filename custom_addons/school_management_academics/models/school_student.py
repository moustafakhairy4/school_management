# -*- coding: utf-8 -*-

from odoo import _, api, fields, models


class SchoolStudent(models.Model):
    _inherit = 'school.student'

    enrollment_ids = fields.One2many('school.enrollment', 'student_id', string='Enrollment History')
    report_card_ids = fields.One2many('school.report.card', 'student_id', string='Report Cards')
    report_card_count = fields.Integer(compute='_compute_academic_counts')
    behavior_note_ids = fields.One2many('school.behavior.note', 'student_id', string='Behavior Notes')
    behavior_points = fields.Integer(
        compute='_compute_academic_counts',
        help='Sum of positive and negative behavior points of the current academic year.',
    )
    homework_submission_ids = fields.One2many(
        'school.homework.submission', 'student_id', string='Homework',
    )
    homework_count = fields.Integer(compute='_compute_academic_counts')
    homework_pending_count = fields.Integer(compute='_compute_academic_counts')

    @api.depends(
        'class_id',
        'class_id.grade_level_id',
        'grade_level_id',
        'enrollment_ids',
        'enrollment_ids.date_start',
        'enrollment_ids.result',
        'enrollment_ids.grade_level_id',
        'enrollment_ids.class_id',
    )
    def _compute_latest_placement(self):
        """Always expose the latest enrollment grade/class (prefer in progress)."""
        for student in self:
            latest = student._get_latest_enrollment()
            if latest:
                student.grade_id = latest.grade_level_id
                student.latest_class_id = latest.class_id
            else:
                student.latest_class_id = student.class_id
                student.grade_id = (
                    student.class_id.grade_level_id
                    or student.grade_level_id
                )

    def _get_latest_enrollment(self):
        self.ensure_one()
        enrollments = self.enrollment_ids
        if not enrollments:
            return self.env['school.enrollment']
        current = enrollments.filtered(lambda e: e.result == 'in_progress')[:1]
        return current or enrollments[:1]

    @api.depends(
        'report_card_ids',
        'behavior_note_ids.points',
        'behavior_note_ids.academic_year_id',
        'homework_submission_ids',
        'homework_submission_ids.state',
        'academic_year_id',
    )
    def _compute_academic_counts(self):
        for student in self:
            student.report_card_count = len(student.report_card_ids)
            notes = student.behavior_note_ids.filtered(
                lambda n: n.academic_year_id == student.academic_year_id
            )
            student.behavior_points = sum(notes.mapped('points'))
            student.homework_count = len(student.homework_submission_ids)
            student.homework_pending_count = len(
                student.homework_submission_ids.filtered(lambda s: s.state in ('pending', 'late'))
            )

    @api.model_create_multi
    def create(self, vals_list):
        students = super().create(vals_list)
        students.filtered('class_id')._sync_current_enrollment()
        return students

    academic_year_id = fields.Many2one(
        'school.academic.year',
        compute='_compute_current_academic_year',
        store=True,
        readonly=True,
    )

    @api.depends(
        'enrollment_ids.academic_year_id',
        'enrollment_ids.result',
        'class_id.academic_year_id',
    )
    def _compute_current_academic_year(self):
        """Current year follows the open enrollment, not the class record."""
        for student in self:
            current = student.enrollment_ids.filtered(lambda e: e.result == 'in_progress')[:1]
            student.academic_year_id = (
                current.academic_year_id or student.class_id.academic_year_id
            )

    def write(self, vals):
        if 'class_id' not in vals:
            return super().write(vals)
        previous = {student.id: student.class_id for student in self}
        res = super().write(vals)
        for student in self:
            old_class = previous[student.id]
            if old_class == student.class_id:
                continue
            open_rows = student.enrollment_ids.filtered(lambda e: e.result == 'in_progress')
            if self.env.context.get('school_enrollment_result'):
                open_rows._close(self.env.context['school_enrollment_result'])
            elif not student.class_id:
                open_rows._close('withdrawn' if student.state == 'withdrawn' else 'transferred')
            elif old_class and old_class.academic_year_id == student.class_id.academic_year_id:
                open_rows._close('transferred')
            else:
                open_rows._close('promoted')
            student._sync_current_enrollment()
        return res

    def _roll_enrollment(self, year, result):
        """Close the open year and open a history row for the next year.

        The class itself stays. Only the student moves, including when they
        repeat and keep the same class.
        """
        for student in self:
            open_rows = student.enrollment_ids.filtered(
                lambda e: e.result == 'in_progress' and e.academic_year_id != year
            )
            if open_rows:
                open_rows._close(result)
            student.with_context(school_enrollment_year=year.id)._sync_current_enrollment()

    def _sync_current_enrollment(self):
        """Ensure an in-progress enrollment row exists for the current class and year."""
        Enrollment = self.env['school.enrollment'].sudo()
        year_id = self.env.context.get('school_enrollment_year')
        for student in self.filtered('class_id'):
            year = (
                self.env['school.academic.year'].browse(year_id)
                if year_id else student.class_id.academic_year_id
            )
            current = student.enrollment_ids.filtered(
                lambda e, year=year: (
                    e.result == 'in_progress'
                    and e.class_id == student.class_id
                    and e.academic_year_id == year
                )
            )
            if current:
                continue
            Enrollment.create({
                'student_id': student.id,
                'school_id': student.school_id.id,
                'academic_year_id': year.id,
                'grade_level_id': student.class_id.grade_level_id.id,
                'class_id': student.class_id.id,
            })

    def action_set_alumni(self):
        self.enrollment_ids._close('graduated')
        return super().action_set_alumni()

    def action_view_report_cards(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Report Cards'),
            'res_model': 'school.report.card',
            'view_mode': 'tree,form',
            'domain': [('student_id', '=', self.id)],
        }

    def action_view_homework(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Homework'),
            'res_model': 'school.homework.submission',
            'view_mode': 'tree,form',
            'domain': [('student_id', '=', self.id)],
            'context': {
                'default_student_id': self.id,
            },
        }
