# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

WEEKDAYS = [
    ('0', 'Monday'),
    ('1', 'Tuesday'),
    ('2', 'Wednesday'),
    ('3', 'Thursday'),
    ('4', 'Friday'),
    ('5', 'Saturday'),
    ('6', 'Sunday'),
]


class SchoolActivityCategory(models.Model):
    _name = 'school.activity.category'
    _description = 'Activity Category'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    kind = fields.Selection(
        [
            ('sport', 'Sport'),
            ('club', 'Club'),
            ('arts', 'Arts & Music'),
            ('academic', 'Academic / STEM'),
            ('after_school', 'After-school Care'),
            ('camp', 'Camp'),
        ],
        required=True,
        default='sport',
    )
    color = fields.Integer()


class SchoolActivity(models.Model):
    _name = 'school.activity'
    _description = 'School Activity / Team / Club'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc, name'
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    category_id = fields.Many2one('school.activity.category', required=True)
    kind = fields.Selection(related='category_id.kind', store=True, readonly=True)
    school_id = fields.Many2one('school.school', required=True, check_company=True)
    company_id = fields.Many2one(related='school_id.company_id', store=True, readonly=True, index=True)
    academic_year_id = fields.Many2one(
        'school.academic.year',
        domain="[('school_id', '=', school_id)]",
    )
    description = fields.Html()
    coach_ids = fields.Many2many('hr.employee', string='Coaches / Supervisors')
    location = fields.Char(help='Default venue, e.g. Main Field, Gym, Music Room.')
    date_start = fields.Date(string='Season Start', required=True, default=fields.Date.context_today)
    date_end = fields.Date(string='Season End', required=True)
    registration_deadline = fields.Date()
    grade_level_ids = fields.Many2many(
        'school.grade.level',
        string='Eligible Grades',
        domain="[('school_id', '=', school_id)]",
        help='Leave empty to open the activity to every grade.',
    )
    gender = fields.Selection(
        [('any', 'Mixed'), ('male', 'Boys'), ('female', 'Girls')],
        default='any',
        required=True,
    )
    capacity = fields.Integer(default=20, help='0 means unlimited.')
    schedule_ids = fields.One2many('school.activity.schedule', 'activity_id', string='Weekly Schedule')
    is_free = fields.Boolean(default=False)
    product_id = fields.Many2one(
        'product.product',
        string='Fee Product',
        domain="[('sale_ok', '=', True)]",
    )
    fee_amount = fields.Monetary(string='Fee')
    currency_id = fields.Many2one(
        'res.currency',
        default=lambda self: self.env.company.currency_id,
        required=True,
    )
    requires_medical_clearance = fields.Boolean(
        help='A medical clearance must be recorded before the registration can be confirmed.',
    )
    consent_text = fields.Html(string='Parent Consent / Terms')
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('open', 'Registration Open'),
            ('running', 'Registration Closed'),
            ('done', 'Finished'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )
    registration_ids = fields.One2many('school.activity.registration', 'activity_id', string='Registrations')
    session_ids = fields.One2many('school.activity.session', 'activity_id', string='Sessions')
    event_ids = fields.One2many('school.activity.event', 'activity_id', string='Competitions & Events')
    confirmed_count = fields.Integer(compute='_compute_counts')
    waitlist_count = fields.Integer(compute='_compute_counts')
    seats_available = fields.Integer(compute='_compute_counts')
    session_count = fields.Integer(compute='_compute_counts')

    @api.depends('registration_ids.state', 'capacity', 'session_ids')
    def _compute_counts(self):
        for activity in self:
            states = activity.registration_ids.mapped('state')
            activity.confirmed_count = states.count('confirmed')
            activity.waitlist_count = states.count('waitlisted')
            activity.seats_available = (
                max(activity.capacity - activity.confirmed_count, 0) if activity.capacity else -1
            )
            activity.session_count = len(activity.session_ids)

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for activity in self:
            if activity.date_end < activity.date_start:
                raise ValidationError(_('Season end must be after season start.'))

    @api.constrains('is_free', 'product_id', 'fee_amount')
    def _check_fee(self):
        for activity in self:
            if not activity.is_free and (not activity.product_id or activity.fee_amount <= 0):
                raise ValidationError(
                    _('Paid activity "%s" needs a fee product and a positive fee.') % activity.name
                )

    @api.constrains('capacity')
    def _check_capacity(self):
        for activity in self:
            if activity.capacity < 0:
                raise ValidationError(_('Capacity cannot be negative.'))

    def has_free_seat(self):
        self.ensure_one()
        return not self.capacity or self.confirmed_count < self.capacity

    def is_registration_open(self):
        self.ensure_one()
        today = fields.Date.context_today(self)
        return self.state == 'open' and (
            not self.registration_deadline or today <= self.registration_deadline
        )

    def check_student_eligibility(self, student):
        """Return an error message, or False when the student may join."""
        self.ensure_one()
        if student.school_id != self.school_id:
            return _('%s is not a student of %s.') % (student.name, self.school_id.name)
        if student.state != 'enrolled':
            return _('%s is not currently enrolled.') % student.name
        if self.grade_level_ids and student.grade_level_id not in self.grade_level_ids:
            return _('%s is not in an eligible grade for %s.') % (student.name, self.name)
        if self.gender != 'any' and student.gender and student.gender != self.gender:
            return _('%s is reserved for %s.') % (
                self.name, dict(self._fields['gender'].selection)[self.gender].lower()
            )
        return False

    def action_open(self):
        self.write({'state': 'open'})
        return True

    def action_close_registration(self):
        self.write({'state': 'running'})
        return True

    def action_done(self):
        self.write({'state': 'done'})
        return True

    def action_cancel(self):
        for activity in self:
            paid = activity.registration_ids.filtered(
                lambda r: r.sale_order_id and r.sale_order_id.invoice_ids.filtered(
                    lambda m: m.payment_state in ('paid', 'in_payment', 'partial')
                )
            )
            if paid:
                raise UserError(
                    _('Refund the paid registrations before cancelling "%s".') % activity.name
                )
            activity.session_ids.filtered(lambda s: s.state == 'planned').write({'state': 'cancelled'})
        self.write({'state': 'cancelled'})
        return True

    def action_reset_draft(self):
        self.write({'state': 'draft'})
        return True

    def action_generate_sessions(self):
        """Create one session per weekly slot between season start and end."""
        Session = self.env['school.activity.session']
        for activity in self:
            if not activity.schedule_ids:
                raise UserError(_('Define the weekly schedule of "%s" first.') % activity.name)
            existing = {(s.date, s.hour_from) for s in activity.session_ids}
            vals = []
            day = activity.date_start
            while day <= activity.date_end:
                for slot in activity.schedule_ids.filtered(lambda s: int(s.weekday) == day.weekday()):
                    if (day, slot.hour_from) in existing:
                        continue
                    vals.append({
                        'activity_id': activity.id,
                        'date': day,
                        'hour_from': slot.hour_from,
                        'hour_to': slot.hour_to,
                        'location': slot.location or activity.location,
                    })
                day += timedelta(days=1)
            Session.create(vals)
        return True

    def _action_view(self, model, name):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': name,
            'res_model': model,
            'view_mode': 'tree,form',
            'domain': [('activity_id', '=', self.id)],
            'context': {'default_activity_id': self.id},
        }

    def action_view_registrations(self):
        return self._action_view('school.activity.registration', _('Registrations'))

    def action_view_sessions(self):
        action = self._action_view('school.activity.session', _('Sessions'))
        action['view_mode'] = 'calendar,tree,form'
        return action

    def action_view_events(self):
        return self._action_view('school.activity.event', _('Competitions & Events'))


