# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolTrip(models.Model):
    _name = 'school.trip'
    _description = 'School Trip'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc, id desc'
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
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
    class_ids = fields.Many2many(
        'school.class',
        'school_trip_class_rel',
        'trip_id',
        'class_id',
        string='Classes',
        required=True,
        domain="[('school_id', '=', school_id)]",
    )
    date_start = fields.Datetime(required=True, tracking=True)
    date_end = fields.Datetime(tracking=True)
    registration_deadline = fields.Datetime(
        string='Registration Deadline',
        tracking=True,
    )
    destination = fields.Char(tracking=True)
    description = fields.Html()
    consent_text = fields.Html(
        string='Consent / Terms',
        help='Shown to parents when they approve the trip for their child.',
    )
    is_free = fields.Boolean(string='Free Trip', default=False, tracking=True)
    fee_amount = fields.Monetary(tracking=True)
    currency_id = fields.Many2one(
        'res.currency',
        default=lambda self: self.env.company.currency_id,
        required=True,
    )
    product_id = fields.Many2one(
        'product.product',
        string='Trip Fee Product',
        domain="[('is_school_trip_fee', '=', True)]",
    )
    max_seats = fields.Integer(
        string='Max Seats',
        help='Leave 0 for unlimited.',
    )
    registration_ids = fields.One2many(
        'school.trip.registration',
        'trip_id',
        string='Registrations',
    )
    registration_count = fields.Integer(compute='_compute_registration_stats')
    approved_count = fields.Integer(compute='_compute_registration_stats')
    seats_available = fields.Integer(compute='_compute_registration_stats')
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('published', 'Published'),
            ('closed', 'Closed'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )

    @api.depends('registration_ids.state', 'max_seats')
    def _compute_registration_stats(self):
        for trip in self:
            regs = trip.registration_ids
            trip.registration_count = len(regs)
            approved = regs.filtered(lambda r: r.state == 'approved')
            trip.approved_count = len(approved)
            if trip.max_seats > 0:
                trip.seats_available = max(trip.max_seats - len(approved), 0)
            else:
                trip.seats_available = -1  # unlimited

    @api.onchange('is_free')
    def _onchange_is_free(self):
        if self.is_free:
            self.fee_amount = 0.0

    @api.onchange('school_id')
    def _onchange_school_id(self):
        self.class_ids = self.class_ids.filtered(lambda c: c.school_id == self.school_id)

    @api.constrains('fee_amount', 'is_free', 'product_id')
    def _check_fee(self):
        for trip in self:
            if not trip.is_free:
                if trip.fee_amount <= 0:
                    raise ValidationError(_('Paid trips must have a fee greater than zero.'))
                if not trip.product_id:
                    raise ValidationError(_('Paid trips require a trip fee product.'))

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for trip in self:
            if trip.date_end and trip.date_end < trip.date_start:
                raise ValidationError(_('Trip end must be after start.'))

    @api.constrains('class_ids', 'school_id')
    def _check_classes(self):
        for trip in self:
            if not trip.class_ids:
                raise ValidationError(_('Select at least one class for the trip.'))
            wrong = trip.class_ids.filtered(lambda c: c.school_id != trip.school_id)
            if wrong:
                raise ValidationError(_('All classes must belong to the trip school.'))

    def action_publish(self):
        for trip in self:
            if trip.state != 'draft':
                raise UserError(_('Only draft trips can be published.'))
            if not trip.class_ids:
                raise UserError(_('Select classes before publishing.'))
            if not trip.is_free and (not trip.product_id or trip.fee_amount <= 0):
                raise UserError(_('Configure trip fee product and amount before publishing.'))
        self.write({'state': 'published'})
        return True

    def action_close(self):
        self.filtered(lambda t: t.state == 'published').write({'state': 'closed'})
        return True

    def action_cancel(self):
        self.write({'state': 'cancelled'})
        return True

    def action_reset_draft(self):
        self.filtered(lambda t: t.state in ('cancelled', 'closed')).write({'state': 'draft'})
        return True

    def action_view_registrations(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Registrations'),
            'res_model': 'school.trip.registration',
            'view_mode': 'tree,form',
            'domain': [('trip_id', '=', self.id)],
            'context': {
                'default_trip_id': self.id,
            },
        }

    def action_notify_parents(self):
        """Open bulk event wizard prefilled for this trip's classes."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Notify Parents'),
            'res_model': 'school.parent.event.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_school_id': self.school_id.id,
                'default_class_ids': [(6, 0, self.class_ids.ids)],
                'default_subject': _('School Trip: %s') % self.name,
                'default_body': _(
                    '<p>Dear parents,</p>'
                    '<p>A school trip <strong>%s</strong> has been published.</p>'
                    '<p>Destination: %s</p>'
                    '<p>Please log in to the parent portal to review and approve for your child.</p>'
                ) % (self.name, self.destination or '-'),
                'default_trip_id': self.id,
            },
        }

    def get_eligible_students(self):
        self.ensure_one()
        return self.env['school.student'].search([
            ('class_id', 'in', self.class_ids.ids),
            ('state', '=', 'enrolled'),
        ])

    def is_registration_open(self):
        self.ensure_one()
        if self.state != 'published':
            return False
        if self.registration_deadline and fields.Datetime.now() > self.registration_deadline:
            return False
        if self.max_seats > 0 and self.seats_available <= 0:
            return False
        return True
