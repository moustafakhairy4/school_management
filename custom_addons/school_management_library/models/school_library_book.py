# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SchoolLibraryBook(models.Model):
    _name = 'school.library.book'
    _description = 'Library Book'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name, id'
    _check_company_auto = True

    name = fields.Char(string='Title', required=True, tracking=True, index=True)
    isbn = fields.Char(string='ISBN', index=True)
    author = fields.Char(tracking=True)
    publisher = fields.Char()
    published_year = fields.Char(string='Published Year')
    category = fields.Char(string='Category / Subject')
    language = fields.Char()
    description = fields.Text()
    active = fields.Boolean(default=True)
    school_id = fields.Many2one(
        'school.school',
        required=True,
        tracking=True,
        check_company=True,
        default=lambda self: self._default_school_id(),
        domain="[('company_id', '=', company_id)]",
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    copy_ids = fields.One2many(
        'school.library.copy',
        'book_id',
        string='Copies',
    )
    copy_count = fields.Integer(compute='_compute_copy_stats', store=True)
    available_count = fields.Integer(
        string='Available Copies',
        compute='_compute_copy_stats',
        store=True,
    )
    borrowed_count = fields.Integer(compute='_compute_copy_stats', store=True)

    @api.constrains('isbn', 'school_id')
    def _check_isbn_unique(self):
        for book in self.filtered('isbn'):
            duplicate = self.search([
                ('school_id', '=', book.school_id.id),
                ('isbn', '=', book.isbn),
                ('id', '!=', book.id),
            ], limit=1)
            if duplicate:
                raise ValidationError(
                    'ISBN must be unique per school when set.'
                )

    @api.model
    def _default_school_id(self):
        return (
            self.env.context.get('school_id')
            or self.env.context.get('default_school_id')
            or (self.env.user.school_id.id if self.env.user.school_id else False)
        )

    @api.depends('copy_ids.state')
    def _compute_copy_stats(self):
        for book in self:
            copies = book.copy_ids
            book.copy_count = len(copies)
            book.available_count = len(copies.filtered(lambda c: c.state == 'available'))
            book.borrowed_count = len(copies.filtered(lambda c: c.state == 'borrowed'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('school_id') and not vals.get('company_id'):
                school = self.env['school.school'].browse(vals['school_id'])
                if school.company_id:
                    vals['company_id'] = school.company_id.id
        return super().create(vals_list)

    @api.onchange('school_id')
    def _onchange_school_id(self):
        if self.school_id:
            self.company_id = self.school_id.company_id

    def action_view_copies(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Copies',
            'res_model': 'school.library.copy',
            'view_mode': 'tree,form',
            'domain': [('book_id', '=', self.id)],
            'context': {
                'default_book_id': self.id,
                'default_school_id': self.school_id.id,
            },
        }

    def action_view_borrows(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Borrows',
            'res_model': 'school.library.borrow',
            'view_mode': 'tree,form',
            'domain': [('book_id', '=', self.id)],
            'context': {
                'default_book_id': self.id,
                'default_school_id': self.school_id.id,
            },
        }
