# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolDoctor(models.Model):
    _name = 'school.doctor'
    _description = 'School Doctor'
    _rec_name = 'name'
    _order = 'name'
    _inherits = {'hr.employee': 'employee_id'}
    _check_company_auto = True

    employee_id = fields.Many2one(
        'hr.employee',
        required=True,
        ondelete='cascade',
        auto_join=True,
        string='Employee',
        help='Related HR employee. Created automatically when creating a doctor.',
    )
    school_id = fields.Many2one(
        'school.school',
        string='Assigned School',
        required=True,
        ondelete='restrict',
        check_company=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    active = fields.Boolean(default=True)
    license_number = fields.Char(string='Medical License')
    specialization = fields.Char()
    stock_location_id = fields.Many2one(
        'stock.location',
        string='Clinic Stock Location',
        domain="[('usage', '=', 'internal'), ('company_id', 'in', [company_id, False])]",
        help='Default location from which medical supplies are consumed.',
        check_company=True,
    )
    visit_ids = fields.One2many('school.doctor.visit', 'doctor_id', string='Visits')
    visit_count = fields.Integer(compute='_compute_visit_count')

    _sql_constraints = [
        (
            'employee_school_uniq',
            'unique(employee_id, school_id)',
            'This employee is already registered as a doctor in this school.',
        ),
    ]

    @api.depends('visit_ids')
    def _compute_visit_count(self):
        for doctor in self:
            doctor.visit_count = len(doctor.visit_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('employee_id') and not vals.get('name'):
                raise ValidationError(_('Please provide a doctor name.'))
            if vals.get('school_id') and not vals.get('company_id'):
                school = self.env['school.school'].browse(vals['school_id'])
                vals['company_id'] = school.company_id.id
        doctors = super().create(vals_list)
        doctors._sync_employee_company()
        return doctors

    def write(self, vals):
        if vals.get('school_id') and 'company_id' not in vals:
            school = self.env['school.school'].browse(vals['school_id'])
            vals = dict(vals, company_id=school.company_id.id)
        res = super().write(vals)
        if 'school_id' in vals or 'company_id' in vals:
            self._sync_employee_company()
        return res

    def _sync_employee_company(self):
        for doctor in self:
            company = doctor.company_id or doctor.school_id.company_id
            if (
                doctor.employee_id
                and company
                and doctor.employee_id.company_id != company
            ):
                doctor.employee_id.with_context(tracking_disable=True).sudo().write({
                    'company_id': company.id,
                })

    @api.onchange('school_id')
    def _onchange_school_id_company(self):
        if self.school_id:
            self.company_id = self.school_id.company_id


    def action_view_visits(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Doctor Visits'),
            'res_model': 'school.doctor.visit',
            'view_mode': 'tree,form',
            'domain': [('doctor_id', '=', self.id)],
            'context': {
                'default_doctor_id': self.id,
                'default_school_id': self.school_id.id,
            },
        }
