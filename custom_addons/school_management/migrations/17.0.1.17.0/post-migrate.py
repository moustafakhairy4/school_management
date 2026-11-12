# -*- coding: utf-8 -*-


def migrate(cr, version):
    """Seed default grade levels on schools that still have none."""
    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    GradeLevel = env['school.grade.level'].sudo()
    for school in env['school.school'].sudo().search([]):
        GradeLevel._create_default_grades_for_school(school)
