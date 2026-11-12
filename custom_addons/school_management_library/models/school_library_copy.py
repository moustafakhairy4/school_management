# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolLibraryCopy(models.Model):
    _name = 'school.library.copy'
    _description = 'Library Book Copy'
    _order = 'book_id, name, id'
    _check_company_auto = True

    name = fields.Char(
        string='Barcode / Code',
        required=True,
        copy=False,
        index=True,
        default=lambda self: _('New'),
    )
    book_id = fields.Many2one(
        'school.library.book',
        required=True,
        ondelete='cascade',
        index=True,
        check_company=True,
    )
    school_id = fields.Many2one(
        related='book_id.school_id',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related='book_id.company_id',
        store=True,
        readonly=True,
        index=True,
    )
    location = fields.Char(string='Shelf / Location')
    state = fields.Selection(
        [
            ('available', 'Available'),
            ('borrowed', 'Borrowed'),
            ('reserved', 'Reserved'),
            ('maintenance', 'Maintenance'),
            ('lost', 'Lost'),
        ],
        default='available',
        required=True,
        index=True,
    )
    notes = fields.Text()
    active = fields.Boolean(default=True)
    current_borrow_id = fields.Many2one(
        'school.library.borrow',
        string='Current Borrow',
        compute='_compute_current_borrow',
    )
    borrow_ids = fields.One2many(
        'school.library.borrow',
        'copy_id',
        string='Borrow History',
    )

    _sql_constraints = [
        (
            'barcode_school_uniq',
            'unique(school_id, name)',
            'Copy barcode/code must be unique per school.',
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'school.library.copy'
                ) or _('New')
        return super().create(vals_list)

    def _compute_current_borrow(self):
        Borrow = self.env['school.library.borrow']
        for copy in self:
            copy.current_borrow_id = Borrow.search([
                ('copy_id', '=', copy.id),
                ('state', 'in', ('borrowed', 'overdue')),
            ], limit=1)

    @api.constrains('state')
    def _check_single_active_borrow(self):
        for copy in self:
            if copy.state != 'borrowed':
                continue
            active = self.env['school.library.borrow'].search_count([
                ('copy_id', '=', copy.id),
                ('state', 'in', ('borrowed', 'overdue')),
            ])
            if active > 1:
                raise ValidationError(
                    _('Copy "%s" already has an active borrow.') % copy.display_name
                )

    def action_set_available(self):
        self.write({'state': 'available'})
        return True

    def action_set_maintenance(self):
        for copy in self:
            if copy.state == 'borrowed':
                raise ValidationError(
                    _('Return the book before marking copy "%s" as maintenance.')
                    % copy.display_name
                )
        self.write({'state': 'maintenance'})
        return True

    def action_set_lost(self):
        self.write({'state': 'lost'})
        return True
