# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolExam(models.Model):
    _name = 'school.exam'
    _description = 'Exam'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'exam_date desc, id desc'
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    school_id = fields.Many2one(
        'school.school',
        required=True,
        ondelete='restrict',
        check_company=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    class_id = fields.Many2one(
        'school.class',
        required=True,
        ondelete='restrict',
        domain="[('school_id', '=', school_id)]",
        tracking=True,
        check_company=True,
    )
    subject_id = fields.Many2one(
        'school.subject',
        required=True,
        ondelete='restrict',
        domain="[('school_id', '=', school_id)]",
        tracking=True,
        check_company=True,
    )
    teacher_id = fields.Many2one(
        'school.teacher',
        required=True,
        ondelete='restrict',
        domain="[('school_id', '=', school_id)]",
        tracking=True,
        check_company=True,
    )
    exam_date = fields.Date(
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    max_score = fields.Float(default=100.0, required=True)
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('done', 'Exam Done'),
            ('sent', 'Results Sent'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )
    result_ids = fields.One2many('school.exam.result', 'exam_id', string='Results')
    result_count = fields.Integer(compute='_compute_result_count')
    results_sent = fields.Boolean(default=False, copy=False)

    @api.depends('result_ids')
    def _compute_result_count(self):
        for exam in self:
            exam.result_count = len(exam.result_ids)

    @api.constrains('max_score')
    def _check_max_score(self):
        for exam in self:
            if exam.max_score <= 0:
                raise ValidationError('Maximum score must be greater than zero.')

    @api.constrains('class_id', 'subject_id', 'school_id')
    def _check_subject_in_grade(self):
        for exam in self:
            grade_subjects = exam.class_id.grade_level_id.subject_ids
            if exam.subject_id and grade_subjects and exam.subject_id not in grade_subjects:
                raise ValidationError(
                    'Subject "%s" is not assigned to grade level "%s".'
                    % (exam.subject_id.name, exam.class_id.grade_level_id.name)
                )

    def action_generate_results(self):
        """Create empty result lines for all students in the class."""
        for exam in self:
            existing_students = exam.result_ids.mapped('student_id')
            to_create = []
            for student in exam.class_id.student_ids:
                if student in existing_students:
                    continue
                to_create.append({
                    'exam_id': exam.id,
                    'student_id': student.id,
                    'score': 0.0,
                })
            if to_create:
                self.env['school.exam.result'].create(to_create)
        return True

    def action_mark_done(self):
        for exam in self:
            if not exam.result_ids:
                raise UserError(_('Generate and enter exam results before marking as done.'))
            missing = exam.result_ids.filtered(lambda r: r.score is False)
            if missing:
                raise UserError(_('All students must have a score before completing the exam.'))
        self.write({'state': 'done'})
        return True

    def action_send_exam_results(self):
        """Teacher action: email parents once the exam is done."""
        template = self.env.ref(
            'school_management.email_template_exam_result',
            raise_if_not_found=False,
        )
        if not template:
            raise UserError(_('Exam result email template is missing.'))

        for exam in self:
            if exam.state not in ('done', 'sent'):
                raise UserError(_('Mark the exam as done before sending results.'))
            if not exam.result_ids:
                raise UserError(_('There are no exam results to send.'))

            for result in exam.result_ids:
                result.action_notify_parents(template=template)

            exam.write({
                'state': 'sent',
                'results_sent': True,
            })
            exam.message_post(body=_('Exam results were sent to parents.'))
        return True

    def action_reset_draft(self):
        self.write({'state': 'draft', 'results_sent': False})
        return True


class SchoolExamResult(models.Model):
    _name = 'school.exam.result'
    _description = 'Exam Result'
    _rec_name = 'student_id'
    _order = 'student_id'

    exam_id = fields.Many2one('school.exam', required=True, ondelete='cascade')
    student_id = fields.Many2one('school.student', required=True, ondelete='cascade')
    score = fields.Float(required=True)
    max_score = fields.Float(related='exam_id.max_score', store=True, readonly=True)
    subject_id = fields.Many2one(related='exam_id.subject_id', store=True, readonly=True)
    class_id = fields.Many2one(related='exam_id.class_id', store=True, readonly=True)
    school_id = fields.Many2one(related='exam_id.school_id', store=True, readonly=True)
    # Stored so the Exam Results list can filter, group and use the search panel.
    teacher_id = fields.Many2one(related='exam_id.teacher_id', store=True, readonly=True)
    exam_date = fields.Date(related='exam_id.exam_date', store=True, readonly=True)
    exam_state = fields.Selection(
        related='exam_id.state',
        string='Exam Status',
        store=True,
        readonly=True,
    )
    parents_notified = fields.Boolean(default=False, copy=False)
    notes = fields.Char()

    _sql_constraints = [
        (
            'exam_student_uniq',
            'unique(exam_id, student_id)',
            'A student can have only one result per exam.',
        ),
    ]

    @api.constrains('score', 'exam_id')
    def _check_score_range(self):
        for result in self:
            if result.score < 0 or result.score > result.exam_id.max_score:
                raise ValidationError(
                    'Score must be between 0 and %s.' % result.exam_id.max_score
                )

    def action_notify_parents(self, template=None):
        template = template or self.env.ref(
            'school_management.email_template_exam_result',
            raise_if_not_found=False,
        )
        if not template:
            raise UserError(_('Exam result email template is missing.'))

        for result in self:
            parents = result.student_id.get_parents_with_email()
            if not parents:
                raise UserError(
                    _('Student "%s" has no parent with a valid email address.')
                    % result.student_id.name
                )
            for parent in parents:
                template.send_mail(
                    result.id,
                    force_send=True,
                    email_values={
                        'email_to': parent.email,
                        'recipient_ids': [(6, 0, [parent.id])],
                    },
                )
            result.parents_notified = True
        return True