class SchoolActivitySchedule(models.Model):
    _name = 'school.activity.schedule'
    _description = 'Activity Weekly Slot'
    _rec_name = 'activity_id'
    _order = 'weekday, hour_from'

    activity_id = fields.Many2one('school.activity', required=True, ondelete='cascade')
    weekday = fields.Selection(WEEKDAYS, required=True, default='0')
    hour_from = fields.Float(required=True, default=15.0)
    hour_to = fields.Float(required=True, default=16.5)
    location = fields.Char()

    @api.constrains('weekday', 'hour_from', 'hour_to', 'location', 'activity_id')
    def _check_slot(self):
        for slot in self:
            if slot.hour_to <= slot.hour_from:
                raise ValidationError(_('Slot end time must be after its start time.'))
            location = slot.location or slot.activity_id.location
            if not location:
                continue
            activity = slot.activity_id
            candidates = self.search([
                ('id', '!=', slot.id),
                ('weekday', '=', slot.weekday),
                ('hour_from', '<', slot.hour_to),
                ('hour_to', '>', slot.hour_from),
                ('activity_id.school_id', '=', activity.school_id.id),
                ('activity_id.state', 'not in', ('done', 'cancelled')),
                ('activity_id.date_start', '<=', activity.date_end),
                ('activity_id.date_end', '>=', activity.date_start),
            ])
            clash = candidates.filtered(
                lambda s: (s.location or s.activity_id.location or '').lower() == location.lower()
            )[:1]
            if clash:
                raise ValidationError(
                    _('%(location)s is already booked by "%(activity)s" on %(day)s at that time.',
                      location=location, activity=clash.activity_id.name,
                      day=dict(WEEKDAYS)[slot.weekday])
                )
