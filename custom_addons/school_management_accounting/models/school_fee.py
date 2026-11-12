# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolFee(models.Model):
    _name = 'school.fee'
    _description = 'Student Fee'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(
        required=True,
        copy=False,
        default=lambda self: _('New'),
        tracking=True,
    )
    student_id = fields.Many2one(
        'school.student',
        required=True,
        ondelete='restrict',
        tracking=True,
    )
    school_id = fields.Many2one(
        related='student_id.school_id',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related='student_id.company_id',
        store=True,
        readonly=True,
        index=True,
    )
    fee_structure_id = fields.Many2one(
        'school.fee.structure',
        required=True,
        tracking=True,
    )
    fee_type = fields.Selection(
        related='fee_structure_id.fee_type',
        store=True,
        readonly=True,
    )
    payment_term_id = fields.Many2one(
        'account.payment.term',
        string='Payment Terms',
        tracking=True,
        help='Copied from the fee structure / grade fee plan. Applied on the sales order '
             'so Odoo splits the invoice into installments via standard payment terms.',
    )
    bus_application_id = fields.Many2one(
        'school.bus.application',
        string='Bus Application',
        copy=False,
        ondelete='set null',
    )
    bus_route_id = fields.Many2one(
        'school.bus.route',
        string='Bus Route',
        copy=False,
        ondelete='set null',
    )
    currency_id = fields.Many2one(
        related='fee_structure_id.currency_id',
        store=True,
        readonly=True,
    )
    amount_gross = fields.Monetary(
        string='Amount Before Discounts',
        readonly=True,
        help='Fee amount before discounts were applied.',
    )
    discount_line_ids = fields.One2many(
        'school.fee.discount.line',
        'fee_id',
        string='Discounts',
        readonly=True,
    )
    discount_amount = fields.Monetary(compute='_compute_discount_amount', store=True)
    amount_total = fields.Monetary(required=True, tracking=True)
    amount_paid = fields.Monetary(compute='_compute_amounts', store=True)
    amount_residual = fields.Monetary(compute='_compute_amounts', store=True)
    date_due = fields.Date(
        string='Next Due Date',
        compute='_compute_amounts',
        store=True,
        help='Earliest unpaid installment due date on the posted invoices.',
    )
    is_overdue = fields.Boolean(compute='_compute_is_overdue', search='_search_is_overdue')
    last_reminder_date = fields.Date(copy=False, readonly=True)
    reminder_count = fields.Integer(default=0, copy=False, readonly=True)
    sale_order_id = fields.Many2one(
        'sale.order',
        string='Fee Order',
        copy=False,
        readonly=True,
    )
    invoice_ids = fields.Many2many(
        'account.move',
        string='Invoices',
        compute='_compute_invoice_ids',
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('open', 'Open'),
            ('partial', 'Partially Paid'),
            ('paid', 'Paid'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )
    notes = fields.Text()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('school.fee') or _('New')
            if not vals.get('payment_term_id') and vals.get('fee_structure_id'):
                structure = self.env['school.fee.structure'].browse(vals['fee_structure_id'])
                if structure.payment_term_id:
                    vals['payment_term_id'] = structure.payment_term_id.id
        fees = super().create(vals_list)
        if not self.env.context.get('school_fee_no_discount'):
            fees._apply_discounts()
        return fees

    def _apply_discounts(self):
        """Apply sibling / staff / scholarship rules; amount_total becomes the net amount."""
        Discount = self.env['school.fee.discount']
        for fee in self.filtered(lambda f: f.state == 'draft' and not f.sale_order_id):
            gross = fee.amount_gross or fee.amount_total
            rules = Discount._get_applicable(fee.student_id, fee.fee_type)
            lines = []
            remaining = gross
            for rule in rules:
                amount = min(rule._compute_discount(gross), remaining)
                if amount <= 0:
                    continue
                remaining -= amount
                lines.append((0, 0, {'discount_id': rule.id, 'amount': amount}))
            if not lines and not fee.discount_line_ids:
                continue
            if remaining <= 0:
                raise ValidationError(_(
                    'Discounts for %s cover the whole fee. Cancel the fee instead.'
                ) % fee.student_id.display_name)
            fee.write({
                'amount_gross': gross,
                'discount_line_ids': [(5, 0, 0)] + lines,
                'amount_total': remaining,
            })

    def action_recompute_discounts(self):
        for fee in self:
            if fee.sale_order_id:
                raise UserError(_('Discounts cannot change after the fee order was created (%s).') % fee.name)
        self._apply_discounts()
        return True

    @api.depends('discount_line_ids.amount')
    def _compute_discount_amount(self):
        for fee in self:
            fee.discount_amount = sum(fee.discount_line_ids.mapped('amount'))

    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for fee in self:
            fee.is_overdue = bool(
                fee.state in ('open', 'partial') and fee.date_due and fee.date_due < today
            )

    def _search_is_overdue(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise UserError(_('Unsupported search on overdue fees.'))
        domain = [
            ('state', 'in', ('open', 'partial')),
            ('date_due', '<', fields.Date.context_today(self)),
        ]
        if (operator == '=') == value:
            return domain
        return ['!'] + ['&'] * (len(domain) - 1) + domain

    @api.model
    def _cron_send_overdue_reminders(self, interval_days=7, max_reminders=3):
        """Email the fee payer about overdue installments, at most every ``interval_days``."""
        today = fields.Date.context_today(self)
        template = self.env.ref(
            'school_management_accounting.mail_template_fee_overdue', raise_if_not_found=False
        )
        if not template:
            return
        fees = self.search([
            ('is_overdue', '=', True),
            '|', ('reminder_count', '=', False), ('reminder_count', '<', max_reminders),
        ])
        for fee in fees:
            if fee.last_reminder_date and (today - fee.last_reminder_date).days < interval_days:
                continue
            template.send_mail(fee.id)
            fee.write({
                'last_reminder_date': today,
                'reminder_count': fee.reminder_count + 1,
            })

    @api.onchange('fee_structure_id')
    def _onchange_fee_structure_id(self):
        if self.fee_structure_id:
            self.amount_total = self.fee_structure_id.amount_total
            self.payment_term_id = self.fee_structure_id.payment_term_id

    @api.depends(
        'sale_order_id',
        'sale_order_id.invoice_ids',
        'sale_order_id.invoice_ids.amount_total',
        'sale_order_id.invoice_ids.amount_residual',
        'sale_order_id.invoice_ids.payment_state',
        'sale_order_id.invoice_ids.state',
        'sale_order_id.invoice_ids.line_ids.amount_residual',
        'sale_order_id.invoice_ids.line_ids.reconciled',
        'sale_order_id.invoice_ids.line_ids.date_maturity',
        'amount_total',
    )
    def _compute_amounts(self):
        for fee in self:
            invoices = fee.sale_order_id.invoice_ids.filtered(
                lambda m: m.move_type == 'out_invoice' and m.state == 'posted'
            )
            if invoices:
                residual = sum(invoices.mapped('amount_residual'))
                total = sum(invoices.mapped('amount_total'))
                fee.amount_paid = total - residual
                fee.amount_residual = residual
                open_terms = invoices.line_ids.filtered(
                    lambda l: l.display_type == 'payment_term'
                    and not l.reconciled
                    and l.date_maturity
                )
                fee.date_due = min(open_terms.mapped('date_maturity')) if open_terms else False
            else:
                fee.amount_paid = 0.0
                fee.amount_residual = fee.amount_total
                fee.date_due = False

    @api.depends('sale_order_id', 'sale_order_id.invoice_ids')
    def _compute_invoice_ids(self):
        for fee in self:
            fee.invoice_ids = fee.sale_order_id.invoice_ids.filtered(
                lambda m: m.move_type == 'out_invoice'
            )

    def _sync_payment_state(self):
        for fee in self.filtered(lambda f: f.state != 'cancelled'):
            if not fee.sale_order_id:
                fee.state = 'draft'
            elif fee.amount_paid <= 0:
                fee.state = 'open'
            elif fee.amount_residual <= 0:
                fee.state = 'paid'
            else:
                fee.state = 'partial'

    @api.constrains('amount_total')
    def _check_amount_total(self):
        for fee in self:
            if fee.amount_total <= 0:
                raise ValidationError(_('Fee total must be greater than zero.'))

    def _get_order_line_description(self):
        self.ensure_one()
        description = '%s - %s' % (self.name, self.student_id.display_name)
        if self.discount_line_ids:
            details = ', '.join(
                '%s: -%s' % (line.discount_id.name, self.currency_id.format(line.amount))
                for line in self.discount_line_ids
            )
            description += '\n%s %s (%s)' % (
                _('Before discounts:'), self.currency_id.format(self.amount_gross), details,
            )
        return description

    def _prepare_fee_sale_order_vals(self):
        """Build SO vals; payment terms come from the fee / structure (standard Odoo)."""
        self.ensure_one()
        SaleOrder = self.env['sale.order']
        payer = self.student_id.get_fee_payer()
        product = self.fee_structure_id.product_id
        payment_term = self.payment_term_id or self.fee_structure_id.payment_term_id
        order_vals = {
            'partner_id': payer.id,
            'partner_invoice_id': payer.id,
            'school_fee_id': self.id,
            'client_order_ref': self.student_id.display_name,
            'order_line': [(0, 0, {
                'product_id': product.id,
                'product_uom_qty': 1,
                'price_unit': self.amount_total,
                'name': self._get_order_line_description(),
            })],
        }
        if hasattr(type(SaleOrder), '_school_sale_order_extra_vals'):
            order_vals.update(SaleOrder._school_sale_order_extra_vals(payer))
        else:
            if not payer.property_payment_term_id:
                term = self.env.ref(
                    'account.account_payment_term_immediate',
                    raise_if_not_found=False,
                ) or self.env['account.payment.term'].search([], limit=1)
                if term:
                    payer.sudo().write({'property_payment_term_id': term.id})
            if payer.property_payment_term_id:
                order_vals['payment_term_id'] = payer.property_payment_term_id.id
        if payment_term:
            order_vals['payment_term_id'] = payment_term.id
        return order_vals, payment_term

    def action_create_sale_order(self):
        """Create a sales order with standard payment terms (installments via Odoo)."""
        SaleOrder = self.env['sale.order']
        for fee in self:
            if fee.state == 'cancelled':
                raise UserError(_('Cannot create an order for a cancelled fee.'))
            if fee.sale_order_id:
                raise UserError(_('A fee order already exists for %s.') % fee.name)

            order_vals, payment_term = fee._prepare_fee_sale_order_vals()
            order = SaleOrder.create(order_vals)
            order.with_context(skip_order_confirmation_mail=True).action_confirm()
            fee.write({
                'sale_order_id': order.id,
                'payment_term_id': payment_term.id if payment_term else fee.payment_term_id.id,
                'state': 'open',
            })
            fee.message_post(
                body=_(
                    'Fee sales order %s created. Payment terms: %s. '
                    'Invoice installments are handled by standard Odoo payment terms.'
                ) % (
                    order.name,
                    payment_term.display_name if payment_term else _('Immediate Payment'),
                )
            )
        return True

    def action_create_invoice(self):
        """Create customer invoice(s) from the fee sales order."""
        for fee in self:
            if not fee.sale_order_id:
                raise UserError(_('Create the fee sales order first.'))
            if fee.sale_order_id.invoice_status == 'invoiced':
                raise UserError(_('The fee order is already fully invoiced.'))
            invoices = fee.sale_order_id._create_invoices()
            invoices.filtered(lambda m: m.state == 'draft').action_post()
            fee._sync_payment_state()
        return True

    def action_cancel(self):
        for fee in self:
            if fee.amount_paid > 0:
                raise UserError(_('Cannot cancel a fee with registered payments.'))
            if fee.sale_order_id and fee.sale_order_id.state not in ('cancel', 'draft'):
                fee.sale_order_id.with_context(disable_cancel_warning=True).action_cancel()
        self.write({'state': 'cancelled'})
        return True

    def action_reset_draft(self):
        self.filtered(lambda f: f.state == 'cancelled').write({'state': 'draft'})
        return True

    def action_view_sale_order(self):
        self.ensure_one()
        if not self.sale_order_id:
            raise UserError(_('No fee order linked to this fee.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Fee Order'),
            'res_model': 'sale.order',
            'res_id': self.sale_order_id.id,
            'view_mode': 'form',
        }

    def action_view_invoices(self):
        self.ensure_one()
        invoices = self.invoice_ids
        if not invoices:
            raise UserError(_('No invoices linked to this fee.'))
        action = {
            'type': 'ir.actions.act_window',
            'name': _('Invoices'),
            'res_model': 'account.move',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', invoices.ids)],
        }
        if len(invoices) == 1:
            action['view_mode'] = 'form'
            action['res_id'] = invoices.id
        return action
