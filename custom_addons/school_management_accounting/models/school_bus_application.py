# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolBusApplication(models.Model):
    _name = 'school.bus.application'
    _description = 'School Bus Application'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(
        required=True,
        copy=False,
        default=lambda self: _('New'),
        tracking=True,
    )
    student_id = fields.Many2one(
        'school.student',
        required=True,
        ondelete='cascade',
        tracking=True,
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
    route_id = fields.Many2one(
        'school.bus.route',
        required=True,
        ondelete='restrict',
        tracking=True,
        domain="[('school_id', '=', school_id), ('active', '=', True)]",
    )
    stop_id = fields.Many2one(
        'school.bus.stop',
        string='Preferred Stop',
        domain="[('route_id', '=', route_id)]",
    )
    vehicle_id = fields.Many2one(
        related='route_id.vehicle_id',
        store=True,
        readonly=True,
    )
    fee_structure_id = fields.Many2one(
        related='route_id.fee_structure_id',
        store=True,
        readonly=True,
    )
    fee_amount = fields.Monetary(
        related='route_id.fee_amount',
        readonly=True,
    )
    currency_id = fields.Many2one(
        related='route_id.currency_id',
        readonly=True,
    )
    fee_id = fields.Many2one(
        'school.fee',
        string='Bus Fee',
        copy=False,
        readonly=True,
    )
    application_date = fields.Date(
        default=fields.Date.context_today,
        required=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('submitted', 'Submitted'),
            ('approved', 'Approved'),
            ('rejected', 'Rejected'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )
    notes = fields.Text()

    _sql_constraints = [
        (
            'student_route_uniq',
            'unique(student_id, route_id)',
            'This student already applied for this bus route.',
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = (
                    self.env['ir.sequence'].next_by_code('school.bus.application')
                    or _('New')
                )
        return super().create(vals_list)

    @api.onchange('route_id')
    def _onchange_route_id(self):
        if self.stop_id and self.stop_id.route_id != self.route_id:
            self.stop_id = False

    @api.constrains('student_id', 'route_id')
    def _check_same_school(self):
        for application in self:
            if (
                application.student_id.school_id
                and application.route_id.school_id
                and application.student_id.school_id != application.route_id.school_id
            ):
                raise ValidationError(
                    _('Student and bus route must belong to the same school.')
                )

    def action_submit(self):
        for application in self:
            if application.state != 'draft':
                raise UserError(_('Only draft applications can be submitted.'))
            if application.route_id.seats_available <= 0:
                raise UserError(
                    _('Bus route "%s" has no available seats.')
                    % application.route_id.name
                )
        self.write({'state': 'submitted'})
        return True

    def action_approve(self):
        """Approve application and create the related bus fee."""
        for application in self:
            if application.state != 'submitted':
                raise UserError(_('Only submitted applications can be approved.'))
            if application.route_id.seats_available <= 0:
                raise UserError(
                    _('Bus route "%s" has no available seats.')
                    % application.route_id.name
                )
            if application.fee_id:
                raise UserError(_('A bus fee already exists for this application.'))

            fee = self.env['school.fee'].create({
                'student_id': application.student_id.id,
                'fee_structure_id': application.fee_structure_id.id,
                'amount_total': application.fee_amount,
                'payment_term_id': application.fee_structure_id.payment_term_id.id,
                'bus_application_id': application.id,
                'bus_route_id': application.route_id.id,
                'notes': _('Generated from bus application %s') % application.name,
            })
            fee.action_create_sale_order()
            application.write({
                'fee_id': fee.id,
                'state': 'approved',
            })
            application.message_post(
                body=_('Application approved. Bus fee %s and sales order created.')
                % fee.name
            )
        return True

    def action_reject(self):
        for application in self:
            if application.state not in ('draft', 'submitted'):
                raise UserError(_('Only draft/submitted applications can be rejected.'))
        self.write({'state': 'rejected'})
        return True

    def action_cancel(self):
        for application in self:
            if application.state == 'approved' and application.fee_id:
                if application.fee_id.amount_paid > 0:
                    raise UserError(
                        _('Cannot cancel an approved application with paid bus fees.')
                    )
                application.fee_id.action_cancel()
        self.write({'state': 'cancelled'})
        return True

    def action_reset_draft(self):
        self.filtered(lambda a: a.state in ('rejected', 'cancelled')).write({
            'state': 'draft',
        })
        return True

    def action_view_fee(self):
        self.ensure_one()
        if not self.fee_id:
            raise UserError(_('No bus fee linked to this application.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Bus Fee'),
            'res_model': 'school.fee',
            'res_id': self.fee_id.id,
            'view_mode': 'form',
        }
