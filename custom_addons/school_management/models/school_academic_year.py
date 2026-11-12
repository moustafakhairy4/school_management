# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolAcademicYear(models.Model):
    _name = 'school.academic.year'
    _description = 'Academic Year'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc'
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    school_id = fields.Many2one(
        'school.school',
        required=True,
        ondelete='cascade',
        check_company=True,
        tracking=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    currency_id = fields.Many2one(
        'res.currency',
        related='company_id.currency_id',
        store=True,
        readonly=True,
    )
    date_start = fields.Date(required=True, tracking=True)
    date_end = fields.Date(required=True, tracking=True)
    active = fields.Boolean(default=True)
    current = fields.Boolean(
        string='Current Year',
        tracking=True,
        help='Only one academic year per school should be marked as current.',
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('approved', 'Approved'),
            ('running', 'Running'),
            ('expired', 'Expired'),
            ('cancel', 'Cancelled'),
        ],
        string='Status',
        default='draft',
        required=True,
        copy=False,
        tracking=True,
        index=True,
    )
    grade_fee_ids = fields.One2many(
        'school.academic.year.grade.fee',
        'academic_year_id',
        string='Grade Fee Plans',
        copy=True,
    )

    _sql_constraints = [
        (
            'name_school_uniq',
            'unique(school_id, name)',
            'Academic year name must be unique per school.',
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        years = super().create(vals_list)
        years._sync_grade_fee_plans()
        return years

    def write(self, vals):
        res = super().write(vals)
        if 'school_id' in vals:
            self._sync_grade_fee_plans()
        return res

    def _sync_grade_fee_plans(self):
        """Create one grade fee plan per school grade; drop plans for other schools."""
        GradeFee = self.env['school.academic.year.grade.fee']
        for year in self:
            if not year.school_id:
                continue
            school_grades = year.school_id.grade_level_ids
            school_grade_ids = set(school_grades.ids)
            outdated = year.grade_fee_ids.filtered(
                lambda gf: gf.grade_level_id.id not in school_grade_ids
            )
            if outdated:
                outdated.unlink()
            existing_grade_ids = set(year.grade_fee_ids.mapped('grade_level_id').ids)
            missing_vals = [
                {
                    'academic_year_id': year.id,
                    'grade_level_id': grade.id,
                }
                for grade in school_grades.sorted(key=lambda g: (g.sequence, g.id))
                if grade.id not in existing_grade_ids
            ]
            if missing_vals:
                GradeFee.create(missing_vals)

    @api.onchange('school_id')
    def _onchange_school_id(self):
        if self.school_id:
            self.company_id = self.school_id.company_id

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for year in self:
            if year.date_end < year.date_start:
                raise ValidationError(_('Academic year end date must be after the start date.'))

    @api.constrains('grade_fee_ids')
    def _check_unique_grade_fee_lines(self):
        for year in self:
            grade_ids = [
                grade_fee.grade_level_id.id
                for grade_fee in year.grade_fee_ids
                if grade_fee.grade_level_id
            ]
            if len(grade_ids) != len(set(grade_ids)):
                raise ValidationError(
                    _('Each grade level can appear only once in the academic year fee plans.')
                )

    @api.constrains('current', 'school_id', 'state')
    def _check_unique_current(self):
        for year in self.filtered(lambda y: y.current and y.state != 'cancel'):
            duplicate = self.search([
                ('school_id', '=', year.school_id.id),
                ('current', '=', True),
                ('state', '!=', 'cancel'),
                ('id', '!=', year.id),
            ], limit=1)
            if duplicate:
                raise ValidationError(
                    _('Only one current academic year is allowed per school.')
                )

    def action_approve(self):
        for year in self:
            if year.state != 'draft':
                raise UserError(_('Only draft academic years can be approved.'))
            if not year.date_start or not year.date_end:
                raise UserError(_('Set start and end dates before approving.'))
        self.write({'state': 'approved'})
        return True

    def action_start(self):
        for year in self:
            if year.state != 'approved':
                raise UserError(_('Only approved academic years can be started.'))
        self.write({
            'state': 'running',
            'current': True,
        })
        return True

    def action_expire(self):
        for year in self:
            if year.state != 'running':
                raise UserError(_('Only running academic years can be marked as expired.'))
        self.write({
            'state': 'expired',
            'current': False,
        })
        return True

    def action_cancel(self):
        for year in self:
            if year.state in ('expired', 'cancel'):
                raise UserError(_('Expired or cancelled academic years cannot be cancelled again.'))
        self.write({
            'state': 'cancel',
            'current': False,
        })
        return True

    def action_reset_draft(self):
        for year in self:
            if year.state not in ('cancel', 'approved'):
                raise UserError(_('Only cancelled or approved academic years can be reset to draft.'))
        self.write({
            'state': 'draft',
            'current': False,
        })
        return True


class SchoolAcademicYearGradeFee(models.Model):
    _name = 'school.academic.year.grade.fee'
    _description = 'Academic Year Grade Fee Plan'
    _rec_name = 'grade_level_id'
    _order = 'grade_sequence, id'

    academic_year_id = fields.Many2one(
        'school.academic.year',
        required=True,
        ondelete='cascade',
        index=True,
    )
    school_id = fields.Many2one(
        related='academic_year_id.school_id',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related='academic_year_id.company_id',
        store=True,
        readonly=True,
        index=True,
    )
    currency_id = fields.Many2one(
        related='academic_year_id.currency_id',
        store=True,
        readonly=True,
    )
    grade_level_id = fields.Many2one(
        'school.grade.level',
        string='Grade Level',
        required=True,
        ondelete='restrict',
        domain="[('school_id', '=', school_id)]",
        check_company=True,
    )
    grade_sequence = fields.Integer(
        related='grade_level_id.sequence',
        store=True,
        readonly=True,
    )
    fee_line_ids = fields.One2many(
        'school.academic.year.fee.line',
        'grade_fee_id',
        string='Fees',
        copy=True,
    )
    optional_service_ids = fields.One2many(
        'school.academic.year.optional.service',
        'grade_fee_id',
        string='Optional Services',
        copy=True,
        help='Optional services for this grade such as bus or sport subscriptions.',
    )
    payment_term_id = fields.Many2one(
        'account.payment.term',
        string='Payment Terms',
        check_company=True,
        help='Standard Odoo payment terms applied on sales orders for this grade. '
             'Configure multiple due dates on the payment term to split tuition into '
             'installments — no custom installment model needed.',
    )
    max_applicants = fields.Integer(
        string='Max Applicants',
        default=0,
        help='Maximum number of applicants that can be accepted for this grade '
             'in this academic year. Set 0 for unlimited.',
    )
    amount_untaxed = fields.Monetary(
        string='Untaxed Amount',
        compute='_compute_amount_total',
        store=True,
        currency_field='currency_id',
    )
    amount_tax = fields.Monetary(
        string='Taxes',
        compute='_compute_amount_total',
        store=True,
        currency_field='currency_id',
    )
    amount_fee_total = fields.Monetary(
        string='Fees Total',
        compute='_compute_amount_total',
        store=True,
        currency_field='currency_id',
    )
    amount_optional = fields.Monetary(
        string='Optional Services Total',
        compute='_compute_amount_total',
        store=True,
        currency_field='currency_id',
    )
    amount_total = fields.Monetary(
        string='Grade Total',
        compute='_compute_amount_total',
        store=True,
        currency_field='currency_id',
    )
    notes = fields.Text(
        string='Terms and Conditions',
        translate=True,
    )

    _sql_constraints = [
        (
            'year_grade_uniq',
            'unique(academic_year_id, grade_level_id)',
            'Each grade level can only have one fee plan per academic year.',
        ),
        (
            'max_applicants_non_negative',
            'CHECK(max_applicants >= 0)',
            'Maximum applicants cannot be negative.',
        ),
    ]

    @api.depends('academic_year_id', 'academic_year_id.name', 'grade_level_id', 'grade_level_id.name')
    def _compute_display_name(self):
        for grade_fee in self:
            year = grade_fee.academic_year_id.display_name if grade_fee.academic_year_id else ''
            grade = grade_fee.grade_level_id.display_name if grade_fee.grade_level_id else ''
            if year and grade:
                grade_fee.display_name = '%s / %s' % (year, grade)
            else:
                grade_fee.display_name = year or grade or _('New')

    @api.depends(
        'fee_line_ids.amount',
        'fee_line_ids.amount_tax',
        'fee_line_ids.price_total',
        'optional_service_ids.amount',
    )
    def _compute_amount_total(self):
        for grade_fee in self:
            grade_fee.amount_untaxed = sum(grade_fee.fee_line_ids.mapped('amount'))
            grade_fee.amount_tax = sum(grade_fee.fee_line_ids.mapped('amount_tax'))
            grade_fee.amount_fee_total = sum(grade_fee.fee_line_ids.mapped('price_total'))
            grade_fee.amount_optional = sum(grade_fee.optional_service_ids.mapped('amount'))
            # Optional services are offered separately and are not part of Grade Total.
            grade_fee.amount_total = grade_fee.amount_fee_total

    @api.constrains('max_applicants')
    def _check_max_applicants(self):
        for grade_fee in self:
            if grade_fee.max_applicants < 0:
                raise ValidationError(
                    _('Maximum applicants for grade "%s" cannot be negative.')
                    % grade_fee.grade_level_id.display_name
                )

    @api.model
    def _raise_duplicate_grade_error(self, grade_level, academic_year):
        raise ValidationError(
            _(
                'Grade "%(grade)s" already has a fee plan on academic year '
                '"%(year)s". Each grade can appear only once.'
            )
            % {
                'grade': grade_level.display_name if grade_level else '',
                'year': academic_year.display_name if academic_year else '',
            }
        )

    @api.model
    def _validate_unique_grades_vals(self, vals_list, exclude_ids=None):
        """Ensure grade_level is unique per academic year (batch + DB)."""
        exclude_ids = set(exclude_ids or [])
        seen = set()
        GradeLevel = self.env['school.grade.level']
        AcademicYear = self.env['school.academic.year']
        for vals in vals_list:
            year_id = vals.get('academic_year_id')
            grade_id = vals.get('grade_level_id')
            if not year_id or not grade_id:
                continue
            key = (year_id, grade_id)
            if key in seen:
                self._raise_duplicate_grade_error(
                    GradeLevel.browse(grade_id),
                    AcademicYear.browse(year_id),
                )
            seen.add(key)
            domain = [
                ('academic_year_id', '=', year_id),
                ('grade_level_id', '=', grade_id),
            ]
            if exclude_ids:
                domain.append(('id', 'not in', list(exclude_ids)))
            if self.search(domain, limit=1):
                self._raise_duplicate_grade_error(
                    GradeLevel.browse(grade_id),
                    AcademicYear.browse(year_id),
                )

    @api.model_create_multi
    def create(self, vals_list):
        self._validate_unique_grades_vals(vals_list)
        return super().create(vals_list)

    def write(self, vals):
        if 'grade_level_id' in vals or 'academic_year_id' in vals:
            vals_list = []
            for grade_fee in self:
                vals_list.append({
                    'academic_year_id': vals.get(
                        'academic_year_id', grade_fee.academic_year_id.id
                    ),
                    'grade_level_id': vals.get(
                        'grade_level_id', grade_fee.grade_level_id.id
                    ),
                })
            self._validate_unique_grades_vals(vals_list, exclude_ids=self.ids)
        return super().write(vals)

    @api.constrains('academic_year_id', 'grade_level_id')
    def _check_unique_grade_per_year(self):
        for grade_fee in self:
            if not grade_fee.academic_year_id or not grade_fee.grade_level_id:
                continue
            duplicate = self.search([
                ('academic_year_id', '=', grade_fee.academic_year_id.id),
                ('grade_level_id', '=', grade_fee.grade_level_id.id),
                ('id', '!=', grade_fee.id),
            ], limit=1)
            if duplicate:
                self._raise_duplicate_grade_error(
                    grade_fee.grade_level_id,
                    grade_fee.academic_year_id,
                )

    @api.constrains('grade_level_id', 'school_id')
    def _check_grade_school(self):
        for grade_fee in self:
            if (
                grade_fee.grade_level_id
                and grade_fee.school_id
                and grade_fee.grade_level_id.school_id != grade_fee.school_id
            ):
                raise ValidationError(
                    _('Grade "%(grade)s" does not belong to school "%(school)s".')
                    % {
                        'grade': grade_fee.grade_level_id.display_name,
                        'school': grade_fee.school_id.display_name,
                    }
                )


class SchoolAcademicYearFeeLine(models.Model):
    _name = 'school.academic.year.fee.line'
    _description = 'Academic Year Grade Fee Line'
    _order = 'sequence, id'

    grade_fee_id = fields.Many2one(
        'school.academic.year.grade.fee',
        required=True,
        ondelete='cascade',
        index=True,
    )
    academic_year_id = fields.Many2one(
        related='grade_fee_id.academic_year_id',
        store=True,
        readonly=True,
        index=True,
    )
    school_id = fields.Many2one(
        related='grade_fee_id.school_id',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related='grade_fee_id.company_id',
        store=True,
        readonly=True,
        index=True,
    )
    grade_level_id = fields.Many2one(
        related='grade_fee_id.grade_level_id',
        store=True,
        readonly=True,
    )
    sequence = fields.Integer(default=10)
    name = fields.Char(string='Description', required=True)
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        required=True,
        domain="[('is_school_admission_fee', '=', True), ('type', '=', 'service')]",
        context={
            'default_is_school_admission_fee': True,
            'default_type': 'service',
            'default_sale_ok': True,
        },
    )
    tax_ids = fields.Many2many(
        'account.tax',
        'school_academic_year_fee_line_tax_rel',
        'fee_line_id',
        'tax_id',
        string='Taxes',
        domain="[('type_tax_use', '=', 'sale'), ('company_id', 'parent_of', company_id)]",
    )
    amount = fields.Monetary(
        string='Amount',
        required=True,
        currency_field='currency_id',
    )
    amount_tax = fields.Monetary(
        string='Tax',
        compute='_compute_amount_tax',
        store=True,
        currency_field='currency_id',
    )
    price_total = fields.Monetary(
        string='Total',
        compute='_compute_amount_tax',
        store=True,
        currency_field='currency_id',
    )
    currency_id = fields.Many2one(
        related='grade_fee_id.currency_id',
        store=True,
        readonly=True,
    )
    notes = fields.Char()

    @api.depends('amount', 'tax_ids', 'product_id', 'currency_id', 'company_id')
    def _compute_amount_tax(self):
        for line in self:
            if not line.tax_ids:
                line.amount_tax = 0.0
                line.price_total = line.amount
                continue
            taxes = line.tax_ids.compute_all(
                line.amount,
                currency=line.currency_id,
                quantity=1.0,
                product=line.product_id,
                partner=False,
            )
            line.amount_tax = taxes['total_included'] - taxes['total_excluded']
            line.price_total = taxes['total_included']

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            if not self.name:
                self.name = self.product_id.display_name
            self.amount = self.product_id.lst_price
            company = self.company_id or self.env.company
            self.tax_ids = self.product_id.taxes_id.filtered(
                lambda tax: tax.company_id == company
            )

    @api.constrains('amount')
    def _check_amount(self):
        for line in self:
            if line.amount < 0:
                raise ValidationError(_('Fee amount cannot be negative.'))


class SchoolAcademicYearOptionalService(models.Model):
    _name = 'school.academic.year.optional.service'
    _description = 'Academic Year Grade Optional Service'
    _order = 'sequence, id'

    grade_fee_id = fields.Many2one(
        'school.academic.year.grade.fee',
        required=True,
        ondelete='cascade',
        index=True,
    )
    academic_year_id = fields.Many2one(
        related='grade_fee_id.academic_year_id',
        store=True,
        readonly=True,
        index=True,
    )
    grade_level_id = fields.Many2one(
        related='grade_fee_id.grade_level_id',
        store=True,
        readonly=True,
    )
    school_id = fields.Many2one(
        related='grade_fee_id.school_id',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related='grade_fee_id.company_id',
        store=True,
        readonly=True,
        index=True,
    )
    sequence = fields.Integer(default=10)
    name = fields.Char(string='Description', required=True)
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        required=True,
        domain="[('is_school_admission_fee', '=', True), ('type', '=', 'service')]",
        context={
            'default_is_school_admission_fee': True,
            'default_type': 'service',
            'default_sale_ok': True,
        },
    )
    billing_period = fields.Selection(
        [
            ('once', 'Once / Year'),
            ('term', 'Per Term'),
            ('monthly', 'Monthly'),
        ],
        required=True,
        default='monthly',
        help='How often this optional service is charged.',
    )
    amount = fields.Monetary(
        required=True,
        currency_field='currency_id',
    )
    currency_id = fields.Many2one(
        related='grade_fee_id.currency_id',
        store=True,
        readonly=True,
    )
    notes = fields.Char()

    @api.depends('name', 'amount', 'billing_period', 'currency_id', 'currency_id.symbol')
    def _compute_display_name(self):
        period_labels = dict(self._fields['billing_period'].selection)
        for service in self:
            label = service.name or service.product_id.display_name or _('Service')
            amount = service.amount or 0.0
            currency = service.currency_id
            if currency:
                amount_txt = currency.format(amount)
            else:
                amount_txt = '%.2f' % amount
            period = period_labels.get(service.billing_period) or ''
            if period:
                service.display_name = '%s — %s (%s)' % (label, amount_txt, period)
            else:
                service.display_name = '%s — %s' % (label, amount_txt)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            if not self.name:
                self.name = self.product_id.display_name
            self.amount = self.product_id.lst_price

    @api.constrains('amount')
    def _check_amount(self):
        for service in self:
            if service.amount < 0:
                raise ValidationError(_('Service amount cannot be negative.'))
