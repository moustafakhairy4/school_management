# -*- coding: utf-8 -*-
{
    'name': 'School Management Admission',
    'version': '17.0.2.10.0',
    'summary': 'Admission applications with responsible + students (One2many), fees, waitlist and refunds',
    'category': 'Education',
    'author': 'Paessler GmbH',
    'license': 'LGPL-3',
    'depends': [
        'school_management',
        'sale_management',
        'sale_subscription',
        'account',
        'portal',
    ],
    'data': [
        'security/school_admission_security.xml',
        'security/ir.model.access.csv',
        'data/product_data.xml',
        'data/subscription_plan_data.xml',
        'data/mail_template_data.xml',
        'views/school_admission_views.xml',
        'views/school_academic_year_views.xml',
        'views/sale_order_views.xml',
        'views/school_admission_menus.xml',
    ],
    'demo': [
        'demo/demo.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
