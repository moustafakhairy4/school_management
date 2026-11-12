# -*- coding: utf-8 -*-

from odoo import fields, models


class SchoolStudent(models.Model):
    _inherit = 'school.student'

    legal_case_ids = fields.One2many(
        'school.legal.case',
        'student_id',
        string='Legal Cases',
    )
    legal_case_count = fields.Integer(compute='_compute_legal_case_count')

    def _compute_legal_case_count(self):
        for student in self:
            student.legal_case_count = len(student.legal_case_ids)

    def action_view_legal_cases(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Legal Cases',
            'res_model': 'school.legal.case',
            'view_mode': 'tree,form',
            'domain': [('student_id', '=', self.id)],
            'context': {
                'default_party_type': 'student',
                'default_student_id': self.id,
                'default_school_id': self.school_id.id,
            },
        }

    def action_create_legal_case(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'New Legal Case',
            'res_model': 'school.legal.case',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_party_type': 'student',
                'default_student_id': self.id,
                'default_school_id': self.school_id.id,
            },
        }
