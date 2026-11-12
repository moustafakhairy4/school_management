# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolActivityRegistration(models.Model):
    _name = 'school.activity.registration'
    _description = 'Activity Registration'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'
    _check_company_auto = True

    name = fields.Char(required=True, copy=False, default=lambda self: _('New'))
    activity_id = fields.Many2one('school.activity', required=True, ondelete='cascade', check_company=True, tracking=True)
    school_id = fields.Many2one(related='activity_id.school_id', store=True, readonly=True)
    company_id = fields.Many2one(related='activity_id.company_id', store=True, readonly=True, index=True)
    student_id = fields.Many2one('school.student', required=True, check_company=True, tracking=True)
    class_id = fields.Many2one(related='student_id.class_id', store=True, readonly=True)
    parent_id = fields.Many2one(
        'res.partner',
        string='Registered By',
        help='Responsible who registered the student and receives the fee order.',
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('confirmed', 'Confirmed'),
            ('waitlisted', 'Waitlisted'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )
    consent_accepted = fields.Boolean(copy=False)
    consent_date = fields.Datetime(readonly=True, copy=False)
    medical_clearance = fields.Boolean(
        copy=False,
        tracking=True,
        help='Fitness / medical clearance received (required by some sports).',
    )
    medical_notes = fields.Char()
    waitlist_date = fields.Datetime(readonly=True, copy=False)
    sale_order_id = fields.Many2one('sale.order', string='Fee Order', readonly=True, copy=False)
    is_free = fields.Boolean(related='activity_id.is_free')
    fee_amount = fields.Monetary(related='activity_id.fee_amount')
    currency_id = fields.Many2one(related='activity_id.currency_id')
    attendance_rate = fields.Float(compute='_compute_attendance_rate', string='Attendance %')

    _sql_constraints = [
        (
            'activity_student_uniq',
            'unique(activity_id, student_id)',
            'This student is already registered for this activity.',
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = (
                    self.env['ir.sequence'].next_by_code('school.activity.registration') or _('New')
                )
        return super().create(vals_list)

    def _compute_attendance_rate(self):
        Attendance = self.env['school.activity.attendance']
        for registration in self:
            records = Attendance.search([
                ('registration_id', '=', registration.id),
                ('session_id.state', '=', 'done'),
            ])
            present = len(records.filtered(lambda a: a.status in ('present', 'late')))
            registration.attendance_rate = present / len(records) * 100.0 if records else 0.0

    @api.constrains('student_id', 'activity_id')
    def _check_eligibility(self):
        for registration in self:
            error = registration.activity_id.check_student_eligibility(registration.student_id)
            if error:
                raise ValidationError(error)

    @api.constrains('parent_id', 'student_id')
    def _check_parent_link(self):
        for registration in self.filtered('parent_id'):
            parents = registration.student_id.parent_relation_ids.mapped('parent_id')
            if registration.parent_id not in parents:
                raise ValidationError(
                    _('%(parent)s is not a responsible of %(student)s.',
                      parent=registration.parent_id.name, student=registration.student_id.name)
                )

    def action_confirm(self):
        """Confirm when a seat is free, otherwise put the student on the waitlist."""
        for registration in self:
            if registration.state not in ('draft', 'waitlisted'):
                raise UserError(_('Only draft or waitlisted registrations can be confirmed.'))
            activity = registration.activity_id
            if registration.state == 'draft' and not activity.is_registration_open():
                raise UserError(_('Registration for "%s" is closed.') % activity.name)
            if activity.consent_text and not registration.consent_accepted:
                raise UserError(_('The parent consent must be accepted first.'))
            if activity.requires_medical_clearance and not registration.medical_clearance:
                raise UserError(
                    _('%s needs a medical clearance before joining %s.')
                    % (registration.student_id.name, activity.name)
                )
            if registration.consent_accepted and not registration.consent_date:
                registration.consent_date = fields.Datetime.now()
            if not activity.has_free_seat():
                if registration.state != 'waitlisted':
                    registration.write({'state': 'waitlisted', 'waitlist_date': fields.Datetime.now()})
                    registration.message_post(body=_('Activity is full: student added to the waitlist.'))
                continue
            registration.state = 'confirmed'
            if not activity.is_free and not registration.sale_order_id:
                registration._create_fee_order()
            registration._notify_confirmed()
        return True

    def action_cancel(self):
        activities = self.filtered(lambda r: r.state == 'confirmed').mapped('activity_id')
        for registration in self:
            order = registration.sale_order_id
            if order and order.invoice_ids.filtered(
                lambda m: m.state == 'posted' and m.payment_state in ('paid', 'in_payment', 'partial')
            ):
                raise UserError(
                    _('Registration %s is paid: issue a refund before cancelling.') % registration.name
                )
            if order and order.state not in ('cancel',):
                order.with_context(disable_cancel_warning=True)._action_cancel()
        self.write({'state': 'cancelled'})
        activities._promote_waitlist()
        return True

    def action_reset_draft(self):
        self.filtered(lambda r: r.state == 'cancelled').write({
            'state': 'draft',
            'waitlist_date': False,
        })
        return True

    def _get_fee_partner(self):
        self.ensure_one()
        return self.parent_id or self.student_id.get_fee_payer()

    def _create_fee_order(self):
        self.ensure_one()
        activity = self.activity_id
        SaleOrder = self.env['sale.order']
        partner = self._get_fee_partner()
        order_vals = {
            'partner_id': partner.id,
            'partner_invoice_id': partner.id,
            'school_activity_registration_id': self.id,
            'client_order_ref': self.student_id.display_name,
            'require_payment': True,
            'order_line': [(0, 0, {
                'product_id': activity.product_id.id,
                'product_uom_qty': 1,
                'price_unit': activity.fee_amount,
                'name': _('%(activity)s - %(student)s', activity=activity.name, student=self.student_id.name),
            })],
        }
        if hasattr(type(SaleOrder), '_school_sale_order_extra_vals'):
            order_vals.update(SaleOrder._school_sale_order_extra_vals(partner))
        order = SaleOrder.create(order_vals)
        order.with_context(skip_order_confirmation_mail=True).action_confirm()
        self.sale_order_id = order
        self.message_post(body=_('Fee order %s created.') % order.name)
        return order

    def _notify_confirmed(self):
        template = self.env.ref(
            'school_management_activities.mail_template_activity_confirmed',
            raise_if_not_found=False,
        )
        for registration in self:
            if template and registration.student_id.get_parents_with_email():
                if registration.sale_order_id:
                    registration.sale_order_id._portal_ensure_token()
                template.send_mail(registration.id)

    def action_view_sale_order(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order',
            'res_id': self.sale_order_id.id,
            'view_mode': 'form',
        }


class SchoolActivity(models.Model):
    _inherit = 'school.activity'

    def _promote_waitlist(self):
        for activity in self:
            waiting = activity.registration_ids.filtered(lambda r: r.state == 'waitlisted').sorted(
                lambda r: (r.waitlist_date or fields.Datetime.now(), r.id)
            )
            for registration in waiting:
                if not activity.has_free_seat():
                    break
                registration.action_confirm()
                registration.message_post(body=_('A seat became free: registration confirmed from the waitlist.'))
