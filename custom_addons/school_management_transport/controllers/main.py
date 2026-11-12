# -*- coding: utf-8 -*-

import hmac

from odoo import fields, http
from odoo.http import request


class SchoolTransportTracking(http.Controller):

    @http.route('/school/transport/position', type='json', auth='public', methods=['POST'], csrf=False)
    def post_position(self, route_code=None, token=None, latitude=None, longitude=None, **kwargs):
        """GPS tracker webhook: {"route_code", "token", "latitude", "longitude"}."""
        if not (route_code and token) or latitude is None or longitude is None:
            return {'ok': False, 'error': 'missing_parameters'}
        try:
            latitude, longitude = float(latitude), float(longitude)
        except (TypeError, ValueError):
            return {'ok': False, 'error': 'invalid_coordinates'}
        Route = request.env['school.bus.route'].sudo()
        route = Route.search([('code', '=', route_code), ('tracking_token', '!=', False)], limit=1)
        if not route or not hmac.compare_digest(route.tracking_token, token):
            return {'ok': False, 'error': 'unauthorized'}
        trip = request.env['school.bus.trip'].sudo().search([
            ('route_id', '=', route.id),
            ('date', '=', fields.Date.context_today(route)),
            ('state', '=', 'in_progress'),
        ], limit=1)
        if trip:
            trip.update_position(latitude, longitude)
        else:
            route.write({
                'last_latitude': latitude,
                'last_longitude': longitude,
                'last_position_at': fields.Datetime.now(),
            })
        return {'ok': True, 'trip': trip.name if trip else False}
