# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SchoolBusRoute(models.Model):
    _name = 'school.bus.route'
    _description = 'School Bus Route'
    _order = 'name'
    _check_company_auto = True

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    school_id = fields.Many2one(
        'school.school',
        required=True,
        ondelete='cascade',
        check_company=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    vehicle_id = fields.Many2one(
        'fleet.vehicle',
        required=True,
        ondelete='restrict',
        string='Bus Vehicle',
        help='Fleet vehicle assigned to this school bus route.',
    )
    driver_id = fields.Many2one(
        related='vehicle_id.driver_id',
        readonly=True,
        string='Driver',
    )
    fee_structure_id = fields.Many2one(
        'school.fee.structure',
        required=True,
        domain="[('school_id', '=', school_id), ('fee_type', '=', 'bus')]",
        string='Bus Fee Structure',
    )
    fee_amount = fields.Monetary(
        related='fee_structure_id.amount_total',
        readonly=True,
    )
    currency_id = fields.Many2one(
        related='fee_structure_id.currency_id',
        readonly=True,
    )
    capacity = fields.Integer(
        required=True,
        default=30,
        help='Maximum number of students on this route.',
    )
    active = fields.Boolean(default=True)
    stop_ids = fields.One2many('school.bus.stop', 'route_id', string='Stops')
    application_ids = fields.One2many(
        'school.bus.application',
        'route_id',
        string='Applications',
    )
    approved_application_ids = fields.One2many(
        'school.bus.application',
        'route_id',
        string='Approved Applications',
        domain=[('state', '=', 'approved')],
    )
    seats_taken = fields.Integer(compute='_compute_seats')
    seats_available = fields.Integer(compute='_compute_seats')

    _sql_constraints = [
        (
            'code_school_uniq',
            'unique(school_id, code)',
            'Bus route code must be unique per school.',
        ),
        (
            'capacity_positive',
            'CHECK(capacity > 0)',
            'Bus route capacity must be greater than zero.',
        ),
    ]

    @api.depends('application_ids.state', 'capacity')
    def _compute_seats(self):
        for route in self:
            taken = len(route.application_ids.filtered(lambda a: a.state == 'approved'))
            route.seats_taken = taken
            route.seats_available = route.capacity - taken

    @api.constrains('fee_structure_id')
    def _check_bus_fee_structure(self):
        for route in self:
            if route.fee_structure_id and route.fee_structure_id.fee_type != 'bus':
                raise ValidationError('Bus routes must use a fee structure of type Bus Fee.')

    @api.onchange('vehicle_id')
    def _onchange_vehicle_id(self):
        if self.vehicle_id and self.vehicle_id.seats:
            self.capacity = self.vehicle_id.seats


class SchoolBusStop(models.Model):
    _name = 'school.bus.stop'
    _description = 'School Bus Stop'
    _order = 'sequence, id'

    name = fields.Char(required=True, string='Stop Name')
    sequence = fields.Integer(default=10)
    route_id = fields.Many2one('school.bus.route', required=True, ondelete='cascade')
    pickup_time = fields.Float(string='Pickup Time', help='Pickup time as float hours (e.g. 7.5 = 07:30).')
    dropoff_time = fields.Float(string='Drop-off Time')
    address = fields.Char()
