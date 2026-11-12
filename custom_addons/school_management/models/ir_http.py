# -*- coding: utf-8 -*-

from odoo import models
from odoo.http import request


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        result = super().session_info()
        if request and request.session.uid:
            user = request.env.user
            domain = [
                ('company_id', 'in', user.company_ids.ids),
                ('active', '=', True),
            ]
            if user.school_ids:
                domain.append(('id', 'in', user.school_ids.ids))
            schools = request.env['school.school'].sudo().search(domain)
            allowed = {
                school.id: {
                    'id': school.id,
                    'name': school.name,
                    'code': school.code,
                    'company_id': school.company_id.id,
                }
                for school in schools
            }
            preferred = user.school_id.id if user.school_id and user.school_id.id in allowed else False
            if not preferred and allowed:
                # Prefer a school of the user's current company
                company_schools = [
                    sid for sid, data in allowed.items()
                    if data['company_id'] == user.company_id.id
                ]
                preferred = company_schools[0] if company_schools else next(iter(allowed))
            result['user_schools'] = {
                'current_school': preferred,
                'allowed_schools': allowed,
            }
        else:
            result['user_schools'] = {
                'current_school': False,
                'allowed_schools': {},
            }
        return result

    @classmethod
    def _post_logout(cls):
        super()._post_logout()
        request.future_response.set_cookie('school_id', max_age=0)
        request.future_response.set_cookie('sids', max_age=0)
