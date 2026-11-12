# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

CLINIC_GROUPS = 'school_management_clinic.group_school_doctor,school_management.group_school_manager'


class SchoolMedicalCondition(models.Model):
    _name = 'school.medical.condition'
    _description = 'Student Medical Condition'
    _order = 'severity_rank desc, condition_type, name'

    student_id = fields.Many2one('school.student', required=True, ondelete='cascade', index=True)
    school_id = fields.Many2one(related='student_id.school_id', store=True)
    company_id = fields.Many2one(related='student_id.company_id', store=True)
    condition_type = fields.Selection(
        [
            ('allergy', 'Allergy'),
            ('chronic', 'Chronic Condition'),
            ('medication', 'Regular Medication'),
            ('dietary', 'Dietary Restriction'),
            ('other', 'Other'),
        ],
        required=True,
        default='allergy',
    )
    name = fields.Char(required=True, string='Description')
    severity = fields.Selection(
        [
            ('mild', 'Mild'),
            ('moderate', 'Moderate'),
            ('severe', 'Severe'),
            ('life_threatening', 'Life-threatening'),
        ],
        default='mild',
        required=True,
    )
    severity_rank = fields.Integer(compute='_compute_severity_rank', store=True)
    action_plan = fields.Text(help='What staff must do in an emergency (e.g. use the EpiPen in the bag).')
    medication_schedule = fields.Char(help='For regular medication: dose and time, e.g. "5 ml at 12:00".')
    share_with_staff = fields.Boolean(
        default=True,
        help='Show this condition in the medical alert visible to teachers, '
             'drivers and activity coaches.',
    )
    active = fields.Boolean(default=True)

    @api.depends('severity')
    def _compute_severity_rank(self):
        ranks = {'mild': 1, 'moderate': 2, 'severe': 3, 'life_threatening': 4}
        for condition in self:
            condition.severity_rank = ranks.get(condition.severity, 0)


class SchoolVaccination(models.Model):
    _name = 'school.vaccination'
    _description = 'Student Vaccination'
    _order = 'date desc, id desc'

    student_id = fields.Many2one('school.student', required=True, ondelete='cascade', index=True)
    school_id = fields.Many2one(related='student_id.school_id', store=True)
    company_id = fields.Many2one(related='student_id.company_id', store=True)
    name = fields.Char(string='Vaccine', required=True)
    dose = fields.Char(help='e.g. "1st dose", "Booster"')
    date = fields.Date(required=True)
    next_due_date = fields.Date()
    proof_document = fields.Binary(attachment=True)
    proof_filename = fields.Char()

    @api.constrains('date', 'next_due_date')
    def _check_dates(self):
        for vaccination in self:
            if vaccination.next_due_date and vaccination.next_due_date <= vaccination.date:
                raise ValidationError(_('The next due date must be after the vaccination date.'))
