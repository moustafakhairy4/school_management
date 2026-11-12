# -*- coding: utf-8 -*-

from odoo import _, api, fields, models


class SchoolStudent(models.Model):
    _inherit = 'school.student'

    activity_registration_ids = fields.One2many(
        'school.activity.registration', 'student_id', string='Activity Registrations',
    )
    achievement_ids = fields.One2many('school.activity.achievement', 'student_id', string='Achievements')
    activity_count = fields.Integer(compute='_compute_activity_count')

    @api.depends('activity_registration_ids.state')
    def _compute_activity_count(self):
        for student in self:
            student.activity_count = len(
                student.activity_registration_ids.filtered(lambda r: r.state == 'confirmed')
            )

    def action_view_activities(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Activities'),
            'res_model': 'school.activity.registration',
            'view_mode': 'tree,form',
            'domain': [('student_id', '=', self.id)],
            'context': {'default_student_id': self.id},
        }
