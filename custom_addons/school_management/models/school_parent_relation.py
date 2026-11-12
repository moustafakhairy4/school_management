# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SchoolParentRelation(models.Model):
    _name = 'school.parent.relation'
    _description = 'Student Responsible Relation'
    _rec_name = 'parent_id'
    _order = 'student_id, relation_type'
    _check_company_auto = True
    _rec_names_search = ['parent_id', 'student_id']

    student_id = fields.Many2one(
        'school.student',
        required=True,
        ondelete='cascade',
        check_company=True,
    )
    company_id = fields.Many2one(
        related='student_id.company_id',
        store=True,
        readonly=True,
        index=True,
    )
    parent_id = fields.Many2one(
        'res.partner',
        required=True,
        ondelete='restrict',
        string='Responsible',
    )
    relation_type = fields.Selection(
        [
            ('mother', 'Mother'),
            ('father', 'Father'),
            ('brother', 'Brother'),
            ('sister', 'Sister'),
            ('grandfather', 'Grandfather'),
            ('grandmother', 'Grandmother'),
            ('uncle', 'Uncle'),
            ('aunt', 'Aunt'),
            ('guardian', 'Guardian'),
            ('other', 'Other'),
        ],
        required=True,
        default='guardian',
        string='Relation',
    )
    is_fee_payer = fields.Boolean(
        string='Fee Payer',
        help='Receives fee orders and invoices for this student. '
             'Falls back to the first responsible when nobody is flagged.',
    )
    is_pickup_authorized = fields.Boolean(
        string='Authorized Pickup',
        default=True,
        help='Allowed to collect the student from school or the bus stop.',
    )
    is_emergency_contact = fields.Boolean(string='Emergency Contact', default=True)
    lives_with_student = fields.Boolean(default=True)
    custody_notes = fields.Char(help='Legal custody restrictions to respect at pickup.')
    email = fields.Char(related='parent_id.email', readonly=True)
    phone = fields.Char(related='parent_id.phone', readonly=True)
    school_id = fields.Many2one(
        related='student_id.school_id',
        store=True,
        readonly=True,
    )

    _sql_constraints = [
        (
            'student_parent_uniq',
            'unique(student_id, parent_id)',
            'This responsible is already linked to the student.',
        ),
    ]

    @api.depends('parent_id', 'student_id')
    def _compute_display_name(self):
        for relation in self:
            relation.display_name = '%s → %s' % (
                relation.parent_id.name or '', relation.student_id.name or ''
            )

    @api.constrains('is_fee_payer', 'student_id')
    def _check_single_fee_payer(self):
        for relation in self.filtered('is_fee_payer'):
            payers = relation.student_id.parent_relation_ids.filtered('is_fee_payer')
            if len(payers) > 1:
                raise ValidationError('Only one responsible can be the fee payer of a student.')

    @api.constrains('parent_id', 'student_id')
    def _check_parent_not_student_partner(self):
        for relation in self:
            if relation.parent_id and relation.student_id.partner_id == relation.parent_id:
                raise ValidationError('A student cannot be their own responsible.')
