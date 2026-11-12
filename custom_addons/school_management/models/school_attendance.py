# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolAttendanceSheet(models.Model):
    _name = 'school.attendance.sheet'
    _description = 'Attendance Sheet'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'
    _check_company_auto = True

    name = fields.Char(compute='_compute_name', store=True)
    school_id = fields.Many2one(
        'school.school',
        required=True,
        check_company=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    class_id = fields.Many2one(
        'school.class',
        required=True,
        check_company=True,
        domain="[('school_id', '=', school_id)]",
        tracking=True,
    )
    date = fields.Date(
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    teacher_id = fields.Many2one(
        'school.teacher',
        domain="[('school_id', '=', school_id)]",
        tracking=True,
    )
    subject_id = fields.Many2one(
        'school.subject',
        domain="[('school_id', '=', school_id)]",
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('done', 'Confirmed'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )
    line_ids = fields.One2many(
        'school.attendance.line',
        'sheet_id',
        string='Attendance Lines',
    )
    present_count = fields.Integer(compute='_compute_stats')
    absent_count = fields.Integer(compute='_compute_stats')

    _sql_constraints = [
        (
            'class_date_subject_uniq',
            'unique(class_id, date, subject_id)',
            'An attendance sheet already exists for this class/date/subject.',
        ),
    ]

    @api.depends('class_id', 'date', 'subject_id')
    def _compute_name(self):
        for sheet in self:
            parts = [
                sheet.class_id.name or '',
                fields.Date.to_string(sheet.date) if sheet.date else '',
                sheet.subject_id.name or 'General',
            ]
            sheet.name = ' / '.join(parts)

    @api.depends('line_ids.status')
    def _compute_stats(self):
        for sheet in self:
            sheet.present_count = len(sheet.line_ids.filtered(lambda l: l.status == 'present'))
            sheet.absent_count = len(sheet.line_ids.filtered(lambda l: l.status == 'absent'))

    @api.onchange('class_id')
    def _onchange_class_id(self):
        if self.class_id:
            self.school_id = self.class_id.school_id
            self.teacher_id = self.class_id.homeroom_teacher_id

    def action_generate_lines(self):
        for sheet in self:
            existing = sheet.line_ids.mapped('student_id')
            vals = []
            for student in sheet.class_id.student_ids.filtered(lambda s: s.state == 'enrolled'):
                if student in existing:
                    continue
                vals.append({
                    'sheet_id': sheet.id,
                    'student_id': student.id,
                    'status': 'present',
                })
            if vals:
                self.env['school.attendance.line'].create(vals)
        return True

    def action_confirm(self):
        for sheet in self:
            if not sheet.line_ids:
                raise UserError(_('Generate attendance lines before confirming.'))
        self.write({'state': 'done'})
        return True

    def action_draft(self):
        self.write({'state': 'draft'})
        return True


class SchoolAttendanceLine(models.Model):
    _name = 'school.attendance.line'
    _description = 'Attendance Line'
    _rec_name = 'student_id'
    _order = 'student_id'

    sheet_id = fields.Many2one(
        'school.attendance.sheet',
        required=True,
        ondelete='cascade',
    )
    student_id = fields.Many2one(
        'school.student',
        required=True,
        ondelete='cascade',
    )
    status = fields.Selection(
        [
            ('present', 'Present'),
            ('absent', 'Absent'),
            ('late', 'Late'),
            ('excused', 'Excused'),
        ],
        required=True,
        default='present',
    )
    note = fields.Char()
    date = fields.Date(related='sheet_id.date', store=True, readonly=True)
    class_id = fields.Many2one(related='sheet_id.class_id', store=True, readonly=True)
    school_id = fields.Many2one(related='sheet_id.school_id', store=True, readonly=True)

    _sql_constraints = [
        (
            'sheet_student_uniq',
            'unique(sheet_id, student_id)',
            'A student can appear only once on an attendance sheet.',
        ),
    ]

    @api.constrains('student_id', 'sheet_id')
    def _check_student_in_class(self):
        for line in self:
            if line.student_id.class_id and line.student_id.class_id != line.sheet_id.class_id:
                raise ValidationError(
                    'Student "%s" is not in class "%s".'
                    % (line.student_id.name, line.sheet_id.class_id.name)
                )
