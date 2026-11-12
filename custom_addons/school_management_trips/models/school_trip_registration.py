# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolTripRegistration(models.Model):
    _name = 'school.trip.registration'
    _description = 'School Trip Registration'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'
    _check_company_auto = True

    name = fields.Char(
        required=True,
        copy=False,
        default=lambda self: _('New'),
        tracking=True,
    )
    trip_id = fields.Many2one(
        'school.trip',
        required=True,
        ondelete='cascade',
        tracking=True,
        check_company=True,
    )
    school_id = fields.Many2one(
        related='trip_id.school_id',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related='trip_id.company_id',
        store=True,
        readonly=True,
        index=True,
    )
    student_id = fields.Many2one(
        'school.student',
        required=True,
        tracking=True,
        check_company=True,
        domain="[('class_id', 'in', trip_class_ids), ('state', '=', 'enrolled')]",
    )
    trip_class_ids = fields.Many2many(
        related='trip_id.class_ids',
        readonly=True,
    )
    class_id = fields.Many2one(
        related='student_id.class_id',
        store=True,
        readonly=True,
    )
    parent_id = fields.Many2one(
        'res.partner',
        string='Parent',
        required=True,
        tracking=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('approved', 'Approved / Signed'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )
    signed_on = fields.Datetime(readonly=True, copy=False)
    consent_accepted = fields.Boolean(string='Consent Accepted', copy=False)
    sale_order_id = fields.Many2one(
        'sale.order',
        string='Trip Order',
        copy=False,
        readonly=True,
    )
    is_free = fields.Boolean(related='trip_id.is_free', readonly=True)
    fee_amount = fields.Monetary(related='trip_id.fee_amount', readonly=True)
    currency_id = fields.Many2one(related='trip_id.currency_id', readonly=True)
    notes = fields.Text()

    _sql_constraints = [
        (
            'trip_student_uniq',
            'unique(trip_id, student_id)',
            'This student is already registered for this trip.',
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('school.trip.registration') or _('New')
        return super().create(vals_list)

    @api.constrains('student_id', 'trip_id')
    def _check_student_class(self):
        for reg in self:
            if reg.student_id.class_id not in reg.trip_id.class_ids:
                raise ValidationError(
                    _('Student "%s" is not in a class assigned to this trip.')
                    % reg.student_id.display_name
                )

    @api.constrains('parent_id', 'student_id')
    def _check_parent_link(self):
        for reg in self:
            parents = reg.student_id.parent_relation_ids.mapped('parent_id')
            if reg.parent_id not in parents:
                raise ValidationError(
                    _('Parent "%s" is not linked to student "%s".')
                    % (reg.parent_id.display_name, reg.student_id.display_name)
                )

    def action_approve(self):
        """Parent signs/approves; create sales order when trip is paid."""
        for reg in self:
            if reg.state != 'draft':
                raise UserError(_('Only draft registrations can be approved.'))
            if not reg.trip_id.is_registration_open():
                raise UserError(_('Registration is closed for trip "%s".') % reg.trip_id.name)
            if not reg.consent_accepted:
                raise UserError(_('Please accept the trip consent / terms before approving.'))
            if not reg.is_free and not reg.sale_order_id:
                reg._create_trip_sale_order()
            reg.write({
                'state': 'approved',
                'signed_on': fields.Datetime.now(),
            })
            reg.message_post(body=_('Parent approved / signed the trip registration.'))
        return True

    def action_cancel(self):
        for reg in self:
            if reg.sale_order_id and reg.sale_order_id.state not in ('cancel', 'draft'):
                raise UserError(
                    _('Cancel or reverse the trip sales order %s before cancelling this registration.')
                    % reg.sale_order_id.name
                )
        self.write({'state': 'cancelled'})
        return True

    def action_reset_draft(self):
        self.filtered(lambda r: r.state == 'cancelled').write({
            'state': 'draft',
            'signed_on': False,
            'consent_accepted': False,
        })
        return True

    def _create_trip_sale_order(self):
        self.ensure_one()
        trip = self.trip_id
        if trip.is_free:
            return self.env['sale.order']
        if not trip.product_id:
            raise UserError(_('Trip fee product is missing on "%s".') % trip.name)
        SaleOrder = self.env['sale.order']
        order_vals = {
            'partner_id': self.parent_id.id,
            'partner_invoice_id': self.parent_id.id,
            'school_trip_registration_id': self.id,
            'require_payment': True,
            'order_line': [(0, 0, {
                'product_id': trip.product_id.id,
                'product_uom_qty': 1,
                'price_unit': trip.fee_amount,
                'name': _('Trip fee - %s - %s') % (trip.name, self.student_id.name),
            })],
        }
        order_vals.update(SaleOrder._school_sale_order_extra_vals(self.parent_id))
        order = SaleOrder.create(order_vals)
        order.with_context(skip_order_confirmation_mail=True).action_confirm()
        self.sale_order_id = order.id
        self.message_post(
            body=_('Trip sales order %s created for parent %s.')
            % (order.name, self.parent_id.display_name)
        )
        self._send_trip_payment_link()
        return order

    def _school_payment_links_enabled(self):
        return self.env['ir.config_parameter'].sudo().get_param(
            'school.send_payment_links', 'True'
        ) == 'True'

    def _send_trip_payment_link(self, force=False):
        template = self.env.ref(
            'school_management_trips.mail_template_trip_payment_link',
            raise_if_not_found=False,
        )
        for reg in self:
            order = reg.sale_order_id
            if not order or not order.partner_id.email:
                continue
            if not force and not reg._school_payment_links_enabled():
                continue
            if not template:
                continue
            order._portal_ensure_token()
            template.send_mail(order.id, force_send=False)
            reg.message_post(
                body=_('Trip fee payment link emailed to %s.')
                % order.partner_id.display_name
            )
        return True

    def action_send_payment_link(self):
        self.ensure_one()
        if not self.sale_order_id:
            raise UserError(_('No sales order linked.'))
        self._send_trip_payment_link(force=True)
        return True

    def action_view_sale_order(self):
        self.ensure_one()
        if not self.sale_order_id:
            raise UserError(_('No sales order linked.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Trip Order'),
            'res_model': 'sale.order',
            'res_id': self.sale_order_id.id,
            'view_mode': 'form',
        }
