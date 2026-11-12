# -*- coding: utf-8 -*-
{
    'name': 'School Management Legal Affairs',
    'version': '17.0.1.1.0',
    'summary': 'Legal / disciplinary cases for students and teachers',
    'category': 'Education',
    'author': 'Paessler GmbH',
    'license': 'LGPL-3',
    'depends': [
        'school_management',
        'mail',
    ],
    'data': [
        'security/school_legal_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/school_legal_case_type_data.xml',
        'views/school_legal_case_type_views.xml',
        'views/school_legal_case_views.xml',
        'views/school_student_views.xml',
        'views/school_teacher_views.xml',
        'views/school_legal_menus.xml',
    ],
    'demo': [
        'demo/demo.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
