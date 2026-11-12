# -*- coding: utf-8 -*-
{
    'name': 'School Management Parent Portal',
    'version': '17.0.1.4.0',
    'summary': 'Parent portal for exams, results, attendance, clinic and parent requests',
    'category': 'Education',
    'author': 'Paessler GmbH',
    'license': 'LGPL-3',
    'depends': [
        'portal',
        'website',
        'school_management',
        'school_management_accounting',
        'school_management_clinic',
    ],
    'data': [
        'security/school_portal_security.xml',
        'security/ir.model.access.csv',
        'data/ir_config_parameter_data.xml',
        'views/res_config_settings_views.xml',
        'views/portal_templates.xml',
    ],
    'installable': True,
    'application': False,
}
