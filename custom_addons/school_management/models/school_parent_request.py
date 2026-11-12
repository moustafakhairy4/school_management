# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolParentRequest(models.Model):
    _name = 'school.parent.request'
    _description = 'Parent Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'
    _check_company_auto = True

    name = fields.Char(
        required=True,
        copy=False,
        default=lambda self: _('New'),
        tracking=True,
    )
    parent_id = fields.Many2one(
        'res.partner',
        string='Parent',
        required=True,
        tracking=True,
        default=lambda self: self.env.user.partner_id,
    )
    student_id = fields.Many2one(
        'school.student',
        required=True,
        tracking=True,
        check_company=True,
        domain="[('parent_relation_ids.parent_id', '=', parent_id)]",
    )
    school_id = fields.Many2one(
        related='student_id.school_id',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related='student_id.company_id',
        store=True,
        readonly=True,
        index=True,
    )
    request_type = fields.Selection(
        [
            ('sick_leave', 'Sick Leave'),
            ('absence', 'Absence / Leave Request'),
            ('question', 'Question / Inquiry'),
            ('document', 'Document Request'),
            ('meeting', 'Meeting Request'),
            ('other', 'Other'),
        ],
        required=True,
        default='question',
        tracking=True,
    )
    subject = fields.Char(required=True, tracking=True)
    description = fields.Text(required=True)
    date_from = fields.Date(string='From')
    date_to = fields.Date(string='To')
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('submitted', 'Submitted'),
            ('in_progress', 'In Progress'),
            ('answered', 'Answered'),
            ('approved', 'Approved'),
            ('rejected', 'Rejected'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )
    response = fields.Text(string='School Response', tracking=True)
    response_date = fields.Datetime(readonly=True, copy=False)
    responsible_id = fields.Many2one(
        'res.users',
        string='Assigned To',
        tracking=True,
    )
    user_id = fields.Many2one(
        'res.users',
        string='Submitted By',
        default=lambda self: self.env.user,
        readonly=True,
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('school.parent.request') or _('New')
        return super().create(vals_list)

    @api.onchange('parent_id')
    def _onchange_parent_id(self):
        if self.student_id and self.parent_id:
            linked = self.student_id.parent_relation_ids.mapped('parent_id')
            if self.parent_id not in linked:
                self.student_id = False

    @api.constrains('date_from', 'date_to', 'request_type')
    def _check_leave_dates(self):
        for request in self:
            if request.request_type in ('sick_leave', 'absence'):
                if not request.date_from or not request.date_to:
                    raise ValidationError(
                        _('Please set From and To dates for leave / absence requests.')
                    )
                if request.date_to < request.date_from:
                    raise ValidationError(_('End date must be on or after the start date.'))

    @api.constrains('parent_id', 'student_id')
    def _check_parent_student_link(self):
        for request in self:
            parents = request.student_id.parent_relation_ids.mapped('parent_id')
            if request.parent_id not in parents:
                raise ValidationError(
                    _('Parent "%s" is not linked to student "%s".')
                    % (request.parent_id.display_name, request.student_id.display_name)
                )

    def action_submit(self):
        for request in self:
            if request.state != 'draft':
                raise UserError(_('Only draft requests can be submitted.'))
            if request.request_type in ('sick_leave', 'absence') and (
                not request.date_from or not request.date_to
            ):
                raise UserError(_('Set leave dates before submitting.'))
        self.write({'state': 'submitted'})
        for request in self:
            request.message_post(body=_('Request submitted by parent.'))
        return True

    def action_in_progress(self):
        for request in self:
            if request.state != 'submitted':
                raise UserError(_('Only submitted requests can be set in progress.'))
        vals = {'state': 'in_progress'}
        for request in self:
            request.write({
                **vals,
                'responsible_id': request.responsible_id.id or self.env.user.id,
            })
        return True

    def action_answer(self):
        for request in self:
            if request.state not in ('submitted', 'in_progress'):
                raise UserError(_('Only open requests can be answered.'))
            if not request.response:
                raise UserError(_('Please enter a school response before answering.'))
        self.write({
            'state': 'answered',
            'response_date': fields.Datetime.now(),
            'responsible_id': self.env.user.id,
        })
        return True

    def action_approve(self):
        for request in self:
            if request.state not in ('submitted', 'in_progress', 'answered'):
                raise UserError(_('This request cannot be approved in its current state.'))
        self.write({
            'state': 'approved',
            'response_date': fields.Datetime.now(),
            'responsible_id': self.env.user.id,
        })
        return True

    def action_reject(self):
        for request in self:
            if request.state not in ('submitted', 'in_progress', 'answered'):
                raise UserError(_('This request cannot be rejected in its current state.'))
            if not request.response:
                raise UserError(_('Please enter a reason in School Response before rejecting.'))
        self.write({
            'state': 'rejected',
            'response_date': fields.Datetime.now(),
            'responsible_id': self.env.user.id,
        })
        return True

    def action_cancel(self):
        for request in self:
            if request.state in ('approved', 'rejected'):
                raise UserError(_('Approved/rejected requests cannot be cancelled.'))
        self.write({'state': 'cancelled'})
        return True

    def action_reset_draft(self):
        self.filtered(lambda r: r.state == 'cancelled').write({
            'state': 'draft',
            'response': False,
            'response_date': False,
        })
        return True
