# -*- coding: utf-8 -*-

import secrets

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolBusRoute(models.Model):
    _inherit = 'school.bus.route'

    service = fields.Selection(
        [
            ('both', 'Morning & Afternoon'),
            ('morning', 'Morning Pickup Only'),
            ('afternoon', 'Afternoon Drop-off Only'),
        ],
        default='both',
        required=True,
    )
    attendant_id = fields.Many2one(
        'hr.employee',
        string='Bus Attendant',
        help='Staff member riding the bus who checks students in and out.',
    )
    driver_employee_id = fields.Many2one(
        'hr.employee',
        string='Driver (Employee)',
        help='Employee record of the driver, used to give the driver access to the run screen.',
    )
    run_weekdays = fields.Char(
        default='0,1,2,3,4',
        help='Comma-separated weekdays (0 = Monday) on which runs are generated automatically.',
    )
    tracking_token = fields.Char(
        copy=False,
        groups='school_management.group_school_manager',
        help='Secret used by the GPS tracker of this bus to post its position.',
    )
    trip_ids = fields.One2many('school.bus.trip', 'route_id', string='Runs')
    last_latitude = fields.Float(digits=(10, 7), readonly=True)
    last_longitude = fields.Float(digits=(10, 7), readonly=True)
    last_position_at = fields.Datetime(readonly=True)

    @api.constrains('capacity', 'vehicle_id')
    def _check_vehicle_seats(self):
        for route in self:
            seats = route.vehicle_id.seats
            if seats and route.capacity > seats:
                raise ValidationError(
                    _('Route "%(route)s" capacity (%(capacity)s) exceeds the %(seats)s seats of %(vehicle)s.',
                      route=route.name, capacity=route.capacity, seats=seats,
                      vehicle=route.vehicle_id.display_name)
                )

    @api.constrains('run_weekdays')
    def _check_run_weekdays(self):
        for route in self:
            try:
                days = route._get_run_weekdays()
            except ValueError:
                days = None
            if days is None or any(day not in range(7) for day in days):
                raise ValidationError(_('Run weekdays must be numbers between 0 (Monday) and 6 (Sunday).'))

    def _get_run_weekdays(self):
        self.ensure_one()
        return [int(day) for day in (self.run_weekdays or '').split(',') if day.strip()]

    def _get_directions(self):
        self.ensure_one()
        return ['morning', 'afternoon'] if self.service == 'both' else [self.service]

    def action_generate_tracking_token(self):
        for route in self:
            route.tracking_token = secrets.token_urlsafe(24)
        return True

    def action_view_trips(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Bus Runs'),
            'res_model': 'school.bus.trip',
            'view_mode': 'tree,form,kanban',
            'domain': [('route_id', '=', self.id)],
            'context': {'default_route_id': self.id},
        }

    def action_generate_today_trips(self):
        self.env['school.bus.trip']._generate_for_routes(self, fields.Date.context_today(self))
        return self.action_view_trips()


class SchoolBusStop(models.Model):
    _inherit = 'school.bus.stop'

    latitude = fields.Float(digits=(10, 7))
    longitude = fields.Float(digits=(10, 7))
