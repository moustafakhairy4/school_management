# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SchoolAcademicYearGradeFee(models.Model):
    _inherit = 'school.academic.year.grade.fee'

    applied_count = fields.Integer(
        string='Applicants',
        compute='_compute_applicant_capacity',
        help='Students who applied for this grade in this academic year.',
    )
    applicant_count = fields.Integer(
        string='Accepted Applicants',
        compute='_compute_applicant_capacity',
        help='Submitted/paid student lines counted against Max Applicants capacity.',
    )
    seats_available = fields.Integer(
        string='Seats Available',
        compute='_compute_applicant_capacity',
    )
    is_full = fields.Boolean(
        string='Full',
        compute='_compute_applicant_capacity',
    )

    def _student_line_domain(self, accepted_only=False):
        self.ensure_one()
        domain = [
            ('school_id', '=', self.school_id.id),
            ('grade_level_id', '=', self.grade_level_id.id),
            ('academic_year_id', '=', self.academic_year_id.id),
            ('admission_id.state', 'not in', ('cancelled', 'withdrawn', 'refunded')),
        ]
        if accepted_only:
            domain.append(
                (
                    'admission_id.state',
                    'in',
                    (
                        'submitted',
                        'fee_pending',
                        'paid',
                        'waitlisted',
                        'done',
                        'refund_pending',
                    ),
                )
            )
        return domain

    def _get_applied_student_lines(self):
        self.ensure_one()
        return self.env['school.admission.student'].search(self._student_line_domain())

    def _get_accepted_student_lines(self):
        self.ensure_one()
        return self.env['school.admission.student'].search(
            self._student_line_domain(accepted_only=True)
        )

    def _get_applied_admissions(self):
        self.ensure_one()
        return self._get_applied_student_lines().mapped('admission_id')

    def _get_accepted_admissions(self):
        """Return accepted student lines counted against capacity (legacy name)."""
        return self._get_accepted_student_lines()

    @api.depends(
        'max_applicants',
        'school_id',
        'grade_level_id',
        'academic_year_id',
    )
    def _compute_applicant_capacity(self):
        for grade_fee in self:
            if not grade_fee.school_id or not grade_fee.grade_level_id or not grade_fee.academic_year_id:
                grade_fee.applied_count = 0
                grade_fee.applicant_count = 0
                grade_fee.seats_available = grade_fee.max_applicants or 0
                grade_fee.is_full = False
                continue
            applied = grade_fee._get_applied_student_lines()
            accepted = grade_fee._get_accepted_student_lines()
            grade_fee.applied_count = len(applied)
            grade_fee.applicant_count = len(accepted)
            if grade_fee.max_applicants:
                available = max(grade_fee.max_applicants - len(accepted), 0)
                grade_fee.seats_available = available
                grade_fee.is_full = available <= 0
            else:
                grade_fee.seats_available = 0
                grade_fee.is_full = False

    def _check_can_accept(self, additional=1, exclude_admission_ids=None):
        self.ensure_one()
        if not self.max_applicants:
            return True
        exclude_admission_ids = set(exclude_admission_ids or [])
        current = self._get_accepted_student_lines().filtered(
            lambda line: line.admission_id.id not in exclude_admission_ids
        )
        if len(current) + additional > self.max_applicants:
            raise UserError(
                _(
                    'Grade "%(grade)s" for %(year)s is full '
                    '(%(count)s/%(max)s applicants). '
                    'Increase Max Applicants on the grade fee plan.'
                ) % {
                    'grade': self.grade_level_id.display_name,
                    'year': self.academic_year_id.display_name,
                    'count': len(current),
                    'max': self.max_applicants,
                }
            )
        return True

    def action_view_applicants(self):
        self.ensure_one()
        admissions = self._get_applied_admissions()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Applicants — %s (%s)') % (
                self.grade_level_id.display_name,
                self.academic_year_id.display_name,
            ),
            'res_model': 'school.admission',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', admissions.ids)],
            'context': {
                'create': False,
                'default_school_id': self.school_id.id,
                'default_academic_year_id': self.academic_year_id.id,
            },
        }
