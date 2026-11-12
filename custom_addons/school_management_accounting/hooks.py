# -*- coding: utf-8 -*-


def post_init_hook(env):
    env['school.demo.loader'].sudo().load_accounting_demo()
