# -*- coding: utf-8 -*-


def post_init_hook(env):
    env['school.admission'].sudo()._cleanup_inverted_parent_contacts()
    env['school.demo.loader'].sudo().load_admission_demo()
