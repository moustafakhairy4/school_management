# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import format_date


class SchoolAcademicTerm(models.Model):
    _name = 'school.academic.term'
    _description = 'Academic Term'
    _order = 'academic_year_id desc, sequence, date_start'
    _check_company_auto = True

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    academic_year_id = fields.Many2one(
        'school.academic.year',
        required=True,
        ondelete='cascade',
        check_company=True,
    )
    school_id = fields.Many2one(
        related='academic_year_id.school_id',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related='academic_year_id.company_id',
        store=True,
        readonly=True,
        index=True,
    )
    date_start = fields.Date(required=True)
    date_end = fields.Date(required=True)
    state = fields.Selection(
        [
            ('draft', 'Planned'),
            ('open', 'In Progress'),
            ('closed', 'Closed'),
        ],
        default='draft',
        required=True,
    )
    grade_scale_id = fields.Many2one(
        'school.grade.scale',
        help='Grade scale used on report cards of this term. '
             'Defaults to the school scale when empty.',
    )
    report_card_ids = fields.One2many('school.report.card', 'term_id', string='Report Cards')
    report_card_count = fields.Integer(compute='_compute_report_card_count')

    _sql_constraints = [
        (
            'name_year_uniq',
            'unique(academic_year_id, name)',
            'Term name must be unique per academic year.',
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        terms = super().create(vals_list)
        terms._assign_exams_without_term()
        return terms

    def write(self, vals):
        res = super().write(vals)
        if {'date_start', 'date_end', 'academic_year_id'} & set(vals):
            self._assign_exams_without_term()
        return res

    def _assign_exams_without_term(self):
        """Link exams dated inside the term that have no term yet.

        school.exam.term_id is computed from exam_date, but only recomputes
        when the exam changes; exams created before their term existed would
        otherwise never be counted on report cards. Exams that already have a
        term (possibly chosen by hand) are left alone.
        """
        Exam = self.env['school.exam']
        for term in self:
            if not (term.school_id and term.date_start and term.date_end):
                continue
            Exam.search([
                ('term_id', '=', False),
                ('school_id', '=', term.school_id.id),
                ('exam_date', '>=', term.date_start),
                ('exam_date', '<=', term.date_end),
            ]).write({'term_id': term.id})

    @api.depends('name', 'school_id.name', 'date_start', 'date_end')
    def _compute_display_name(self):
        """[School] Term 1 (start~end), dates in the user's language format."""
        for term in self:
            label = term.name or ''
            if term.school_id:
                label = '[%s] %s' % (term.school_id.name, label)
            if term.date_start and term.date_end:
                label = '%s (%s~%s)' % (
                    label,
                    format_date(self.env, term.date_start),
                    format_date(self.env, term.date_end),
                )
            term.display_name = label

    @api.depends('report_card_ids')
    def _compute_report_card_count(self):
        for term in self:
            term.report_card_count = len(term.report_card_ids)

    @api.constrains('date_start', 'date_end', 'academic_year_id')
    def _check_dates(self):
        for term in self:
            if term.date_end < term.date_start:
                raise ValidationError(_('Term end date must be after its start date.'))
            year = term.academic_year_id
            if year.date_start and year.date_end and (
                term.date_start < year.date_start or term.date_end > year.date_end
            ):
                raise ValidationError(
                    _('Term "%s" must lie within academic year "%s".') % (term.name, year.name)
                )
            # Parent save updates several terms in one write. Checking each line
            # against the database still sees the previous dates of the other lines.
            if self.env.context.get('school_skip_term_overlap'):
                continue
            overlap = self.search([
                ('id', '!=', term.id),
                ('academic_year_id', '=', year.id),
                ('date_start', '<=', term.date_end),
                ('date_end', '>=', term.date_start),
            ], limit=1)
            if overlap:
                raise ValidationError(term._overlap_message(overlap))

    def _overlap_message(self, other):
        self.ensure_one()
        return _(
            'Term "%(term)s" (%(start)s → %(end)s) overlaps with term "%(other)s" (%(other_start)s → %(other_end)s).'
        ) % {
            'term': self.name,
            'start': self.date_start,
            'end': self.date_end,
            'other': other.name,
            'other_start': other.date_start,
            'other_end': other.date_end,
        }

    @api.model
    def find_for_date(self, school, date):
        return self.search([
            ('school_id', '=', school.id),
            ('date_start', '<=', date),
            ('date_end', '>=', date),
        ], limit=1)

    def _get_grade_scale(self):
        self.ensure_one()
        return (
            self.grade_scale_id
            or self.env['school.grade.scale'].search([
                ('school_id', 'in', (self.school_id.id, False)),
            ], order='school_id, sequence', limit=1)
        )

    def action_open(self):
        self.write({'state': 'open'})
        return True

    def action_close(self):
        self.write({'state': 'closed'})
        return True

    def action_reset_draft(self):
        self.write({'state': 'draft'})
        return True

    def action_view_report_cards(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Report Cards'),
            'res_model': 'school.report.card',
            'view_mode': 'tree,form',
            'domain': [('term_id', '=', self.id)],
            'context': {'default_term_id': self.id},
        }


class SchoolAcademicYear(models.Model):
    _inherit = 'school.academic.year'

    term_ids = fields.One2many('school.academic.term', 'academic_year_id', string='Terms')

    def write(self, vals):
        if 'term_ids' not in vals:
            return super().write(vals)
        res = super(SchoolAcademicYear, self.with_context(school_skip_term_overlap=True)).write(vals)
        self._check_term_overlap()
        return res

    @api.model_create_multi
    def create(self, vals_list):
        years = super(
            SchoolAcademicYear, self.with_context(school_skip_term_overlap=True)
        ).create(vals_list)
        years.filtered('term_ids')._check_term_overlap()
        return years

    def _check_term_overlap(self):
        """Validate the final term dates after every line of the year has been saved."""
        for year in self:
            terms = year.term_ids.sorted(key=lambda term: (term.date_start, term.id))
            for index, term in enumerate(terms):
                for other in terms[index + 1:]:
                    if term.date_start <= other.date_end and term.date_end >= other.date_start:
                        raise ValidationError(term._overlap_message(other))

    def action_generate_terms(self, count=3):
        """Split the year into `count` equal terms (e.g. 3 trimesters, 2 semesters)."""
        Term = self.env['school.academic.term']
        for year in self:
            if year.term_ids or not (year.date_start and year.date_end):
                continue
            span = (year.date_end - year.date_start).days + 1
            step = span // count
            start = year.date_start
            for index in range(count):
                end = year.date_end if index == count - 1 else start + timedelta(days=step - 1)
                Term.create({
                    'name': _('Term %s') % (index + 1),
                    'sequence': index + 1,
                    'academic_year_id': year.id,
                    'date_start': start,
                    'date_end': end,
                })
                start = end + timedelta(days=1)
        return True
