# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolLegalCase(models.Model):
    _name = 'school.legal.case'
    _description = 'School Legal Case'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'incident_date desc, id desc'
    _check_company_auto = True

    name = fields.Char(
        required=True,
        copy=False,
        default=lambda self: _('New'),
        tracking=True,
    )
    party_type = fields.Selection(
        [
            ('student', 'Student'),
            ('teacher', 'Teacher'),
        ],
        required=True,
        default='student',
        tracking=True,
    )
    school_id = fields.Many2one(
        'school.school',
        required=True,
        tracking=True,
        check_company=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    student_id = fields.Many2one(
        'school.student',
        tracking=True,
        check_company=True,
        domain="[('school_id', '=', school_id)]",
    )
    teacher_id = fields.Many2one(
        'school.teacher',
        tracking=True,
        check_company=True,
        domain="[('school_id', '=', school_id)]",
    )
    case_type_id = fields.Many2one(
        'school.legal.case.type',
        required=True,
        tracking=True,
    )
    severity = fields.Selection(
        [
            ('low', 'Low'),
            ('medium', 'Medium'),
            ('high', 'High'),
            ('critical', 'Critical'),
        ],
        required=True,
        default='medium',
        tracking=True,
    )
    incident_date = fields.Datetime(
        required=True,
        default=fields.Datetime.now,
        tracking=True,
    )
    reported_date = fields.Date(
        default=fields.Date.context_today,
        tracking=True,
    )
    reporter_id = fields.Many2one(
        'res.users',
        string='Reported By',
        default=lambda self: self.env.user,
        tracking=True,
    )
    responsible_id = fields.Many2one(
        'res.users',
        string='Case Officer',
        tracking=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('submitted', 'Submitted'),
            ('under_review', 'Under Review'),
            ('hearing', 'Hearing'),
            ('decision', 'Decision'),
            ('closed', 'Closed'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )
    summary = fields.Char(required=True, tracking=True)
    description = fields.Html(string='Incident Details')
    evidence = fields.Html(string='Evidence / Attachments Notes')
    decision = fields.Html(string='Decision')
    sanction = fields.Selection(
        [
            ('none', 'No Sanction'),
            ('warning', 'Warning'),
            ('suspension', 'Suspension'),
            ('expulsion', 'Expulsion / Termination'),
            ('fine', 'Fine'),
            ('other', 'Other'),
        ],
        string='Sanction',
        tracking=True,
    )
    sanction_details = fields.Text()
    decision_date = fields.Date(tracking=True)
    action_ids = fields.One2many(
        'school.legal.case.action',
        'case_id',
        string='Case Actions',
    )
    action_count = fields.Integer(compute='_compute_action_count')
    closed_date = fields.Date(copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = (
                    self.env['ir.sequence'].next_by_code('school.legal.case')
                    or _('New')
                )
        return super().create(vals_list)

    @api.depends('action_ids')
    def _compute_action_count(self):
        for case in self:
            case.action_count = len(case.action_ids)

    @api.onchange('case_type_id')
    def _onchange_case_type_id(self):
        if self.case_type_id:
            self.severity = self.case_type_id.severity_default

    @api.onchange('party_type')
    def _onchange_party_type(self):
        if self.party_type == 'student':
            self.teacher_id = False
        elif self.party_type == 'teacher':
            self.student_id = False

    @api.onchange('student_id')
    def _onchange_student_id(self):
        if self.student_id:
            self.school_id = self.student_id.school_id
            self.party_type = 'student'

    @api.onchange('teacher_id')
    def _onchange_teacher_id(self):
        if self.teacher_id:
            self.school_id = self.teacher_id.school_id
            self.party_type = 'teacher'

    @api.constrains('party_type', 'student_id', 'teacher_id')
    def _check_party(self):
        for case in self:
            if case.party_type == 'student' and not case.student_id:
                raise ValidationError(_('Select a student for this legal case.'))
            if case.party_type == 'teacher' and not case.teacher_id:
                raise ValidationError(_('Select a teacher for this legal case.'))
            if case.party_type == 'student' and case.teacher_id:
                raise ValidationError(_('Teacher must be empty on a student case.'))
            if case.party_type == 'teacher' and case.student_id:
                raise ValidationError(_('Student must be empty on a teacher case.'))

    @api.constrains('student_id', 'teacher_id', 'school_id')
    def _check_school_consistency(self):
        for case in self:
            if case.student_id and case.student_id.school_id != case.school_id:
                raise ValidationError(_('Student must belong to the selected school.'))
            if case.teacher_id and case.teacher_id.school_id != case.school_id:
                raise ValidationError(_('Teacher must belong to the selected school.'))

    @api.constrains('case_type_id', 'party_type')
    def _check_case_type_party(self):
        for case in self:
            applies = case.case_type_id.party_type
            if applies not in ('both', case.party_type):
                raise ValidationError(
                    _('Case type "%s" cannot be used for %s cases.')
                    % (case.case_type_id.name, case.party_type)
                )

    def action_submit(self):
        for case in self:
            if case.state != 'draft':
                raise UserError(_('Only draft cases can be submitted.'))
        self.write({'state': 'submitted'})
        return True

    def action_start_review(self):
        for case in self:
            if case.state != 'submitted':
                raise UserError(_('Only submitted cases can move to review.'))
        self.write({'state': 'under_review'})
        return True

    def action_schedule_hearing(self):
        for case in self:
            if case.state != 'under_review':
                raise UserError(_('Only cases under review can move to hearing.'))
        self.write({'state': 'hearing'})
        return True

    def action_record_decision(self):
        for case in self:
            if case.state != 'hearing':
                raise UserError(_('Only hearing cases can move to decision.'))
            if not case.decision and not case.sanction:
                raise UserError(_('Enter a decision and/or sanction before continuing.'))
        self.write({
            'state': 'decision',
            'decision_date': fields.Date.context_today(self),
        })
        return True

    def action_close(self):
        for case in self:
            if case.state != 'decision':
                raise UserError(_('Only cases in decision can be closed.'))
        self.write({
            'state': 'closed',
            'closed_date': fields.Date.context_today(self),
        })
        return True

    def action_cancel(self):
        for case in self:
            if case.state == 'closed':
                raise UserError(_('Closed cases cannot be cancelled.'))
        self.write({'state': 'cancelled'})
        return True

    def action_reset_draft(self):
        self.filtered(lambda c: c.state == 'cancelled').write({'state': 'draft'})
        return True

    def action_add_action_log(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Case Action'),
            'res_model': 'school.legal.case.action',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_case_id': self.id,
            },
        }


class SchoolLegalCaseAction(models.Model):
    _name = 'school.legal.case.action'
    _description = 'Legal Case Action Log'
    _order = 'action_date desc, id desc'

    case_id = fields.Many2one(
        'school.legal.case',
        required=True,
        ondelete='cascade',
    )
    name = fields.Char(required=True, string='Action')
    action_date = fields.Datetime(
        required=True,
        default=fields.Datetime.now,
    )
    user_id = fields.Many2one(
        'res.users',
        string='Done By',
        default=lambda self: self.env.user,
        required=True,
    )
    notes = fields.Text()
    school_id = fields.Many2one(related='case_id.school_id', store=True, readonly=True)
    company_id = fields.Many2one(related='case_id.company_id', store=True, readonly=True)
