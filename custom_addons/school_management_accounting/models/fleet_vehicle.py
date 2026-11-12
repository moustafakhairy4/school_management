# -*- coding: utf-8 -*-

from odoo import fields, models


class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    school_bus_route_ids = fields.One2many(
        'school.bus.route',
        'vehicle_id',
        string='School Bus Routes',
    )
    school_bus_route_count = fields.Integer(compute='_compute_school_bus_route_count')

    def _compute_school_bus_route_count(self):
        for vehicle in self:
            vehicle.school_bus_route_count = len(vehicle.school_bus_route_ids)

    def action_view_school_bus_routes(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'School Bus Routes',
            'res_model': 'school.bus.route',
            'view_mode': 'tree,form',
            'domain': [('vehicle_id', '=', self.id)],
            'context': {'default_vehicle_id': self.id},
        }
