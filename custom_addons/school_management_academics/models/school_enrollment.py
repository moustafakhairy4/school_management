# -*- coding: utf-8 -*-

from odoo import api, fields, models


class SchoolEnrollment(models.Model):
    _name = 'school.enrollment'
    _description = 'Student Enrollment History'
    _rec_name = 'student_id'
    _order = 'date_start desc, id desc'
    _check_company_auto = True

    student_id = fields.Many2one(
        'school.student',
        required=True,
        ondelete='cascade',
        index=True,
    )
    school_id = fields.Many2one('school.school', required=True)
    company_id = fields.Many2one(
        related='school_id.company_id',
        store=True,
        readonly=True,
        index=True,
    )
    academic_year_id = fields.Many2one('school.academic.year', required=True)
    grade_level_id = fields.Many2one('school.grade.level', required=True)
    class_id = fields.Many2one('school.class')
    date_start = fields.Date(default=fields.Date.context_today, required=True)
    date_end = fields.Date()
    result = fields.Selection(
        [
            ('in_progress', 'In Progress'),
            ('promoted', 'Promoted'),
            ('repeated', 'Repeating'),
            ('graduated', 'Graduated'),
            ('transferred', 'Changed Class'),
            ('withdrawn', 'Withdrawn'),
        ],
        default='in_progress',
        required=True,
    )
    note = fields.Char()
    report_card_id = fields.Many2one(
        'school.report.card',
        compute='_compute_year_result',
        string='Report Card',
    )
    year_result = fields.Selection(
        [
            ('passed', 'Passed'),
            ('failed', 'Not Passed'),
            ('none', 'No Report Card'),
        ],
        compute='_compute_year_result',
        string='Year Result',
    )
    average_percentage = fields.Float(
        compute='_compute_year_result',
        string='Average %',
    )

    @api.depends('student_id', 'academic_year_id')
    def _compute_year_result(self):
        Card = self.env['school.report.card']
        for enrollment in self:
            card = Card.browse()
            if enrollment.student_id and enrollment.academic_year_id:
                card = Card.search([
                    ('student_id', '=', enrollment.student_id.id),
                    ('academic_year_id', '=', enrollment.academic_year_id.id),
                    ('state', 'in', ('validated', 'published')),
                ], order='term_id desc, id desc', limit=1)
            enrollment.report_card_id = card
            enrollment.average_percentage = card.average_percentage if card else 0.0
            if not card:
                enrollment.year_result = 'none'
            elif card.is_passed:
                enrollment.year_result = 'passed'
            else:
                enrollment.year_result = 'failed'

    def _close(self, result, note=False):
        vals = {'result': result, 'date_end': fields.Date.context_today(self)}
        if note:
            vals['note'] = note
        self.filtered(lambda e: e.result == 'in_progress').write(vals)
