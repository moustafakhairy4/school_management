# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolTeacher(models.Model):
    _name = 'school.teacher'
    _description = 'Teacher'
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
        help='Related HR employee. Created automatically when creating a teacher.',
    )
    school_id = fields.Many2one(
        'school.school',
        string='Assigned School',
        required=True,
        ondelete='restrict',
        check_company=True,
    )
    # Overrides inherited hr.employee.company_id so multi-company follows the school.
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    active = fields.Boolean(default=True)
    subject_ids = fields.Many2many(
        'school.subject',
        'school_teacher_subject_rel',
        'teacher_id',
        'subject_id',
        string='Subjects',
        domain="[('school_id', '=', school_id)]",
    )
    class_ids = fields.One2many(
        'school.class',
        'homeroom_teacher_id',
        string='Homeroom Classes',
    )
    exam_ids = fields.One2many('school.exam', 'teacher_id', string='Exams')

    _sql_constraints = [
        (
            'employee_school_uniq',
            'unique(employee_id, school_id)',
            'This employee is already registered as a teacher in this school.',
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        """Create linked hr.employee automatically when missing (users → partner style)."""
        for vals in vals_list:
            if not vals.get('employee_id') and not vals.get('name'):
                raise ValidationError(_('Please provide a teacher name.'))
            if vals.get('school_id') and not vals.get('company_id'):
                school = self.env['school.school'].browse(vals['school_id'])
                vals['company_id'] = school.company_id.id
        teachers = super().create(vals_list)
        teachers._sync_employee_company()
        return teachers

    def write(self, vals):
        if vals.get('school_id') and 'company_id' not in vals:
            school = self.env['school.school'].browse(vals['school_id'])
            vals = dict(vals, company_id=school.company_id.id)
        res = super().write(vals)
        if 'school_id' in vals or 'company_id' in vals:
            self._sync_employee_company()
        return res

    def _sync_employee_company(self):
        for teacher in self:
            company = teacher.company_id or teacher.school_id.company_id
            if (
                teacher.employee_id
                and company
                and teacher.employee_id.company_id != company
            ):
                teacher.employee_id.with_context(tracking_disable=True).sudo().write({
                    'company_id': company.id,
                })

    @api.onchange('school_id')
    def _onchange_school_id(self):
        if self.school_id:
            self.company_id = self.school_id.company_id
        self.subject_ids = self.subject_ids.filtered(
            lambda s: s.school_id == self.school_id
        )
