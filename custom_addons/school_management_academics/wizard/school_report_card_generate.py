# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SchoolReportCardGenerate(models.TransientModel):
    _name = 'school.report.card.generate'
    _description = 'Generate Report Cards'
    _rec_name = 'term_id'

    term_id = fields.Many2one('school.academic.term', required=True)
    class_ids = fields.Many2many(
        'school.class',
        string='Classes',
        domain="[('academic_year_id', '=', academic_year_id)]",
        help='Leave empty for every class of the term academic year.',
    )
    academic_year_id = fields.Many2one(related='term_id.academic_year_id')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if self.env.context.get('active_model') == 'school.academic.term':
            res.setdefault('term_id', self.env.context.get('active_id'))
        return res

    def action_generate(self):
        self.ensure_one()
        Card = self.env['school.report.card']
        classes = self.class_ids or self.env['school.class'].search([
            ('academic_year_id', '=', self.term_id.academic_year_id.id),
        ])
        existing = Card.search([('term_id', '=', self.term_id.id)])
        done_students = existing.mapped('student_id')
        vals = []
        for school_class in classes:
            for student in school_class.student_ids.filtered(
                lambda s: s.state == 'enrolled' and s not in done_students
            ):
                vals.append({
                    'student_id': student.id,
                    'term_id': self.term_id.id,
                    'class_id': school_class.id,
                })
        cards = Card.create(vals)
        to_compute = (cards | existing.filtered(
            lambda c: c.state == 'draft' and c.class_id in classes
        ))
        if not to_compute:
            raise UserError(_('No draft report cards to generate for this selection.'))
        to_compute.action_compute()
        return self.term_id.action_view_report_cards()
