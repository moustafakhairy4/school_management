# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolBusApplication(models.Model):
    _inherit = 'school.bus.application'

    stop_id = fields.Many2one(string='Pickup Stop')
    dropoff_stop_id = fields.Many2one(
        'school.bus.stop',
        string='Drop-off Stop',
        domain="[('route_id', '=', route_id)]",
        help='Leave empty to drop the student at the pickup stop.',
    )
    uses_morning = fields.Boolean(string='Morning Pickup', default=True)
    uses_afternoon = fields.Boolean(string='Afternoon Drop-off', default=True)

    @api.constrains('stop_id', 'dropoff_stop_id', 'route_id')
    def _check_stops_on_route(self):
        for application in self:
            for stop in (application.stop_id | application.dropoff_stop_id):
                if stop.route_id != application.route_id:
                    raise ValidationError(
                        _('Stop "%s" does not belong to route "%s".')
                        % (stop.name, application.route_id.name)
                    )

    @api.constrains('uses_morning', 'uses_afternoon')
    def _check_uses_a_direction(self):
        for application in self:
            if not (application.uses_morning or application.uses_afternoon):
                raise ValidationError(_('The student must use at least the morning or the afternoon run.'))

    def _stop_for_direction(self, direction):
        self.ensure_one()
        if direction == 'afternoon':
            return self.dropoff_stop_id or self.stop_id
        return self.stop_id

    def _uses_direction(self, direction):
        self.ensure_one()
        return self.uses_morning if direction == 'morning' else self.uses_afternoon
