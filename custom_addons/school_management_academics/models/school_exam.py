# -*- coding: utf-8 -*-

from odoo import api, fields, models


class SchoolExam(models.Model):
    _inherit = 'school.exam'

    term_id = fields.Many2one(
        'school.academic.term',
        string='Term',
        domain="[('school_id', '=', school_id)]",
        compute='_compute_term_id',
        store=True,
        readonly=False,
        tracking=True,
    )
    assessment_type_id = fields.Many2one(
        'school.assessment.type',
        string='Assessment Type',
        tracking=True,
    )
    weight = fields.Float(
        compute='_compute_weight',
        store=True,
        readonly=False,
        help='Weight of this exam in the term grade (defaults to the assessment type weight).',
    )

    @api.depends('exam_date', 'school_id')
    def _compute_term_id(self):
        Term = self.env['school.academic.term']
        for exam in self:
            term = exam.term_id
            if exam.exam_date and exam.school_id:
                term = Term.find_for_date(exam.school_id, exam.exam_date) or term
            exam.term_id = term

    @api.depends('assessment_type_id')
    def _compute_weight(self):
        for exam in self:
            exam.weight = exam.assessment_type_id.weight if exam.assessment_type_id else 1.0


class SchoolExamResult(models.Model):
    _inherit = 'school.exam.result'

    term_id = fields.Many2one(related='exam_id.term_id', store=True, readonly=True)
    assessment_type_id = fields.Many2one(
        related='exam_id.assessment_type_id',
        store=True,
        readonly=True,
    )
    weight = fields.Float(related='exam_id.weight', readonly=True)
    percentage = fields.Float(compute='_compute_percentage', store=True)

    @api.depends('score', 'max_score')
    def _compute_percentage(self):
        for result in self:
            result.percentage = (
                result.score / result.max_score * 100.0 if result.max_score else 0.0
            )
