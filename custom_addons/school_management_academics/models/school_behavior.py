# -*- coding: utf-8 -*-

from odoo import _, api, fields, models


class SchoolBehaviorCategory(models.Model):
    _name = 'school.behavior.category'
    _description = 'Behavior Category'
    _order = 'note_type, name'

    name = fields.Char(required=True, translate=True)
    note_type = fields.Selection(
        [('positive', 'Positive'), ('negative', 'Negative')],
        required=True,
        default='positive',
    )
    default_points = fields.Integer(default=1)
    active = fields.Boolean(default=True)


class SchoolBehaviorNote(models.Model):
    _name = 'school.behavior.note'
    _description = 'Student Behavior Note'
    _rec_name = 'student_id'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'
    _check_company_auto = True

    student_id = fields.Many2one('school.student', required=True, ondelete='cascade', check_company=True)
    school_id = fields.Many2one(related='student_id.school_id', store=True, readonly=True)
    company_id = fields.Many2one(related='student_id.company_id', store=True, readonly=True, index=True)
    class_id = fields.Many2one(related='student_id.class_id', store=True, readonly=True)
    academic_year_id = fields.Many2one(
        'school.academic.year',
        compute='_compute_academic_year_id',
        store=True,
        readonly=False,
    )
    date = fields.Date(default=fields.Date.context_today, required=True)
    category_id = fields.Many2one('school.behavior.category', required=True)
    note_type = fields.Selection(related='category_id.note_type', store=True, readonly=True)
    points = fields.Integer(
        compute='_compute_points',
        store=True,
        readonly=False,
        help='Positive notes add points, negative notes subtract them.',
    )
    teacher_id = fields.Many2one('school.teacher', domain="[('school_id', '=', school_id)]")
    description = fields.Text()
    notify_parents = fields.Boolean(default=True)
    parents_notified = fields.Boolean(readonly=True, copy=False)

    @api.depends('student_id')
    def _compute_academic_year_id(self):
        for note in self:
            note.academic_year_id = note.academic_year_id or note.student_id.academic_year_id

    @api.depends('category_id')
    def _compute_points(self):
        for note in self:
            points = abs(note.category_id.default_points or 0)
            note.points = -points if note.category_id.note_type == 'negative' else points

    @api.model_create_multi
    def create(self, vals_list):
        notes = super().create(vals_list)
        notes.filtered('notify_parents')._notify_parents()
        return notes

    def _notify_parents(self):
        template = self.env.ref(
            'school_management_academics.mail_template_behavior_note',
            raise_if_not_found=False,
        )
        if not template:
            return
        for note in self:
            if note.student_id.get_parents_with_email():
                template.send_mail(note.id)
                note.parents_notified = True

    def action_escalate_to_case(self):
        """Open a legal / disciplinary case when the legal module is installed."""
        self.ensure_one()
        if 'school.legal.case' not in self.env:
            return False
        return {
            'type': 'ir.actions.act_window',
            'name': _('Disciplinary Case'),
            'res_model': 'school.legal.case',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_party_type': 'student',
                'default_school_id': self.school_id.id,
                'default_student_id': self.student_id.id,
                'default_summary': self.description or self.category_id.name,
            },
        }
