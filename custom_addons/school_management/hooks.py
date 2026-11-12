# -*- coding: utf-8 -*-


def post_init_hook(env):
    """Assign company on existing schools, seed grades, and load workflow demo."""
    schools = env['school.school'].sudo().search([('company_id', '=', False)])
    if schools:
        schools.write({'company_id': env.company.id})

    GradeLevel = env['school.grade.level'].sudo()
    for school in env['school.school'].sudo().search([]):
        GradeLevel._create_default_grades_for_school(school)

    # Idempotent sample data for all core workflows (years, students, parents, ops).
    env['school.demo.loader'].sudo().load_core_demo()
