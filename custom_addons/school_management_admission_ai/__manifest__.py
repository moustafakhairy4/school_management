# -*- coding: utf-8 -*-
{
    'name': 'School Management Admission AI',
    'version': '17.0.1.0.3',
    'summary': 'Import admission student lines from documents via local Ollama',
    'category': 'Education',
    'author': 'Paessler GmbH',
    'license': 'LGPL-3',
    'depends': [
        'school_management_admission',
    ],
    'data': [
        'security/ir.model.access.csv',
        'wizard/admission_ai_import_views.xml',
        'views/school_admission_views.xml',
        'views/res_config_settings_views.xml',
    ],
    'external_dependencies': {
        'python': ['pypdf', 'PIL', 'pytesseract'],
        'bin': ['tesseract'],
    },
    'pre_init_hook': 'pre_init_hook',
    'installable': True,
    'application': False,
}
