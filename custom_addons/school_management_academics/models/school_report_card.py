# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SchoolReportCard(models.Model):
    _name = 'school.report.card'
    _description = 'Student Report Card'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'term_id desc, class_id, student_id'
    _check_company_auto = True

    name = fields.Char(compute='_compute_name', store=True)
    student_id = fields.Many2one(
        'school.student',
        required=True,
        ondelete='cascade',
        index=True,
        check_company=True,
    )
    # Picking the student fills class, school/company, the current term (and
    # with it the academic year) and the grade scale; class and term stay
    # editable.
    term_id = fields.Many2one(
        'school.academic.term',
        required=True,
        ondelete='restrict',
        check_company=True,
        compute='_compute_term_id',
        store=True,
        readonly=False,
        precompute=True,
        domain="[('school_id', '=', school_id)]",
    )
    academic_year_id = fields.Many2one(related='term_id.academic_year_id', store=True, readonly=True)
    class_id = fields.Many2one(
        'school.class',
        required=True,
        check_company=True,
        compute='_compute_class_id',
        store=True,
        readonly=False,
        precompute=True,
    )
    school_id = fields.Many2one(
        'school.school',
        compute='_compute_school_company',
        store=True,
        precompute=True,
    )
    # Never empty: the student dropdown is company-checked against this, so an
    # empty company used to hide every student on a new card.
    company_id = fields.Many2one(
        'res.company',
        compute='_compute_school_company',
        store=True,
        precompute=True,
        index=True,
        default=lambda self: self.env.company,
    )
    grade_scale_id = fields.Many2one(
        'school.grade.scale',
        compute='_compute_grade_scale_id',
        store=True,
        precompute=True,
        readonly=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('validated', 'Validated'),
            ('published', 'Published'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )
    line_ids = fields.One2many('school.report.card.line', 'report_card_id', string='Subjects')
    average_percentage = fields.Float(compute='_compute_totals', store=True, string='Average %')
    overall_grade = fields.Char(compute='_compute_totals', store=True)
    gpa = fields.Float(compute='_compute_totals', store=True, string='GPA', digits=(3, 2))
    is_passed = fields.Boolean(compute='_compute_totals', store=True, string='Passed')
    rank = fields.Integer(readonly=True, help='Rank within the class for this term.')
    days_absent = fields.Integer(readonly=True)
    days_late = fields.Integer(readonly=True)
    behavior_points = fields.Integer(readonly=True)
    homeroom_comment = fields.Text()
    principal_comment = fields.Text()
    published_on = fields.Datetime(readonly=True, copy=False)

    _sql_constraints = [
        (
            'student_term_uniq',
            'unique(student_id, term_id)',
            'A student can only have one report card per term.',
        ),
    ]

    @api.depends('student_id')
    def _compute_class_id(self):
        for card in self:
            if card.student_id.class_id:
                card.class_id = card.student_id.class_id

    @api.depends('class_id', 'student_id')
    def _compute_school_company(self):
        for card in self:
            card.school_id = card.class_id.school_id or card.student_id.school_id
            card.company_id = (
                card.class_id.company_id
                or card.student_id.company_id
                or card.company_id
                or self.env.company
            )

    @api.depends('school_id')
    def _compute_term_id(self):
        """Default to the term running today; keep a term the user picked."""
        today = fields.Date.context_today(self)
        Term = self.env['school.academic.term']
        for card in self:
            if not card.school_id:
                continue
            if card.term_id and card.term_id.school_id == card.school_id:
                continue
            card.term_id = Term.find_for_date(card.school_id, today) or Term.search([
                ('school_id', '=', card.school_id.id),
                ('state', '=', 'open'),
            ], limit=1)

    @api.depends('term_id')
    def _compute_grade_scale_id(self):
        for card in self:
            card.grade_scale_id = card.term_id._get_grade_scale() if card.term_id else False

    @api.depends('student_id', 'term_id')
    def _compute_name(self):
        for card in self:
            card.name = '%s - %s' % (card.student_id.name or '', card.term_id.name or '')

    @api.depends('line_ids.percentage', 'line_ids.gpa_points', 'line_ids.is_passed', 'grade_scale_id')
    def _compute_totals(self):
        for card in self:
            lines = card.line_ids.filtered('has_results')
            if not lines:
                card.average_percentage = 0.0
                card.overall_grade = False
                card.gpa = 0.0
                card.is_passed = False
                continue
            average = sum(lines.mapped('percentage')) / len(lines)
            card.average_percentage = average
            band = card.grade_scale_id.get_band(average) if card.grade_scale_id else False
            card.overall_grade = band.name if band else False
            card.gpa = sum(lines.mapped('gpa_points')) / len(lines)
            card.is_passed = all(lines.mapped('is_passed'))

    def _get_term_results(self):
        self.ensure_one()
        return self.env['school.exam.result'].search([
            ('student_id', '=', self.student_id.id),
            ('exam_id.class_id', '=', self.class_id.id),
            ('exam_id.term_id', '=', self.term_id.id),
            ('exam_id.state', 'in', ('done', 'sent')),
        ])

    def action_compute(self):
        """(Re)build subject lines from completed exams of the term."""
        Line = self.env['school.report.card.line']
        for card in self:
            if card.state != 'draft':
                raise UserError(_('Only draft report cards can be recomputed.'))
            card.grade_scale_id = card.term_id._get_grade_scale()
            results = card._get_term_results()
            subjects = card.class_id.subject_ids | results.mapped('subject_id')
            comments = {line.subject_id.id: line.teacher_comment for line in card.line_ids}
            card.line_ids.unlink()
            vals = []
            for subject in subjects:
                subject_results = results.filtered(lambda r: r.subject_id == subject)
                total_weight = sum(subject_results.mapped('exam_id.weight'))
                if subject_results and total_weight:
                    percentage = sum(
                        r.percentage * r.exam_id.weight for r in subject_results
                    ) / total_weight
                else:
                    percentage = 0.0
                assignment = card.class_id.teaching_assignment_ids.filtered(
                    lambda a: a.subject_id == subject
                )[:1]
                vals.append({
                    'report_card_id': card.id,
                    'subject_id': subject.id,
                    'teacher_id': assignment.teacher_id.id,
                    'percentage': percentage,
                    'exam_count': len(subject_results),
                    'teacher_comment': comments.get(subject.id),
                })
            Line.create(vals)
            card._compute_attendance_and_behavior()
        self.mapped('term_id')._rank_report_cards()
        return True

    def _compute_attendance_and_behavior(self):
        AttendanceLine = self.env['school.attendance.line']
        for card in self:
            domain = [
                ('student_id', '=', card.student_id.id),
                ('date', '>=', card.term_id.date_start),
                ('date', '<=', card.term_id.date_end),
            ]
            absent = AttendanceLine.search(domain + [('status', '=', 'absent')])
            late = AttendanceLine.search(domain + [('status', '=', 'late')])
            notes = self.env['school.behavior.note'].search([
                ('student_id', '=', card.student_id.id),
                ('date', '>=', card.term_id.date_start),
                ('date', '<=', card.term_id.date_end),
            ])
            card.write({
                'days_absent': len(set(absent.mapped('date'))),
                'days_late': len(late),
                'behavior_points': sum(notes.mapped('points')),
            })

    def action_validate(self):
        for card in self:
            if card.state != 'draft':
                raise UserError(_('Only draft report cards can be validated.'))
            if not card.line_ids:
                raise UserError(_('Compute the report card of %s first.') % card.student_id.name)
        self.write({'state': 'validated'})
        return True

    def action_publish(self):
        template = self.env.ref(
            'school_management_academics.mail_template_report_card_published',
            raise_if_not_found=False,
        )
        for card in self:
            if card.state != 'validated':
                raise UserError(_('Validate the report card before publishing it.'))
            card.write({'state': 'published', 'published_on': fields.Datetime.now()})
            parents = card.student_id.get_parents_with_email()
            if template and parents:
                template.send_mail(card.id)
                card.message_post(
                    body=_('Report card emailed to %s.') % ', '.join(parents.mapped('name'))
                )
        return True

    def action_reset_draft(self):
        self.write({'state': 'draft', 'published_on': False})
        return True


class SchoolReportCardLine(models.Model):
    _name = 'school.report.card.line'
    _description = 'Report Card Subject Line'
    _rec_name = 'subject_id'
    _order = 'report_card_id, subject_id'

    report_card_id = fields.Many2one('school.report.card', required=True, ondelete='cascade')
    subject_id = fields.Many2one('school.subject', required=True)
    teacher_id = fields.Many2one('school.teacher')
    percentage = fields.Float(string='Score %', digits=(5, 2))
    exam_count = fields.Integer(string='Assessments')
    has_results = fields.Boolean(compute='_compute_band', store=True)
    grade = fields.Char(compute='_compute_band', store=True)
    gpa_points = fields.Float(compute='_compute_band', store=True)
    is_passed = fields.Boolean(compute='_compute_band', store=True)
    teacher_comment = fields.Char()

    @api.depends('percentage', 'exam_count', 'report_card_id.grade_scale_id')
    def _compute_band(self):
        for line in self:
            scale = line.report_card_id.grade_scale_id
            line.has_results = bool(line.exam_count)
            band = scale.get_band(line.percentage) if scale and line.exam_count else False
            line.grade = band.name if band else False
            line.gpa_points = band.gpa_points if band else 0.0
            pass_mark = scale.pass_percentage if scale else 50.0
            line.is_passed = bool(line.exam_count) and line.percentage >= pass_mark


class SchoolAcademicTerm(models.Model):
    _inherit = 'school.academic.term'

    def _rank_report_cards(self):
        for term in self:
            cards = term.report_card_ids
            for school_class in cards.mapped('class_id'):
                ordered = cards.filtered(lambda c: c.class_id == school_class).sorted(
                    'average_percentage', reverse=True
                )
                for position, card in enumerate(ordered, start=1):
                    card.rank = position
