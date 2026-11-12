# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolBusTrip(models.Model):
    _name = 'school.bus.trip'
    _description = 'School Bus Run'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, direction, route_id'
    _check_company_auto = True

    name = fields.Char(required=True, copy=False, default=lambda self: _('New'))
    route_id = fields.Many2one('school.bus.route', required=True, ondelete='cascade', check_company=True)
    school_id = fields.Many2one(related='route_id.school_id', store=True, readonly=True)
    company_id = fields.Many2one(related='route_id.company_id', store=True, readonly=True, index=True)
    vehicle_id = fields.Many2one(related='route_id.vehicle_id', store=True, readonly=True)
    date = fields.Date(required=True, default=fields.Date.context_today, tracking=True)
    direction = fields.Selection(
        [
            ('morning', 'Morning Pickup'),
            ('afternoon', 'Afternoon Drop-off'),
        ],
        required=True,
        default='morning',
    )
    driver_employee_id = fields.Many2one('hr.employee', string='Driver')
    attendant_id = fields.Many2one('hr.employee', string='Attendant')
    state = fields.Selection(
        [
            ('planned', 'Planned'),
            ('in_progress', 'On the Road'),
            ('done', 'Completed'),
            ('cancelled', 'Cancelled'),
        ],
        default='planned',
        required=True,
        tracking=True,
    )
    started_at = fields.Datetime(readonly=True)
    finished_at = fields.Datetime(readonly=True)
    line_ids = fields.One2many('school.bus.trip.line', 'trip_id', string='Students')
    expected_count = fields.Integer(compute='_compute_counts', store=True)
    onboard_count = fields.Integer(compute='_compute_counts', store=True)
    absent_count = fields.Integer(compute='_compute_counts', store=True)
    pending_count = fields.Integer(compute='_compute_counts', store=True)
    incident_notes = fields.Text()
    last_latitude = fields.Float(digits=(10, 7), readonly=True)
    last_longitude = fields.Float(digits=(10, 7), readonly=True)
    last_position_at = fields.Datetime(readonly=True)

    _sql_constraints = [
        (
            'route_date_direction_uniq',
            'unique(route_id, date, direction)',
            'There is already a run for this route, date and direction.',
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('school.bus.trip') or _('New')
        trips = super().create(vals_list)
        for trip in trips:
            trip.driver_employee_id = trip.driver_employee_id or trip.route_id.driver_employee_id
            trip.attendant_id = trip.attendant_id or trip.route_id.attendant_id
            trip._load_students()
        return trips

    @api.depends('line_ids.status')
    def _compute_counts(self):
        for trip in self:
            statuses = trip.line_ids.mapped('status')
            trip.expected_count = len(statuses)
            trip.onboard_count = statuses.count('boarded')
            trip.absent_count = statuses.count('absent')
            trip.pending_count = statuses.count('expected')

    def _load_students(self):
        Line = self.env['school.bus.trip.line']
        for trip in self:
            applications = self.env['school.bus.application'].search([
                ('route_id', '=', trip.route_id.id),
                ('state', '=', 'approved'),
                ('student_id.state', '=', 'enrolled'),
            ])
            existing = trip.line_ids.mapped('student_id')
            vals = []
            for application in applications:
                if application.student_id in existing or not application._uses_direction(trip.direction):
                    continue
                stop = application._stop_for_direction(trip.direction)
                vals.append({
                    'trip_id': trip.id,
                    'student_id': application.student_id.id,
                    'stop_id': stop.id,
                    'application_id': application.id,
                })
            Line.create(vals)

    @api.model
    def _generate_for_routes(self, routes, date):
        existing = self.search([('route_id', 'in', routes.ids), ('date', '=', date)])
        done = {(t.route_id.id, t.direction) for t in existing}
        vals = []
        for route in routes.filtered('active'):
            for direction in route._get_directions():
                if (route.id, direction) not in done:
                    vals.append({'route_id': route.id, 'date': date, 'direction': direction})
        return self.create(vals)

    @api.model
    def _cron_generate_daily_trips(self):
        today = fields.Date.context_today(self)
        routes = self.env['school.bus.route'].search([]).filtered(
            lambda r: today.weekday() in r._get_run_weekdays()
        )
        self._generate_for_routes(routes, today)

    def action_reload_students(self):
        self.filtered(lambda t: t.state == 'planned')._load_students()
        return True

    def action_start(self):
        for trip in self:
            if trip.state != 'planned':
                raise UserError(_('Only planned runs can be started.'))
        self.write({'state': 'in_progress', 'started_at': fields.Datetime.now()})
        return True

    def action_finish(self):
        for trip in self:
            if trip.state != 'in_progress':
                raise UserError(_('Only runs on the road can be completed.'))
            onboard = trip.line_ids.filtered(lambda l: l.status == 'boarded')
            if trip.direction == 'afternoon' and onboard:
                raise UserError(
                    _('These students are still on the bus: %s')
                    % ', '.join(onboard.mapped('student_id.name'))
                )
            missing = trip.line_ids.filtered(lambda l: l.status == 'expected')
            missing.write({'status': 'absent'})
            missing._notify_parents()
        self.write({'state': 'done', 'finished_at': fields.Datetime.now()})
        return True

    def action_cancel(self):
        self.write({'state': 'cancelled'})
        return True

    def update_position(self, latitude, longitude):
        now = fields.Datetime.now()
        self.write({'last_latitude': latitude, 'last_longitude': longitude, 'last_position_at': now})
        self.mapped('route_id').write({
            'last_latitude': latitude,
            'last_longitude': longitude,
            'last_position_at': now,
        })


class SchoolBusTripLine(models.Model):
    _name = 'school.bus.trip.line'
    _description = 'Bus Run Student'
    _rec_name = 'student_id'
    _order = 'stop_sequence, student_id'

    trip_id = fields.Many2one('school.bus.trip', required=True, ondelete='cascade')
    direction = fields.Selection(related='trip_id.direction', store=True, readonly=True)
    date = fields.Date(related='trip_id.date', store=True, readonly=True)
    route_id = fields.Many2one(related='trip_id.route_id', store=True, readonly=True)
    school_id = fields.Many2one(related='trip_id.school_id', store=True, readonly=True)
    company_id = fields.Many2one(related='trip_id.company_id', store=True, readonly=True)
    student_id = fields.Many2one('school.student', required=True, ondelete='cascade')
    application_id = fields.Many2one('school.bus.application', ondelete='set null')
    stop_id = fields.Many2one('school.bus.stop')
    stop_sequence = fields.Integer(related='stop_id.sequence', store=True)
    status = fields.Selection(
        [
            ('expected', 'Expected'),
            ('boarded', 'On Board'),
            ('dropped', 'Dropped Off'),
            ('absent', 'Absent / No-show'),
        ],
        default='expected',
        required=True,
    )
    boarded_at = fields.Datetime(readonly=True)
    dropped_at = fields.Datetime(readonly=True)
    handed_to_id = fields.Many2one(
        'res.partner',
        string='Handed To',
        help='Responsible who collected the student at the drop-off stop.',
    )
    parents_notified = fields.Boolean(readonly=True)
    note = fields.Char()

    _sql_constraints = [
        (
            'trip_student_uniq',
            'unique(trip_id, student_id)',
            'A student can appear only once on a bus run.',
        ),
    ]

    @api.constrains('handed_to_id', 'student_id')
    def _check_authorized_pickup(self):
        for line in self.filtered('handed_to_id'):
            if line.handed_to_id not in line.student_id.get_authorized_pickup_partners():
                raise ValidationError(
                    _('%(person)s is not authorized to collect %(student)s.',
                      person=line.handed_to_id.name, student=line.student_id.name)
                )

    def _check_trip_running(self):
        for line in self:
            if line.trip_id.state != 'in_progress':
                raise UserError(_('Start the run before checking students in or out.'))

    def action_board(self):
        self._check_trip_running()
        self.write({'status': 'boarded', 'boarded_at': fields.Datetime.now()})
        self._notify_parents()
        return True

    def action_drop(self):
        self._check_trip_running()
        for line in self:
            if line.status != 'boarded':
                raise UserError(_('%s is not on the bus.') % line.student_id.name)
        self.write({'status': 'dropped', 'dropped_at': fields.Datetime.now()})
        self._notify_parents()
        return True

    def action_absent(self):
        self._check_trip_running()
        self.filtered(lambda l: l.status == 'expected').write({'status': 'absent'})
        self._notify_parents()
        return True

    def _notify_parents(self):
        template = self.env.ref(
            'school_management_transport.mail_template_bus_status',
            raise_if_not_found=False,
        )
        if not template:
            return
        for line in self:
            if line.student_id.get_parents_with_email():
                template.send_mail(line.id)
                line.parents_notified = True
