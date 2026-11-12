# -*- coding: utf-8 -*-
{
    'name': 'School Management Library',
    'version': '17.0.1.1.0',
    'summary': 'School library catalog and student book borrow workflow',
    'category': 'Education',
    'author': 'Paessler GmbH',
    'license': 'LGPL-3',
    'depends': [
        'school_management',
        'mail',
    ],
    'data': [
        'security/school_library_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/ir_cron_data.xml',
        'views/school_library_book_views.xml',
        'views/school_library_copy_views.xml',
        'views/school_library_borrow_views.xml',
        'views/school_student_views.xml',
        'views/res_config_settings_views.xml',
        'views/school_library_menus.xml',
    ],
    'demo': [
        'demo/demo.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
