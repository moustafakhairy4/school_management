# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolStudent(models.Model):
    _name = 'school.student'
    _description = 'Student'
    _rec_name = 'name'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'
    _inherits = {'res.partner': 'partner_id'}
    _check_company_auto = True
    _rec_names_search = ['name', 'student_code']

    partner_id = fields.Many2one(
        'res.partner',
        required=True,
        ondelete='cascade',
        string='Partner',
    )
    school_id = fields.Many2one(
        'school.school',
        required=True,
        ondelete='restrict',
        tracking=True,
        check_company=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    student_code = fields.Char(
        string='Student Sequence',
        required=True,
        tracking=True,
        index=True,
        copy=False,
        default=lambda self: _('New'),
    )
    active = fields.Boolean(default=True)
    birth_date = fields.Date()
    admission_date = fields.Date(default=fields.Date.context_today)
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('enrolled', 'Enrolled'),
            ('alumni', 'Alumni'),
            ('withdrawn', 'Withdrawn'),
        ],
        string='Status',
        default='enrolled',
        required=True,
        tracking=True,
    )
    grade_level_id = fields.Many2one(
        'school.grade.level',
        string='Grade Level',
        domain="[('school_id', '=', school_id)]",
        tracking=True,
    )
    class_id = fields.Many2one(
        'school.class',
        string='Class',
        domain="[('school_id', '=', school_id), ('grade_level_id', '=', grade_level_id)]",
        tracking=True,
    )
    grade_id = fields.Many2one(
        'school.grade.level',
        string='Grade',
        compute='_compute_latest_placement',
        store=True,
        index=True,
        help='Latest grade for this student (from current class / enrollment).',
    )
    latest_class_id = fields.Many2one(
        'school.class',
        string='Latest Class',
        compute='_compute_latest_placement',
        store=True,
        index=True,
        help='Latest class for this student (from current class / enrollment).',
    )
    stage = fields.Selection(
        related='grade_id.stage',
        string='Stage',
        store=True,
        index=True,
    )
    academic_year_id = fields.Many2one(
        related='latest_class_id.academic_year_id',
        store=True,
        readonly=True,
    )
    parent_relation_ids = fields.One2many(
        'school.parent.relation',
        'student_id',
        string='Responsibles',
    )
    exam_result_ids = fields.One2many(
        'school.exam.result',
        'student_id',
        string='Exam Results',
    )
    exam_result_count = fields.Integer(compute='_compute_exam_result_count')
    sibling_ids = fields.Many2many(
        'school.student',
        string='Siblings',
        compute='_compute_sibling_ids',
        help='Other students sharing at least one responsible with this student.',
    )
    sibling_count = fields.Integer(compute='_compute_sibling_ids')
    gender = fields.Selection(
        [('male', 'Male'), ('female', 'Female')],
        tracking=True,
    )
    nationality_id = fields.Many2one('res.country', string='Nationality')
    national_id = fields.Char(string='National ID / Passport')
    blood_group = fields.Selection(
        [
            ('a+', 'A+'), ('a-', 'A-'), ('b+', 'B+'), ('b-', 'B-'),
            ('ab+', 'AB+'), ('ab-', 'AB-'), ('o+', 'O+'), ('o-', 'O-'),
        ],
    )
    special_needs = fields.Text(string='Special Needs / Learning Support')

    _sql_constraints = [
        (
            'student_code_school_uniq',
            'unique(school_id, student_code)',
            'Student code must be unique per school.',
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('student_code') or vals['student_code'] == _('New'):
                vals['student_code'] = (
                    self.env['ir.sequence'].next_by_code('school.student') or _('New')
                )
        return super().create(vals_list)

    @api.depends('class_id', 'class_id.grade_level_id', 'grade_level_id')
    def _compute_latest_placement(self):
        """Default: current class/grade. Academics overrides using enrollment history."""
        for student in self:
            student.latest_class_id = student.class_id
            student.grade_id = (
                student.class_id.grade_level_id
                or student.grade_level_id
            )

    @api.onchange('class_id')
    def _onchange_class_id(self):
        if self.class_id:
            self.grade_level_id = self.class_id.grade_level_id

    @api.depends('parent_relation_ids.parent_id')
    def _compute_sibling_ids(self):
        Relation = self.env['school.parent.relation']
        for student in self:
            parents = student.parent_relation_ids.mapped('parent_id')
            siblings = self.browse()
            if parents and student.id:
                siblings = Relation.search([
                    ('parent_id', 'in', parents.ids),
                    ('student_id', '!=', student.id),
                ]).mapped('student_id')
            student.sibling_ids = siblings
            student.sibling_count = len(siblings)

    @api.depends('exam_result_ids')
    def _compute_exam_result_count(self):
        for student in self:
            student.exam_result_count = len(student.exam_result_ids)

    def action_view_siblings(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Siblings'),
            'res_model': 'school.student',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.sibling_ids.ids)],
        }

    def action_view_exam_results(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Exam Results'),
            'res_model': 'school.exam.result',
            'view_mode': 'tree,form',
            'domain': [('student_id', '=', self.id)],
            'context': {
                'default_student_id': self.id,
                'default_school_id': self.school_id.id,
            },
        }

    @api.constrains('class_id', 'school_id', 'grade_level_id')
    def _check_class_consistency(self):
        for student in self:
            if student.class_id and student.class_id.school_id != student.school_id:
                raise ValidationError('Class must belong to the student school.')
            if (
                student.class_id
                and student.grade_level_id
                and student.class_id.grade_level_id != student.grade_level_id
            ):
                raise ValidationError('Class grade level must match the student grade level.')

    @api.constrains('class_id')
    def _check_class_capacity(self):
        for student in self:
            school_class = student.class_id
            if school_class and len(school_class.student_ids) > school_class.max_students:
                raise ValidationError(
                    'Class "%s" is full (capacity: %s).'
                    % (school_class.name, school_class.max_students)
                )

    def get_parents_with_email(self):
        self.ensure_one()
        return self.parent_relation_ids.mapped('parent_id').filtered('email')

    def get_fee_payer(self):
        """Return the parent/guardian who should receive fee invoices."""
        self.ensure_one()
        payers = self.parent_relation_ids.filtered('is_fee_payer').mapped('parent_id')
        parents = self.parent_relation_ids.mapped('parent_id')
        return payers[:1] or parents[:1] or self.partner_id

    def get_authorized_pickup_partners(self):
        self.ensure_one()
        return self.parent_relation_ids.filtered('is_pickup_authorized').mapped('parent_id')

    def get_emergency_contacts(self):
        self.ensure_one()
        relations = self.parent_relation_ids
        return (relations.filtered('is_emergency_contact') or relations).mapped('parent_id')

    def action_enroll(self):
        self.write({'state': 'enrolled'})
        return True

    def action_set_alumni(self):
        self.write({'state': 'alumni'})
        return True

    def action_withdraw(self):
        classes = self.mapped('class_id')
        self.write({'state': 'withdrawn', 'class_id': False})
        # Freeing a seat may allow waitlisted admissions to enroll.
        if 'school.admission' in self.env and classes:
            waitlisted = self.env['school.admission'].search([
                ('student_line_ids.class_id', 'in', classes.ids),
                ('student_line_ids.is_waitlisted', '=', True),
                ('state', '=', 'waitlisted'),
            ])
            if waitlisted:
                waitlisted.action_enroll_from_waitlist()
        return True
