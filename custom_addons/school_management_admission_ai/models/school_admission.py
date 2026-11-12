# -*- coding: utf-8 -*-

from odoo import models


class SchoolAdmission(models.Model):
    _inherit = 'school.admission'

    def action_open_ai_import_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Import Students (AI)',
            'res_model': 'school.admission.ai.import.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_admission_id': self.id,
            },
        }
