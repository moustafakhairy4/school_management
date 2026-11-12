# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolHomework(models.Model):
    _name = 'school.homework'
    _description = 'Homework / Assignment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_due desc, id desc'
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    class_id = fields.Many2one('school.class', required=True, check_company=True, tracking=True)
    school_id = fields.Many2one(related='class_id.school_id', store=True, readonly=True)
    company_id = fields.Many2one(related='class_id.company_id', store=True, readonly=True, index=True)
    subject_id = fields.Many2one(
        'school.subject',
        required=True,
        domain="[('school_id', '=', school_id)]",
    )
    teacher_id = fields.Many2one('school.teacher', domain="[('school_id', '=', school_id)]")
    date_assigned = fields.Date(default=fields.Date.context_today, required=True)
    date_due = fields.Date(required=True, tracking=True)
    description = fields.Html()
    attachment_ids = fields.Many2many('ir.attachment', string='Material')
    max_score = fields.Float(default=10.0)
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('published', 'Published'),
            ('closed', 'Closed'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )
    submission_ids = fields.One2many('school.homework.submission', 'homework_id', string='Submissions')
    submitted_count = fields.Integer(compute='_compute_counts')
    pending_count = fields.Integer(compute='_compute_counts')

    @api.depends('submission_ids.state')
    def _compute_counts(self):
        for homework in self:
            states = homework.submission_ids.mapped('state')
            homework.submitted_count = sum(1 for s in states if s in ('submitted', 'graded'))
            homework.pending_count = sum(1 for s in states if s in ('pending', 'late'))

    @api.constrains('date_assigned', 'date_due')
    def _check_dates(self):
        for homework in self:
            if homework.date_due < homework.date_assigned:
                raise ValidationError(_('Due date cannot be before the assignment date.'))

    @api.onchange('class_id', 'subject_id')
    def _onchange_class_subject(self):
        if self.class_id and self.subject_id:
            assignment = self.class_id.teaching_assignment_ids.filtered(
                lambda a: a.subject_id == self.subject_id
            )[:1]
            if assignment:
                self.teacher_id = assignment.teacher_id

    def action_publish(self):
        Submission = self.env['school.homework.submission']
        for homework in self:
            if homework.state != 'draft':
                raise UserError(_('Only draft homework can be published.'))
            existing = homework.submission_ids.mapped('student_id')
            students = homework.class_id.student_ids.filtered(
                lambda s: s.state == 'enrolled' and s not in existing
            )
            Submission.create([
                {'homework_id': homework.id, 'student_id': student.id}
                for student in students
            ])
            homework.state = 'published'
        return True

    def action_close(self):
        self.write({'state': 'closed'})
        self.mapped('submission_ids').filtered(lambda s: s.state == 'pending').write({'state': 'late'})
        return True

    def action_reset_draft(self):
        self.write({'state': 'draft'})
        return True

    @api.model
    def _cron_flag_late_submissions(self):
        today = fields.Date.context_today(self)
        self.env['school.homework.submission'].search([
            ('state', '=', 'pending'),
            ('homework_id.state', '=', 'published'),
            ('homework_id.date_due', '<', today),
        ]).write({'state': 'late'})


class SchoolHomeworkSubmission(models.Model):
    _name = 'school.homework.submission'
    _description = 'Homework Submission'
    _rec_name = 'student_id'
    _order = 'homework_id, student_id'

    homework_id = fields.Many2one('school.homework', required=True, ondelete='cascade')
    student_id = fields.Many2one('school.student', required=True, ondelete='cascade')
    class_id = fields.Many2one(related='homework_id.class_id', store=True, readonly=True)
    school_id = fields.Many2one(related='homework_id.school_id', store=True, readonly=True)
    company_id = fields.Many2one(related='homework_id.company_id', store=True, readonly=True)
    date_due = fields.Date(related='homework_id.date_due', store=True, readonly=True)
    state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('submitted', 'Submitted'),
            ('late', 'Late / Missing'),
            ('graded', 'Graded'),
        ],
        default='pending',
        required=True,
    )
    submitted_on = fields.Datetime(readonly=True)
    is_late = fields.Boolean(readonly=True)
    attachment_ids = fields.Many2many('ir.attachment', string='Student Work')
    score = fields.Float()
    feedback = fields.Text()

    _sql_constraints = [
        (
            'homework_student_uniq',
            'unique(homework_id, student_id)',
            'A student can only have one submission per homework.',
        ),
    ]

    def action_submit(self):
        now = fields.Datetime.now()
        for submission in self:
            if submission.state == 'graded':
                raise UserError(_('This submission is already graded.'))
            due = submission.homework_id.date_due
            submission.write({
                'state': 'submitted',
                'submitted_on': now,
                'is_late': bool(due and fields.Date.context_today(submission) > due),
            })
        return True

    def action_grade(self):
        for submission in self:
            if submission.score > submission.homework_id.max_score:
                raise ValidationError(
                    _('Score cannot exceed %s.') % submission.homework_id.max_score
                )
        self.write({'state': 'graded'})
        return True
