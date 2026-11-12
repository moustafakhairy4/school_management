# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SchoolFeeBillingWizard(models.TransientModel):
    _name = 'school.fee.billing.wizard'
    _description = 'Bulk Fee Billing'
    _rec_name = 'school_id'

    school_id = fields.Many2one('school.school', required=True)
    grade_level_ids = fields.Many2many(
        'school.grade.level',
        string='Grades',
        domain="[('school_id', '=', school_id)]",
        help='Leave empty to bill every grade of the school.',
    )
    fee_structure_ids = fields.Many2many(
        'school.fee.structure',
        string='Fee Structures',
        required=True,
        domain="[('school_id', '=', school_id)]",
    )
    create_orders = fields.Boolean(default=True, help='Confirm a fee sales order for each fee.')
    create_invoices = fields.Boolean(help='Also post the customer invoices.')
    student_count = fields.Integer(compute='_compute_preview')
    fee_count = fields.Integer(compute='_compute_preview', string='Fees to Create')

    @api.onchange('school_id')
    def _onchange_school_id(self):
        self.grade_level_ids = False
        self.fee_structure_ids = False

    def _get_students(self):
        domain = [('school_id', '=', self.school_id.id), ('state', '=', 'enrolled')]
        if self.grade_level_ids:
            domain.append(('grade_level_id', 'in', self.grade_level_ids.ids))
        return self.env['school.student'].search(domain)

    def _get_pending_pairs(self):
        """(student, structure) pairs that have no active fee yet."""
        students = self._get_students()
        existing = {
            (fee.student_id.id, fee.fee_structure_id.id)
            for fee in self.env['school.fee'].search([
                ('student_id', 'in', students.ids),
                ('fee_structure_id', 'in', self.fee_structure_ids.ids),
                ('state', '!=', 'cancelled'),
            ])
        }
        pairs = []
        for structure in self.fee_structure_ids:
            for student in students:
                if structure.grade_level_id and student.grade_level_id != structure.grade_level_id:
                    continue
                if (student.id, structure.id) in existing:
                    continue
                pairs.append((student, structure))
        return pairs

    @api.depends('school_id', 'grade_level_ids', 'fee_structure_ids')
    def _compute_preview(self):
        for wizard in self:
            if not wizard.school_id:
                wizard.student_count = wizard.fee_count = 0
                continue
            pairs = wizard._get_pending_pairs()
            wizard.student_count = len({student.id for student, _structure in pairs})
            wizard.fee_count = len(pairs)

    def action_generate(self):
        self.ensure_one()
        pairs = self._get_pending_pairs()
        if not pairs:
            raise UserError(_('Every selected student already has these fees.'))
        fees = self.env['school.fee'].create([{
            'student_id': student.id,
            'fee_structure_id': structure.id,
            'amount_total': structure.amount_total,
        } for student, structure in pairs])
        if self.create_orders or self.create_invoices:
            fees.action_create_sale_order()
        if self.create_invoices:
            fees.action_create_invoice()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Generated Fees'),
            'res_model': 'school.fee',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', fees.ids)],
        }
