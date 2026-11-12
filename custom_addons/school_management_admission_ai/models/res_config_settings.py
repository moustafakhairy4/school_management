# -*- coding: utf-8 -*-

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    school_admission_ai_ollama_url = fields.Char(
        string='Ollama URL',
        config_parameter='school_management_admission_ai.ollama_url',
        default='http://127.0.0.1:11434',
    )
    school_admission_ai_ollama_model = fields.Char(
        string='Ollama Model',
        config_parameter='school_management_admission_ai.ollama_model',
        default='llama3.2',
    )
    school_admission_ai_ollama_vision_model = fields.Char(
        string='Ollama Vision Model',
        config_parameter='school_management_admission_ai.ollama_vision_model',
        default='minicpm-v',
        help='Used for screenshots/images. Prefer minicpm-v for birth certificates.',
    )
