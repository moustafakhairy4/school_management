# -*- coding: utf-8 -*-


def post_init_hook(env):
    """Seed enrollment history for students that already sit in a class."""
    students = env['school.student'].sudo().search([('class_id', '!=', False)])
    students._sync_current_enrollment()
