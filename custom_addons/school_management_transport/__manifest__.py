# -*- coding: utf-8 -*-
{
    'name': 'School Transport',
    'version': '17.0.1.0.0',
    'summary': 'Daily bus runs, boarding / drop-off check-in, parent alerts, '
               'authorized pickup checks and GPS position updates',
    'category': 'Education',
    'author': 'Paessler GmbH',
    'license': 'LGPL-3',
    'depends': [
        'school_management_accounting',
        'hr',
        'mail',
    ],
    'data': [
        'security/school_transport_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/mail_template_data.xml',
        'data/ir_cron_data.xml',
        'views/school_bus_route_views.xml',
        'views/school_bus_application_views.xml',
        'views/school_bus_trip_views.xml',
        'views/school_transport_menus.xml',
    ],
    'installable': True,
    'application': False,
}
