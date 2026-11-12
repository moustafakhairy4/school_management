# -*- coding: utf-8 -*-

from odoo import api, fields, models


class SchoolStudent(models.Model):
    _inherit = 'school.student'

    library_borrow_ids = fields.One2many(
        'school.library.borrow',
        'student_id',
        string='Library Borrows',
    )
    library_borrow_count = fields.Integer(
        compute='_compute_library_borrow_count',
    )
    library_active_borrow_count = fields.Integer(
        compute='_compute_library_borrow_count',
    )

    @api.depends('library_borrow_ids.state')
    def _compute_library_borrow_count(self):
        for student in self:
            borrows = student.library_borrow_ids
            student.library_borrow_count = len(borrows)
            student.library_active_borrow_count = len(borrows.filtered(
                lambda b: b.state in ('borrowed', 'overdue')
            ))

    def action_view_library_borrows(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Library Borrows',
            'res_model': 'school.library.borrow',
            'view_mode': 'tree,form',
            'domain': [('student_id', '=', self.id)],
            'context': {
                'default_student_id': self.id,
                'default_school_id': self.school_id.id,
            },
        }
