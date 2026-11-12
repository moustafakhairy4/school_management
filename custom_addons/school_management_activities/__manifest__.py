# -*- coding: utf-8 -*-
{
    'name': 'School Activities & Sports',
    'version': '17.0.1.0.0',
    'summary': 'Sports teams, clubs, after-school programs and camps: registration with '
               'waitlist, fees, sessions and attendance, competitions and achievements',
    'category': 'Education',
    'author': 'Paessler GmbH',
    'license': 'LGPL-3',
    'depends': [
        'school_management',
        'sale_management',
        'portal',
        'website',
        'hr',
        'mail',
    ],
    'data': [
        'security/school_activities_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/school_activity_category_data.xml',
        'data/mail_template_data.xml',
        'views/school_activity_views.xml',
        'views/school_activity_registration_views.xml',
        'views/school_activity_session_views.xml',
        'views/school_activity_event_views.xml',
        'views/school_student_views.xml',
        'views/school_activities_menus.xml',
        'views/portal_templates.xml',
    ],
    'installable': True,
    'application': False,
}
