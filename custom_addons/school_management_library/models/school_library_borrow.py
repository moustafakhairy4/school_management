# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolLibraryBorrow(models.Model):
    _name = 'school.library.borrow'
    _description = 'Library Borrow'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'borrow_date desc, id desc'
    _check_company_auto = True

    name = fields.Char(
        required=True,
        copy=False,
        default=lambda self: _('New'),
        tracking=True,
    )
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
    student_id = fields.Many2one(
        'school.student',
        required=True,
        tracking=True,
        check_company=True,
        domain="[('school_id', '=', school_id), ('state', '=', 'enrolled')]",
    )
    book_id = fields.Many2one(
        'school.library.book',
        required=True,
        tracking=True,
        check_company=True,
        domain="[('school_id', '=', school_id)]",
    )
    copy_id = fields.Many2one(
        'school.library.copy',
        required=True,
        tracking=True,
        check_company=True,
        domain="[('book_id', '=', book_id), ('state', '=', 'available')]",
    )
    borrow_date = fields.Date(
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    due_date = fields.Date(required=True, tracking=True)
    return_date = fields.Date(copy=False, tracking=True)
    librarian_id = fields.Many2one(
        'res.users',
        string='Librarian',
        default=lambda self: self.env.user,
        tracking=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('borrowed', 'Borrowed'),
            ('overdue', 'Overdue'),
            ('returned', 'Returned'),
            ('lost', 'Lost'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        required=True,
        tracking=True,
        index=True,
    )
    notes = fields.Text()
    days_overdue = fields.Integer(compute='_compute_days_overdue')
    is_overdue = fields.Boolean(compute='_compute_days_overdue')
    fine_amount = fields.Float(
        copy=False,
        tracking=True,
        help='Late-return or lost-book fine, set when the borrow is closed.',
    )
    fine_state = fields.Selection(
        [('none', 'No Fine'), ('due', 'Due'), ('paid', 'Paid'), ('waived', 'Waived')],
        default='none',
        required=True,
        copy=False,
        tracking=True,
    )

    @api.model
    def _default_school_id(self):
        return (
            self.env.context.get('school_id')
            or self.env.context.get('default_school_id')
            or (self.env.user.school_id.id if self.env.user.school_id else False)
        )

    @api.model
    def _default_borrow_days(self):
        days = int(self.env['ir.config_parameter'].sudo().get_param(
            'school_management_library.borrow_days', '14'
        ))
        return max(days, 1)

    def _compute_days_overdue(self):
        today = fields.Date.context_today(self)
        for borrow in self:
            if (
                borrow.state in ('borrowed', 'overdue')
                and borrow.due_date
                and borrow.due_date < today
            ):
                borrow.days_overdue = (today - borrow.due_date).days
                borrow.is_overdue = True
            else:
                borrow.days_overdue = 0
                borrow.is_overdue = False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'school.library.borrow'
                ) or _('New')
            if not vals.get('school_id'):
                school_id = self._default_school_id()
                if school_id:
                    vals['school_id'] = school_id
            if not vals.get('due_date'):
                borrow_date = fields.Date.to_date(
                    vals.get('borrow_date') or fields.Date.context_today(self)
                )
                vals['due_date'] = borrow_date + timedelta(days=self._default_borrow_days())
            if vals.get('school_id') and not vals.get('company_id'):
                school = self.env['school.school'].browse(vals['school_id'])
                if school.company_id:
                    vals['company_id'] = school.company_id.id
        return super().create(vals_list)

    @api.onchange('borrow_date')
    def _onchange_borrow_date(self):
        if self.borrow_date:
            self.due_date = self.borrow_date + timedelta(days=self._default_borrow_days())

    @api.onchange('school_id')
    def _onchange_school_id(self):
        if self.school_id:
            self.company_id = self.school_id.company_id
        if self.student_id and self.student_id.school_id != self.school_id:
            self.student_id = False
        if self.book_id and self.book_id.school_id != self.school_id:
            self.book_id = False
            self.copy_id = False

    @api.onchange('book_id')
    def _onchange_book_id(self):
        if self.copy_id and self.copy_id.book_id != self.book_id:
            self.copy_id = False
        if self.book_id and not self.copy_id:
            available = self.book_id.copy_ids.filtered(lambda c: c.state == 'available')[:1]
            self.copy_id = available

    @api.onchange('copy_id')
    def _onchange_copy_id(self):
        if self.copy_id:
            self.book_id = self.copy_id.book_id

    @api.constrains('student_id', 'school_id', 'book_id', 'copy_id')
    def _check_school_consistency(self):
        for borrow in self:
            if borrow.student_id.school_id != borrow.school_id:
                raise ValidationError(_('Student must belong to the selected school.'))
            if borrow.book_id.school_id != borrow.school_id:
                raise ValidationError(_('Book must belong to the selected school.'))
            if borrow.copy_id.book_id != borrow.book_id:
                raise ValidationError(_('Copy must belong to the selected book.'))

    def action_confirm_borrow(self):
        for borrow in self:
            if borrow.state != 'draft':
                raise UserError(_('Only draft borrows can be confirmed.'))
            if borrow.copy_id.state != 'available':
                raise UserError(
                    _('Copy "%s" is not available.') % borrow.copy_id.display_name
                )
            active = self.search_count([
                ('student_id', '=', borrow.student_id.id),
                ('state', 'in', ('borrowed', 'overdue')),
                ('id', '!=', borrow.id),
            ])
            max_active = int(self.env['ir.config_parameter'].sudo().get_param(
                'school_management_library.max_active_borrows', '5'
            ))
            if max_active and active >= max_active:
                raise UserError(
                    _('Student "%(student)s" already has %(count)s active borrow(s). '
                      'Limit is %(max)s.')
                    % {
                        'student': borrow.student_id.display_name,
                        'count': active,
                        'max': max_active,
                    }
                )
            borrow.copy_id.state = 'borrowed'
            borrow.write({
                'state': 'borrowed',
                'borrow_date': borrow.borrow_date or fields.Date.context_today(borrow),
            })
            borrow.message_post(
                body=_('Book "%(book)s" (copy %(copy)s) borrowed by %(student)s.')
                % {
                    'book': borrow.book_id.display_name,
                    'copy': borrow.copy_id.display_name,
                    'student': borrow.student_id.display_name,
                }
            )
        return True

    def action_return(self):
        for borrow in self:
            if borrow.state not in ('borrowed', 'overdue', 'lost'):
                raise UserError(_('Only borrowed/overdue/lost books can be returned.'))
            today = fields.Date.context_today(borrow)
            late_days = (today - borrow.due_date).days if borrow.due_date and borrow.due_date < today else 0
            vals = {'state': 'returned', 'return_date': today}
            fine = late_days * borrow._get_fine_param('fine_per_day')
            if borrow.state == 'lost':
                vals.update(fine_amount=0.0, fine_state='none')
            if fine > 0:
                vals.update(fine_amount=fine, fine_state='due')
            borrow.write(vals)
            if borrow.copy_id.state in ('borrowed', 'lost'):
                borrow.copy_id.state = 'available'
            borrow.message_post(body=_('Book returned on %s.') % today)
        return True

    def action_mark_lost(self):
        for borrow in self:
            if borrow.state not in ('borrowed', 'overdue', 'draft'):
                raise UserError(_('Only active borrows can be marked as lost.'))
            vals = {'state': 'lost'}
            lost_fee = borrow._get_fine_param('lost_book_fee')
            if lost_fee > 0:
                vals.update(fine_amount=lost_fee, fine_state='due')
            borrow.write(vals)
            borrow.copy_id.state = 'lost'
            borrow.message_post(body=_('Book copy marked as lost.'))
        return True

    def _get_fine_param(self, key):
        value = self.env['ir.config_parameter'].sudo().get_param(
            'school_management_library.%s' % key, '0'
        )
        try:
            return max(float(value), 0.0)
        except ValueError:
            return 0.0

    def action_mark_fine_paid(self):
        self.filtered(lambda b: b.fine_state == 'due').write({'fine_state': 'paid'})
        return True

    def action_waive_fine(self):
        self.filtered(lambda b: b.fine_state == 'due').write({'fine_state': 'waived'})
        return True

    def action_cancel(self):
        for borrow in self:
            if borrow.state not in ('draft', 'borrowed', 'overdue'):
                raise UserError(_('This borrow cannot be cancelled.'))
            if borrow.state in ('borrowed', 'overdue') and borrow.copy_id.state == 'borrowed':
                borrow.copy_id.state = 'available'
            borrow.state = 'cancelled'
        return True

    def action_reset_draft(self):
        self.filtered(lambda b: b.state == 'cancelled').write({'state': 'draft'})
        return True

    @api.model
    def _cron_mark_overdue(self):
        today = fields.Date.context_today(self)
        overdue = self.search([
            ('state', '=', 'borrowed'),
            ('due_date', '<', today),
        ])
        overdue.write({'state': 'overdue'})
        return True
