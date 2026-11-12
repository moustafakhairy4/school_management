# -*- coding: utf-8 -*-

from odoo import api, fields, models

from .school_medical import CLINIC_GROUPS


class SchoolStudent(models.Model):
    _inherit = 'school.student'

    doctor_visit_ids = fields.One2many(
        'school.doctor.visit',
        'student_id',
        string='Doctor Visits',
    )
    doctor_visit_count = fields.Integer(compute='_compute_doctor_visit_count')
    medical_condition_ids = fields.One2many(
        'school.medical.condition',
        'student_id',
        string='Medical Conditions',
        groups=CLINIC_GROUPS,
    )
    vaccination_ids = fields.One2many(
        'school.vaccination',
        'student_id',
        string='Vaccinations',
        groups=CLINIC_GROUPS,
    )
    insurance_provider = fields.Char(groups=CLINIC_GROUPS)
    insurance_number = fields.Char(groups=CLINIC_GROUPS)
    family_doctor = fields.Char(groups=CLINIC_GROUPS)
    family_doctor_phone = fields.Char(groups=CLINIC_GROUPS)
    medical_consent = fields.Boolean(
        string='Emergency Treatment Consent',
        groups=CLINIC_GROUPS,
        help='Parents authorised the school to seek emergency treatment.',
    )
    medical_clearance_expiry = fields.Date(
        string='Fitness Clearance Valid Until',
        help='Sports / PE fitness certificate expiry date.',
    )
    medical_alert = fields.Char(
        compute='_compute_medical_alert',
        store=True,
        help='Summary of shared severe conditions, visible to all school staff.',
    )
    has_medical_alert = fields.Boolean(compute='_compute_medical_alert', store=True)

    @api.depends(
        'medical_condition_ids.severity',
        'medical_condition_ids.share_with_staff',
        'medical_condition_ids.active',
        'medical_condition_ids.name',
    )
    def _compute_medical_alert(self):
        for student in self:
            alerts = student.medical_condition_ids.filtered(
                lambda c: c.share_with_staff and c.severity in ('severe', 'life_threatening')
            )
            student.medical_alert = ', '.join(alerts.mapped('name')) or False
            student.has_medical_alert = bool(alerts)

    def is_medically_cleared(self, on_date=None):
        self.ensure_one()
        on_date = on_date or fields.Date.context_today(self)
        return bool(self.medical_clearance_expiry and self.medical_clearance_expiry >= on_date)

    def _compute_doctor_visit_count(self):
        grouped = self.env['school.doctor.visit']._read_group(
            [('student_id', 'in', self.ids)],
            ['student_id'],
            ['__count'],
        )
        counts = {student.id: count for student, count in grouped}
        for student in self:
            student.doctor_visit_count = counts.get(student.id, 0)

    def action_view_doctor_visits(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Doctor Visits',
            'res_model': 'school.doctor.visit',
            'view_mode': 'tree,form',
            'domain': [('student_id', '=', self.id)],
            'context': {
                'default_student_id': self.id,
                'default_school_id': self.school_id.id,
            },
        }
