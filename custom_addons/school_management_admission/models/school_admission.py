# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolAdmission(models.Model):
    _name = 'school.admission'
    _description = 'School Admission'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'
    _check_company_auto = True

    name = fields.Char(
        required=True,
        copy=False,
        default=lambda self: _('New'),
        tracking=True,
    )
    # ---- School / year ----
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
    academic_year_id = fields.Many2one(
        'school.academic.year',
        domain="[('school_id', '=', school_id)]",
        tracking=True,
        compute='_compute_academic_year_id',
        store=True,
        readonly=False,
    )

    # ---- Responsible (like CRM contact block) ----
    responsible_is_existing = fields.Boolean(
        string='Existing Responsible',
        default=False,
        tracking=True,
        help='Check if the responsible / parent already exists as a contact. '
             'Then select them instead of creating a new partner.',
    )
    existing_responsible_id = fields.Many2one(
        'res.partner',
        string='Responsible Contact',
        tracking=True,
        domain="[('is_company', '=', False)]",
        help='Select an existing parent / responsible partner (sibling applications).',
    )
    contact_name = fields.Char(string='Contact Name', tracking=True)
    title = fields.Many2one('res.partner.title', string='Title')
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
        string='Relation',
        required=True,
        default='guardian',
        tracking=True,
    )
    email_from = fields.Char(string='Email')
    email_cc = fields.Char(string='Email cc')
    function = fields.Char(string='Job Position')
    phone = fields.Char(string='Phone')
    mobile = fields.Char(string='Mobile')
    lang_id = fields.Many2one('res.lang', string='Language')
    street = fields.Char(string='Street')
    street2 = fields.Char(string='Street2')
    city = fields.Char()
    zip = fields.Char(string='ZIP')
    state_id = fields.Many2one('res.country.state', string='State / Province')
    country_id = fields.Many2one('res.country', string='Country')
    priority = fields.Selection(
        [
            ('0', 'Low'),
            ('1', 'Medium'),
            ('2', 'High'),
            ('3', 'Very High'),
        ],
        string='Priority',
        default='1',
    )
    tag_ids = fields.Many2many(
        'school.admission.tag',
        'school_admission_tag_rel',
        'admission_id',
        'tag_id',
        string='Tags',
    )
    payer_id = fields.Many2one(
        'res.partner',
        string='Responsible (Invoice Address)',
        tracking=True,
        help='Main family account: invoice address and portal login.',
    )
    parent_ids = fields.Many2many(
        'res.partner',
        string='Responsibles',
        help='Responsible partner(s) linked after submit (same as payer).',
    )

    # ---- Students applying (One2many) ----
    student_line_ids = fields.One2many(
        'school.admission.student',
        'admission_id',
        string='Students',
        copy=True,
    )
    student_count = fields.Integer(compute='_compute_student_count')
    enrolled_student_count = fields.Integer(compute='_compute_enrolled_students')
    student_names = fields.Char(
        string='Student Names',
        compute='_compute_student_names',
    )
    enrolled_student_ids = fields.Many2many(
        'school.student',
        string='Enrolled Students',
        compute='_compute_enrolled_students',
    )

    # ---- Fees / workflow ----
    fee_product_id = fields.Many2one(
        'product.product',
        string='Admission Fee Product',
        required=True,
        domain="[('is_school_admission_fee', '=', True), ('type', '=', 'service')]",
        context={
            'default_is_school_admission_fee': True,
            'default_type': 'service',
            'default_sale_ok': True,
        },
    )
    fee_amount = fields.Monetary(
        string='Admission Fee Total',
        compute='_compute_fee_amount',
        store=True,
        currency_field='currency_id',
        tracking=True,
        help='One-time admission fees (grade plan + once optional services).',
    )
    fee_recurring_amount = fields.Monetary(
        string='Recurring Optional Total',
        compute='_compute_fee_amount',
        store=True,
        currency_field='currency_id',
        help='Per-period amount for monthly/term optional services (billed via subscription).',
    )
    currency_id = fields.Many2one(
        'res.currency',
        default=lambda self: self.env.company.currency_id,
        required=True,
    )
    fee_order_ids = fields.Many2many(
        'sale.order',
        string='Fee Orders',
        compute='_compute_fee_order_ids',
        help='One admission fee order per student.',
    )
    fee_order_count = fields.Integer(compute='_compute_fee_order_ids')
    subscription_order_ids = fields.One2many(
        'sale.order',
        'school_admission_id',
        string='Optional Subscriptions',
        domain=[('school_fee_type', '=', 'subscription')],
    )
    subscription_order_count = fields.Integer(
        compute='_compute_subscription_order_count',
    )
    invoice_ids = fields.Many2many(
        'account.move',
        string='Invoices',
        compute='_compute_invoice_ids',
    )
    credit_note_ids = fields.Many2many(
        'account.move',
        string='Credit Notes',
        compute='_compute_invoice_ids',
    )
    waitlist_date = fields.Datetime(copy=False)
    waitlist_position = fields.Integer(compute='_compute_waitlist_position')
    refund_move_id = fields.Many2one('account.move', string='Refund Credit Note', copy=False)
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('submitted', 'Submitted'),
            ('fee_pending', 'Fee Pending'),
            ('paid', 'Fee Paid'),
            ('waitlisted', 'Waitlisted'),
            ('done', 'Student Created'),
            ('refund_pending', 'Refund Pending'),
            ('refunded', 'Refunded'),
            ('withdrawn', 'Withdrawn'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        default='draft',
        required=True,
        tracking=True,
    )
    notes = fields.Text()

    @api.model
    def _default_school_id(self):
        return (
            self.env.context.get('school_id')
            or self.env.context.get('default_school_id')
            or (self.env.user.school_id.id if self.env.user.school_id else False)
        )

    @api.depends('school_id')
    def _compute_academic_year_id(self):
        Year = self.env['school.academic.year']
        for admission in self:
            if not admission.school_id:
                admission.academic_year_id = False
                continue
            if (
                admission.academic_year_id
                and admission.academic_year_id.school_id == admission.school_id
            ):
                continue
            year = Year.search([
                ('school_id', '=', admission.school_id.id),
                ('state', '=', 'running'),
            ], limit=1) or Year.search([
                ('school_id', '=', admission.school_id.id),
                ('state', '=', 'approved'),
            ], limit=1)
            admission.academic_year_id = year

    @api.depends('student_line_ids')
    def _compute_student_count(self):
        for admission in self:
            admission.student_count = len(admission.student_line_ids)

    @api.depends('student_line_ids.name')
    def _compute_student_names(self):
        for admission in self:
            admission.student_names = ', '.join(
                admission.student_line_ids.mapped('name')
            )

    @api.depends('student_line_ids.student_id')
    def _compute_enrolled_students(self):
        for admission in self:
            students = admission.student_line_ids.mapped('student_id')
            admission.enrolled_student_ids = students
            admission.enrolled_student_count = len(students)

    @api.depends(
        'student_line_ids.fee_amount',
        'student_line_ids.fee_recurring_amount',
    )
    def _compute_fee_amount(self):
        for admission in self:
            admission.fee_amount = sum(admission.student_line_ids.mapped('fee_amount'))
            admission.fee_recurring_amount = sum(
                admission.student_line_ids.mapped('fee_recurring_amount')
            )

    @api.depends('subscription_order_ids')
    def _compute_subscription_order_count(self):
        for admission in self:
            admission.subscription_order_count = len(admission.subscription_order_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('school.admission') or _('New')
            if not vals.get('school_id'):
                school_id = self._default_school_id()
                if school_id:
                    vals['school_id'] = school_id
            if not vals.get('fee_product_id'):
                product = self.env.ref(
                    'school_management_admission.product_school_admission_fee',
                    raise_if_not_found=False,
                )
                if product:
                    vals['fee_product_id'] = product.id
            # fee_amount is computed from student lines; ignore manual values
            vals.pop('fee_amount', None)
        return super().create(vals_list)

    @api.depends('student_line_ids.sale_order_id')
    def _compute_fee_order_ids(self):
        for admission in self:
            orders = admission.student_line_ids.mapped('sale_order_id')
            admission.fee_order_ids = orders
            admission.fee_order_count = len(orders)

    @api.depends(
        'student_line_ids.sale_order_id.invoice_ids',
        'subscription_order_ids',
        'subscription_order_ids.invoice_ids',
    )
    def _compute_invoice_ids(self):
        for admission in self:
            orders = admission.fee_order_ids | admission.subscription_order_ids
            moves = orders.mapped('invoice_ids')
            admission.invoice_ids = moves.filtered(lambda m: m.move_type == 'out_invoice')
            admission.credit_note_ids = moves.filtered(lambda m: m.move_type == 'out_refund')

    def _compute_waitlist_position(self):
        for admission in self:
            if admission.state != 'waitlisted':
                admission.waitlist_position = 0
                continue
            earlier = self.search_count([
                ('state', '=', 'waitlisted'),
                '|',
                ('waitlist_date', '<', admission.waitlist_date),
                '&',
                ('waitlist_date', '=', admission.waitlist_date),
                ('id', '<=', admission.id),
            ])
            admission.waitlist_position = earlier

    @api.onchange('school_id')
    def _onchange_school_id(self):
        if self.school_id:
            year = self.env['school.academic.year'].search([
                ('school_id', '=', self.school_id.id),
                ('state', '=', 'running'),
            ], limit=1) or self.env['school.academic.year'].search([
                ('school_id', '=', self.school_id.id),
                ('state', '=', 'approved'),
            ], limit=1)
            self.academic_year_id = year
        else:
            self.academic_year_id = False
        for line in self.student_line_ids:
            if line.grade_level_id and line.grade_level_id.school_id != self.school_id:
                line.grade_level_id = False
            if line.class_id and line.class_id.school_id != self.school_id:
                line.class_id = False

    @api.onchange('street', 'street2', 'city', 'zip', 'state_id', 'country_id', 'lang_id', 'phone')
    def _onchange_copy_address_to_students(self):
        for line in self.student_line_ids:
            if not line.street and self.street:
                line.street = self.street
                line.street2 = self.street2
                line.city = self.city
                line.zip = self.zip
                line.state_id = self.state_id
                line.country_id = self.country_id
            if not line.lang_id and self.lang_id:
                line.lang_id = self.lang_id
            if not line.phone and self.phone:
                line.phone = self.phone

    @api.constrains('student_line_ids')
    def _check_student_lines(self):
        for admission in self:
            if admission.state != 'draft' and not admission.student_line_ids:
                raise ValidationError(_('At least one student is required.'))

    @api.constrains(
        'responsible_is_existing',
        'existing_responsible_id',
        'contact_name',
        'email_from',
        'phone',
        'street',
    )
    def _check_responsible_required_fields(self):
        for admission in self:
            if admission.responsible_is_existing:
                if not admission.existing_responsible_id:
                    raise ValidationError(
                        _('Select an existing responsible contact.')
                    )
            else:
                missing = []
                if not (admission.contact_name or '').strip():
                    missing.append(_('Contact Name'))
                if not (admission.email_from or '').strip():
                    missing.append(_('Email'))
                if not (admission.phone or '').strip():
                    missing.append(_('Phone'))
                if not (admission.street or '').strip():
                    missing.append(_('Street'))
                if missing:
                    raise ValidationError(
                        _('Please fill responsible fields: %s')
                        % ', '.join(missing)
                    )

    @api.onchange('responsible_is_existing')
    def _onchange_responsible_is_existing(self):
        if not self.responsible_is_existing:
            self.existing_responsible_id = False
        elif self.existing_responsible_id:
            self._onchange_existing_responsible_id()

    @api.onchange('existing_responsible_id')
    def _onchange_existing_responsible_id(self):
        partner = self.existing_responsible_id
        if not partner:
            return
        self.payer_id = partner
        self.contact_name = partner.name
        self.title = partner.title
        self.email_from = partner.email
        self.function = partner.function
        self.phone = partner.phone or partner.mobile
        self.mobile = partner.mobile
        self.street = partner.street
        self.street2 = partner.street2
        self.city = partner.city
        self.zip = partner.zip
        self.state_id = partner.state_id
        self.country_id = partner.country_id
        if partner.lang:
            lang = self.env['res.lang'].search([('code', '=', partner.lang)], limit=1)
            self.lang_id = lang

    def _prepare_responsible_partner_vals(self):
        self.ensure_one()
        return {
            'name': self.contact_name,
            'title': self.title.id,
            'email': self.email_from,
            'function': self.function,
            'phone': self.phone,
            'mobile': self.mobile,
            'street': self.street,
            'street2': self.street2,
            'city': self.city,
            'zip': self.zip,
            'state_id': self.state_id.id,
            'country_id': self.country_id.id,
            'lang': self.lang_id.code if self.lang_id else False,
            'type': 'contact',
            'company_type': 'person',
            # Responsible is the commercial / family root — never nest under a student.
            'parent_id': False,
        }

    def _find_existing_responsible(self):
        """Reuse the same responsible for sibling applications (match by email)."""
        self.ensure_one()
        if self.responsible_is_existing and self.existing_responsible_id:
            return self.existing_responsible_id

        email = (self.email_from or '').strip()
        if not email:
            return self.env['res.partner']

        # 1) Already linked as responsible of a student in this school
        relation = self.env['school.parent.relation'].search([
            ('school_id', '=', self.school_id.id),
            ('parent_id.email', '=ilike', email),
        ], limit=1)
        if relation:
            return relation.parent_id

        # 2) Already used as payer on another admission for this school
        prior = self.search([
            ('school_id', '=', self.school_id.id),
            ('payer_id.email', '=ilike', email),
            ('payer_id', '!=', False),
            ('id', '!=', self.id),
        ], limit=1)
        if prior:
            return prior.payer_id

        # 3) Top-level person contact with same email (not a student partner)
        Partner = self.env['res.partner']
        candidates = Partner.search([
            ('email', '=ilike', email),
            ('parent_id', '=', False),
            ('is_company', '=', False),
        ], limit=20)
        if not candidates:
            return Partner
        student_partners = self.env['school.student'].search([
            ('school_id', '=', self.school_id.id),
            ('partner_id', 'in', candidates.ids),
        ]).mapped('partner_id')
        candidates -= student_partners
        return candidates[:1]

    def _ensure_responsible_partner(self):
        """Return the responsible partner (select existing or create); keep top-level."""
        self.ensure_one()
        Partner = self.env['res.partner']

        # Explicit existing responsible: never create a new partner.
        if self.responsible_is_existing:
            payer = self.existing_responsible_id or self.payer_id
            if not payer:
                raise UserError(_('Select an existing responsible contact.'))
            if payer.parent_id:
                payer.write({'parent_id': False})
            self.payer_id = payer.id
            self.existing_responsible_id = payer.id
            # Keep form fields in sync for display / student address defaults.
            self.contact_name = payer.name
            self.email_from = payer.email or self.email_from
            self.phone = payer.phone or payer.mobile or self.phone
            self.street = payer.street or self.street
            return payer

        responsible_vals = self._prepare_responsible_partner_vals()
        if self.payer_id:
            payer = self.payer_id
            write_vals = dict(responsible_vals)
            if payer.parent_id:
                write_vals['parent_id'] = False
            payer.write(write_vals)
            return payer

        payer = self._find_existing_responsible()
        if payer:
            write_vals = dict(responsible_vals)
            if payer.parent_id:
                write_vals['parent_id'] = False
            payer.write(write_vals)
            self.payer_id = payer.id
            return payer

        payer = Partner.create(responsible_vals)
        self.payer_id = payer.id
        return payer

    def _ensure_partners(self):
        """Link responsible as family root; students as contacts under that parent.

        Hierarchy:
            Responsible (payer / portal / invoice)   ← main account
                └── Student partner(s)               ← children in Contacts
        School link remains ``school.parent.relation`` (student ↔ responsible).
        """
        Partner = self.env['res.partner']
        for admission in self:
            payer = admission._ensure_responsible_partner()
            used = admission.student_line_ids.mapped('partner_id')

            for line in admission.student_line_ids:
                child_vals = line._prepare_partner_vals()
                # Student contact belongs under the responsible family account.
                child_vals['parent_id'] = payer.id
                partner = line.partner_id or line._find_existing_child_partner(payer, used)
                if partner:
                    # Reuse the existing child contact; never wipe data it already has.
                    partner.write({k: v for k, v in child_vals.items() if v and k != 'comment'})
                    line.partner_id = partner.id
                else:
                    line.partner_id = Partner.create(child_vals).id
                used |= line.partner_id

            admission.parent_ids = [(6, 0, [payer.id])]
        return True

    @api.model
    def _cleanup_inverted_parent_contacts(self):
        """Remove legacy parent copies nested under students; re-parent students."""
        Student = self.env['school.student'].sudo()
        Partner = self.env['res.partner'].sudo()
        Relation = self.env['school.parent.relation'].sudo()

        students = Student.search([])
        student_partners = students.mapped('partner_id')
        if not student_partners:
            return True

        # Old bug: duplicate "responsible" contacts with parent_id = student.
        nested_under_students = Partner.search([
            ('parent_id', 'in', student_partners.ids),
        ])
        relation_parents = Relation.search([
            ('parent_id', 'in', nested_under_students.ids),
        ]).mapped('parent_id')
        nested_students = Student.search([
            ('partner_id', 'in', nested_under_students.ids),
        ]).mapped('partner_id')
        # Never delete partners used as real responsibles or as students.
        to_remove = nested_under_students - relation_parents - nested_students
        if to_remove:
            to_remove.unlink()

        # Place each student contact under their fee-payer / first responsible.
        for student in students:
            partner = student.partner_id
            if not partner:
                continue
            payer = student.get_fee_payer()
            if not payer or payer == partner:
                continue
            # Skip if already correctly under the responsible (or another person
            # contact that is not a student — e.g. company). Prefer fee payer.
            if partner.parent_id == payer:
                continue
            if partner.parent_id and partner.parent_id not in student_partners:
                # Already under some non-student parent; only move if that parent
                # is not a school responsible for this student.
                continue
            partner.write({'parent_id': payer.id})
        return True

    def _check_grade_capacity(self):
        for admission in self:
            if not admission.academic_year_id:
                continue
            by_grade = {}
            for line in admission.student_line_ids:
                if not line.grade_level_id:
                    continue
                by_grade.setdefault(line.grade_level_id, 0)
                by_grade[line.grade_level_id] += 1
            for grade, count in by_grade.items():
                plan = admission.academic_year_id.grade_fee_ids.filtered(
                    lambda g, grade=grade: g.grade_level_id == grade
                )[:1]
                if plan and plan.max_applicants:
                    plan._check_can_accept(
                        additional=count,
                        exclude_admission_ids=admission.ids,
                    )

    def action_submit(self):
        for admission in self:
            if admission.state != 'draft':
                raise UserError(_('Only draft admissions can be submitted.'))
            admission._check_responsible_required_fields()
            if not admission.student_line_ids:
                raise UserError(_('Add at least one student before submitting.'))
            if admission.student_line_ids.filtered(
                lambda l: not l.name or not l.grade_level_id or not l.image_1920
            ):
                raise UserError(
                    _('Each student needs a name, picture, and grade level.')
                )
            if admission.student_line_ids.filtered(lambda l: l.fee_amount <= 0):
                raise UserError(
                    _('Each student needs a grade fee greater than zero. '
                      'Configure the grade fee plan on the academic year.')
                )
            admission._check_grade_capacity()
            admission._ensure_partners()
            admission._check_children_not_enrolled()
        self.write({'state': 'submitted'})
        return True

    def _check_children_not_enrolled(self):
        for admission in self:
            lines = admission.student_line_ids.filtered(lambda l: l.partner_id and not l.student_id)
            enrolled = self.env['school.student'].search([
                ('partner_id', 'in', lines.mapped('partner_id').ids),
                ('school_id', '=', admission.school_id.id),
                ('state', '=', 'enrolled'),
            ])
            if enrolled:
                raise UserError(_(
                    'Already enrolled in %(school)s: %(names)s.'
                ) % {
                    'school': admission.school_id.display_name,
                    'names': ', '.join(enrolled.mapped('display_name')),
                })

    def _get_grade_fee_payment_term(self, student_lines=None):
        self.ensure_one()
        year = self.academic_year_id
        if not year:
            year = self.env['school.academic.year'].search([
                ('school_id', '=', self.school_id.id),
                ('state', '=', 'running'),
            ], limit=1)
        if not year:
            return self.env['account.payment.term']
        for line in student_lines or self.student_line_ids:
            plan = year.grade_fee_ids.filtered(
                lambda g, line=line: g.grade_level_id == line.grade_level_id
            )[:1]
            if plan and plan.payment_term_id:
                return plan.payment_term_id
        return self.env['account.payment.term']

    def _prepare_fee_order_vals(self, student_line):
        self.ensure_one()
        SaleOrder = self.env['sale.order']
        order_vals = {
            'partner_id': self.payer_id.id,
            'partner_invoice_id': self.payer_id.id,
            'client_order_ref': '%s — %s' % (self.name, student_line.name),
            'school_admission_id': self.id,
            'school_admission_student_id': student_line.id,
            'school_fee_type': 'admission',
            'require_payment': True,
        }
        order_vals.update(SaleOrder._school_sale_order_extra_vals(self.payer_id))
        payment_term = self._get_grade_fee_payment_term(student_line)
        if payment_term:
            order_vals['payment_term_id'] = payment_term.id
        return order_vals

    def action_create_fee_order(self):
        """Create one fee order per student (or rebuild existing ones) from the grade fee plans."""
        SaleOrder = self.env['sale.order']
        for admission in self:
            if admission.state not in ('submitted', 'fee_pending'):
                raise UserError(_('Submit the admission before creating the fee order.'))
            admission._ensure_partners()
            if not admission.payer_id:
                raise UserError(_('Responsible partner is missing.'))
            if not admission.student_line_ids:
                raise UserError(_('Add at least one student before creating the fee order.'))

            admission._split_shared_fee_orders()
            existing_orders = admission.fee_order_ids
            for order in existing_orders:
                admission._rebuild_fee_order_lines(order)
            if existing_orders:
                admission.message_post(
                    body=_('Fee order(s) %s rebuilt from grade fee plan(s).')
                    % ', '.join(existing_orders.mapped('name'))
                )

            new_orders = SaleOrder
            for student_line in admission.student_line_ids.filtered(lambda l: not l.sale_order_id):
                order = SaleOrder.create(admission._prepare_fee_order_vals(student_line))
                admission._create_fee_order_lines(order, student_line)
                order.with_context(skip_order_confirmation_mail=True).action_confirm()
                student_line.sale_order_id = order.id
                new_orders |= order
                admission.message_post(
                    body=_(
                        'Admission fee sales order %(order)s created for %(student)s; '
                        'invoice address is responsible %(payer)s.'
                    ) % {
                        'order': order.name,
                        'student': student_line.name,
                        'payer': admission.payer_id.display_name,
                    }
                )
            if admission.state == 'submitted':
                admission.state = 'fee_pending'
            if new_orders:
                admission._send_fee_payment_link(orders=new_orders)
            # Recurring optional services → separate subscriptions until year end.
            admission._create_optional_subscription_orders()
        return True

    def _get_subscription_plan_for_period(self, billing_period):
        """Map optional billing_period to a sale.subscription.plan."""
        xmlid = {
            'monthly': 'school_management_admission.subscription_plan_school_monthly',
            'term': 'school_management_admission.subscription_plan_school_term',
        }.get(billing_period)
        if not xmlid:
            return self.env['sale.subscription.plan']
        return self.env.ref(xmlid, raise_if_not_found=False) or self.env['sale.subscription.plan']

    def _ensure_subscription_product(self, product):
        """Return a recurring product without flipping shared one-shot fee products."""
        product = product.sudo()
        if product.recurring_invoice:
            return product
        Product = self.env['product.product'].sudo()
        sub_name = _('%s (Subscription)') % product.display_name
        existing = Product.search([
            ('name', '=', sub_name),
            ('recurring_invoice', '=', True),
            ('company_id', 'in', [False, self.env.company.id]),
        ], limit=1)
        if existing:
            return existing
        tmpl = product.product_tmpl_id.copy({
            'name': sub_name,
            'recurring_invoice': True,
            'list_price': product.lst_price,
            'is_school_admission_fee': True,
            'type': 'service',
            'invoice_policy': 'order',
            'sale_ok': True,
        })
        return tmpl.product_variant_id

    def _subscription_date_range(self):
        """Start today (or year start); end at academic year end."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        year = self.academic_year_id
        start = today
        if year and year.date_start and year.date_start > today:
            start = year.date_start
        end = year.date_end if year else False
        return start, end

    def _create_optional_subscription_orders(self):
        """Create/rebuild sale.order subscriptions for monthly/term optionals."""
        self.ensure_one()
        SaleOrder = self.env['sale.order']
        OrderLine = self.env['sale.order.line']
        if not self.payer_id:
            return SaleOrder

        # Replace draft/cancel rebuildable subs; keep confirmed ones linked.
        draft_subs = self.subscription_order_ids.filtered(
            lambda o: o.state in ('draft', 'cancel')
        )
        if draft_subs:
            draft_subs.unlink()

        # Avoid duplicating active subscriptions for the same service+student.
        existing_keys = set()
        for order in self.subscription_order_ids.filtered(lambda o: o.state not in ('draft', 'cancel')):
            for line in order.order_line.filtered(lambda l: not l.display_type):
                existing_keys.add((order.client_order_ref or '', line.product_id.id, line.price_unit))

        start_date, end_date = self._subscription_date_range()
        if not end_date:
            raise UserError(
                _('Set the academic year end date before creating optional subscriptions.')
            )
        if end_date < start_date:
            raise UserError(
                _('Academic year end date must be on or after the subscription start date.')
            )

        created = SaleOrder
        for student_line in self.student_line_ids:
            plan_fee = student_line.grade_fee_id or student_line._get_grade_fee_plan()
            services = student_line.optional_service_ids.filtered(
                lambda s, plan_fee=plan_fee: (
                    s.billing_period in ('monthly', 'term')
                    and (not plan_fee or s.grade_fee_id == plan_fee)
                )
            )
            for service in services.sorted(key=lambda s: (s.sequence, s.id)):
                ref = '%s — %s' % (student_line.name, service.name)
                key = (ref, service.product_id.id, service.amount)
                if key in existing_keys:
                    continue
                sub_plan = self._get_subscription_plan_for_period(service.billing_period)
                if not sub_plan:
                    raise UserError(
                        _('Missing subscription plan for billing period "%s".')
                        % service.billing_period
                    )
                product = self._ensure_subscription_product(service.product_id)

                order_vals = {
                    'partner_id': self.payer_id.id,
                    'partner_invoice_id': self.payer_id.id,
                    'client_order_ref': ref,
                    'school_admission_id': self.id,
                    'school_fee_type': 'subscription',
                    'start_date': start_date,
                    'end_date': end_date,
                }
                order_vals.update(SaleOrder._school_sale_order_extra_vals(self.payer_id))
                # Create with default plan so computes see a valid billing period.
                order = SaleOrder.with_context(
                    default_plan_id=sub_plan.id,
                    default_start_date=start_date,
                    default_end_date=end_date,
                ).create(order_vals)
                order.write({
                    'plan_id': sub_plan.id,
                    'start_date': start_date,
                    'end_date': end_date,
                    'school_fee_type': 'subscription',
                    'school_admission_id': self.id,
                })
                if not order.plan_id or not order.plan_id.billing_period:
                    raise UserError(
                        _('Could not assign subscription plan "%s".')
                        % sub_plan.display_name
                    )
                description = '%s (%s)' % (
                    service.name or product.display_name,
                    dict(service._fields['billing_period'].selection).get(
                        service.billing_period, service.billing_period
                    ),
                )
                line = OrderLine.create({
                    'order_id': order.id,
                    'product_id': product.id,
                    'product_uom_qty': 1.0,
                    'price_unit': service.amount,
                    'name': description,
                })
                line.write({
                    'name': description,
                    'price_unit': service.amount,
                })
                order.with_context(skip_order_confirmation_mail=True).action_confirm()
                # Re-assert end date after confirm (subscription logic may adjust).
                if order.end_date != end_date:
                    order.end_date = end_date
                created |= order
                self.message_post(
                    body=_(
                        'Optional subscription %s created for %s '
                        '(billed until academic year end %s).'
                    ) % (order.name, ref, end_date)
                )
        return created

    def _create_fee_order_lines(self, order, student_lines):
        """Create one sale order line per grade-fee line for the given student(s)."""
        self.ensure_one()
        OrderLine = self.env['sale.order.line']
        multi_students = len(student_lines) > 1
        created = OrderLine
        for student_line in student_lines:
            for vals in student_line._prepare_sale_order_line_vals_list(
                order,
                include_student_name=multi_students,
            ):
                description = vals['name']
                price_unit = vals['price_unit']
                line = OrderLine.create(vals)
                # sale.order.line.name/price_unit are computed; force grade-fee values
                line.write({
                    'name': description,
                    'price_unit': price_unit,
                })
                created |= line
        if not created:
            raise UserError(
                _('No grade fee lines found for the selected students. '
                  'Configure fees on the academic year grade fee plan.')
            )
        return created

    def _split_shared_fee_orders(self):
        """Cancel legacy orders shared by several students so each gets their own order.

        Orders with posted invoices are kept as they are.
        """
        self.ensure_one()
        for order in self.fee_order_ids:
            lines = self.student_line_ids.filtered(lambda l, order=order: l.sale_order_id == order)
            if len(lines) < 2:
                continue
            if order.invoice_ids.filtered(lambda m: m.state == 'posted'):
                continue
            order.invoice_ids.filtered(lambda m: m.state == 'draft').button_cancel()
            order.with_context(disable_cancel_warning=True).action_cancel()
            lines.write({'sale_order_id': False})
            self.message_post(
                body=_('Shared fee order %s cancelled and split into one order per student.')
                % order.name
            )

    def _rebuild_fee_order_lines(self, order):
        """Replace the order's fee lines with the current grade fee plan lines of its student(s)."""
        self.ensure_one()
        student_lines = self.student_line_ids.filtered(lambda l: l.sale_order_id == order)
        if not student_lines:
            raise UserError(_('Fee order %s is not linked to a student of this admission.') % order.name)
        if not order.school_fee_type:
            order.school_fee_type = 'admission'
        posted_invoices = order.invoice_ids.filtered(
            lambda m: m.state == 'posted' and m.move_type == 'out_invoice'
        )
        if posted_invoices:
            raise UserError(
                _('Cannot rebuild fee lines because invoice(s) %s are already posted.')
                % ', '.join(posted_invoices.mapped('name'))
            )
        was_confirmed = order.state in ('sale', 'done')
        if was_confirmed:
            order.with_context(
                disable_cancel_warning=True,
                skip_order_confirmation_mail=True,
            ).action_cancel()
            order.action_draft()
        # Drop previous product lines (keep section/note lines out if any)
        order.order_line.filtered(lambda l: not l.display_type).unlink()
        self._create_fee_order_lines(order, student_lines)
        if was_confirmed or self.state in ('submitted', 'fee_pending'):
            order.with_context(skip_order_confirmation_mail=True).action_confirm()
            if self.state == 'submitted':
                self.state = 'fee_pending'
        return True

    def _school_payment_links_enabled(self):
        return self.env['ir.config_parameter'].sudo().get_param(
            'school.send_payment_links', 'True'
        ) == 'True'

    def _send_fee_payment_link(self, force=False, orders=None):
        template = self.env.ref(
            'school_management_admission.mail_template_admission_payment_link',
            raise_if_not_found=False,
        )
        if not template:
            return True
        for admission in self:
            if not force and not admission._school_payment_links_enabled():
                continue
            admission_orders = admission.fee_order_ids
            if orders is not None:
                admission_orders &= orders
            for order in admission_orders.filtered(lambda o: o.partner_id.email and o.state != 'cancel'):
                order._portal_ensure_token()
                template.send_mail(order.id, force_send=False)
                admission.message_post(
                    body=_('Admission fee payment link for %(order)s emailed to %(partner)s.') % {
                        'order': order.name,
                        'partner': order.partner_id.display_name,
                    }
                )
        return True

    def action_send_payment_link(self):
        self.ensure_one()
        if not self.fee_order_ids:
            raise UserError(_('Create the fee order before sending a payment link.'))
        self._send_fee_payment_link(force=True)
        return True

    def action_mark_paid(self):
        for admission in self:
            if admission.state != 'fee_pending':
                raise UserError(_('Only fee-pending admissions can be marked as paid.'))
            if admission.fee_order_ids and not admission._is_fee_fully_paid():
                raise UserError(
                    _('Admission fee is not fully paid yet. Register payment on the invoice first.')
                )
        self.write({'state': 'paid'})
        convertible = self.filtered(
            lambda a: a.student_line_ids.filtered(lambda l: not l.student_id)
        )
        if convertible:
            convertible.action_convert_to_student()
        return True

    def _is_fee_fully_paid(self):
        """True when every student's fee order is invoiced and paid."""
        self.ensure_one()
        orders = self.fee_order_ids.filtered(lambda o: o.state != 'cancel')
        if not orders:
            return False
        for order in orders:
            invoices = order.invoice_ids.filtered(
                lambda m: m.move_type == 'out_invoice' and m.state == 'posted'
            )
            if not invoices or not all(inv.payment_state in ('paid', 'in_payment') for inv in invoices):
                return False
        return True

    def action_convert_to_student(self):
        for admission in self:
            if admission.state not in ('paid', 'waitlisted'):
                raise UserError(
                    _('Admission fee must be paid before converting to a student.')
                )
            pending = admission.student_line_ids.filtered(lambda l: not l.student_id)
            if not pending:
                raise UserError(_('All students on this admission are already enrolled.'))
            admission._ensure_partners()

            waitlisted_any = False
            enrolled_any = False
            for line in pending:
                if line.class_id and not line.class_id.has_available_seat():
                    line.write({'is_waitlisted': True})
                    waitlisted_any = True
                    admission.message_post(
                        body=_('Class "%s" is full for %s. Student moved to waitlist.')
                        % (line.class_id.name, line.name)
                    )
                    continue
                student = line._get_or_create_student()
                if admission.payer_id:
                    existing = self.env['school.parent.relation'].search([
                        ('student_id', '=', student.id),
                        ('parent_id', '=', admission.payer_id.id),
                    ], limit=1)
                    if not existing:
                        self.env['school.parent.relation'].create({
                            'student_id': student.id,
                            'parent_id': admission.payer_id.id,
                            'relation_type': admission.relation_type or 'guardian',
                        })
                line.write({
                    'student_id': student.id,
                    'is_waitlisted': False,
                })
                enrolled_any = True
                admission.message_post(
                    body=_(
                        'Student %s created with serial %s after fee payment.'
                    ) % (student.display_name, student.student_code)
                )

            still_pending = admission.student_line_ids.filtered(lambda l: not l.student_id)
            if still_pending:
                admission.write({
                    'state': 'waitlisted',
                    'waitlist_date': fields.Datetime.now(),
                })
            elif enrolled_any or admission.student_line_ids.mapped('student_id'):
                admission.write({
                    'state': 'done',
                    'waitlist_date': False,
                })
            elif waitlisted_any:
                admission.write({
                    'state': 'waitlisted',
                    'waitlist_date': fields.Datetime.now(),
                })
        return True

    def action_enroll_from_waitlist(self):
        waitlisted = self.filtered(lambda a: a.state == 'waitlisted').sorted(
            key=lambda a: (a.waitlist_date or fields.Datetime.now(), a.id)
        )
        for admission in waitlisted:
            pending = admission.student_line_ids.filtered(lambda l: not l.student_id)
            if not pending:
                continue
            can_try = pending.filtered(
                lambda l: not l.class_id or l.class_id.has_available_seat()
            )
            if not can_try:
                continue
            admission.write({'state': 'paid'})
            admission.action_convert_to_student()
        return True

    def action_request_refund(self):
        for admission in self:
            if admission.state not in ('paid', 'done', 'waitlisted'):
                raise UserError(_('Only paid/enrolled admissions can be refunded.'))
            invoices = admission.invoice_ids.filtered(
                lambda m: m.state == 'posted' and m.payment_state in ('paid', 'in_payment', 'partial')
            )
            if not invoices and admission.fee_order_ids:
                invoices = admission.fee_order_ids.invoice_ids.filtered(
                    lambda m: m.move_type == 'out_invoice' and m.state == 'posted'
                )
            if not invoices:
                raise UserError(_('No paid invoice found to refund.'))
            credit_notes = invoices._reverse_moves(default_values_list=[{
                'ref': _('Admission refund - %s') % admission.name,
            }] * len(invoices))
            if credit_notes:
                credit_notes.action_post()
                admission.refund_move_id = credit_notes[:1].id
            admission.state = 'refund_pending'
            admission.message_post(body=_('Refund credit note(s) created.'))
        return True

    def action_confirm_refund(self):
        for admission in self:
            if admission.state != 'refund_pending':
                raise UserError(_('Only refund-pending admissions can be confirmed as refunded.'))
            for student in admission.enrolled_student_ids.filtered(lambda s: s.state == 'enrolled'):
                student.action_withdraw()
        self.write({'state': 'refunded'})
        return True

    def action_withdraw(self):
        for admission in self:
            if admission.state not in ('paid', 'done', 'waitlisted', 'refund_pending'):
                raise UserError(_('Only paid/enrolled admissions can be withdrawn.'))
            if admission.state in ('paid', 'done', 'waitlisted') and admission._is_fee_fully_paid():
                admission.action_request_refund()
            for student in admission.enrolled_student_ids.filtered(lambda s: s.state == 'enrolled'):
                student.action_withdraw()
            if admission.state == 'refund_pending':
                continue
            admission.state = 'withdrawn'
            admission.message_post(body=_('Admission withdrawn.'))
        return True

    def action_cancel(self):
        for admission in self:
            if admission.state in ('done', 'refunded'):
                raise UserError(_('Use withdraw/refund for completed admissions.'))
        self.write({'state': 'cancelled'})
        return True

    def action_reset_draft(self):
        self.filtered(lambda a: a.state in ('cancelled', 'withdrawn')).write({'state': 'draft'})
        return True

    def action_view_sale_order(self):
        self.ensure_one()
        orders = self.fee_order_ids
        if not orders:
            raise UserError(_('No fee order linked to this admission.'))
        action = {
            'type': 'ir.actions.act_window',
            'name': _('Fee Orders'),
            'res_model': 'sale.order',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', orders.ids)],
        }
        if len(orders) == 1:
            action.update({'view_mode': 'form', 'res_id': orders.id})
        return action

    def action_view_subscription_orders(self):
        self.ensure_one()
        orders = self.subscription_order_ids
        if not orders:
            raise UserError(_('No optional subscriptions linked to this admission.'))
        action = {
            'type': 'ir.actions.act_window',
            'name': _('Optional Subscriptions'),
            'res_model': 'sale.order',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', orders.ids)],
            'context': {
                'default_school_admission_id': self.id,
                'default_school_fee_type': 'subscription',
            },
        }
        if len(orders) == 1:
            action.update({'view_mode': 'form', 'res_id': orders.id})
        return action

    def action_view_student(self):
        self.ensure_one()
        students = self.enrolled_student_ids
        if not students:
            raise UserError(_('No student linked yet.'))
        action = {
            'type': 'ir.actions.act_window',
            'name': _('Students'),
            'res_model': 'school.student',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', students.ids)],
        }
        if len(students) == 1:
            action.update({
                'view_mode': 'form',
                'res_id': students.id,
            })
        return action


class SchoolAdmissionStudent(models.Model):
    _name = 'school.admission.student'
    _description = 'Admission Student'
    _order = 'sequence, id'

    admission_id = fields.Many2one(
        'school.admission',
        required=True,
        ondelete='cascade',
        index=True,
    )
    sequence = fields.Integer(default=10)
    company_id = fields.Many2one(
        related='admission_id.company_id',
        store=True,
        readonly=True,
    )
    school_id = fields.Many2one(
        related='admission_id.school_id',
        store=True,
        readonly=True,
    )
    academic_year_id = fields.Many2one(
        related='admission_id.academic_year_id',
        store=True,
        readonly=True,
    )
    name = fields.Char(string='Student Name', required=True)
    image_1920 = fields.Image(
        string='Picture',
        max_width=1920,
        max_height=1920,
        required=True,
    )
    phone = fields.Char(string='Phone')
    email = fields.Char(string='Email')
    lang_id = fields.Many2one('res.lang', string='Language')
    birth_date = fields.Date(string='Birth Date')
    gender = fields.Selection(
        [
            ('male', 'Male'),
            ('female', 'Female'),
            ('other', 'Other'),
        ],
        string='Gender',
    )
    street = fields.Char(string='Street')
    street2 = fields.Char(string='Street2')
    city = fields.Char(string='City')
    zip = fields.Char(string='ZIP')
    state_id = fields.Many2one('res.country.state', string='State / Province')
    country_id = fields.Many2one('res.country', string='Country')
    grade_level_id = fields.Many2one(
        'school.grade.level',
        string='Grade Level',
        required=True,
        domain="[('school_id', '=', school_id)]",
    )
    class_id = fields.Many2one(
        'school.class',
        string='Class',
        domain="[('school_id', '=', school_id), ('grade_level_id', '=', grade_level_id)]",
    )
    currency_id = fields.Many2one(
        related='admission_id.currency_id',
        store=True,
        readonly=True,
    )
    grade_fee_id = fields.Many2one(
        'school.academic.year.grade.fee',
        string='Grade Fee Plan',
        compute='_compute_fee_amount',
        store=True,
    )
    optional_service_ids = fields.Many2many(
        'school.academic.year.optional.service',
        'school_admission_student_optional_rel',
        'admission_student_id',
        'optional_service_id',
        string='Optional Services',
        domain="[('grade_fee_id', '=', grade_fee_id)]",
        help='Optional services from the grade fee plan (bus, sport, etc.).',
    )
    fee_base_amount = fields.Monetary(
        string='Grade Fees',
        compute='_compute_fee_amount',
        store=True,
        currency_field='currency_id',
        help='Mandatory grade fees (excludes optional services).',
    )
    fee_optional_amount = fields.Monetary(
        string='Once Optional Total',
        compute='_compute_fee_amount',
        store=True,
        currency_field='currency_id',
        help='One-time optional services included on the admission fee order.',
    )
    fee_recurring_amount = fields.Monetary(
        string='Recurring Optional / Period',
        compute='_compute_fee_amount',
        store=True,
        currency_field='currency_id',
        help='Monthly/term optional services billed via subscription until year end.',
    )
    fee_amount = fields.Monetary(
        string='Admission Fee',
        compute='_compute_fee_amount',
        store=True,
        currency_field='currency_id',
        help='Grade fees + once optional services (excludes recurring subscriptions).',
    )
    responsible_partner_id = fields.Many2one(
        'res.partner',
        compute='_compute_responsible_partner_id',
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Child Contact',
        copy=False,
        domain="[('parent_id', '=', responsible_partner_id), ('is_company', '=', False)]",
        help='Existing child contact of the responsible. Leave empty to match a child of the '
             'responsible by name on submit, or to create a new contact under the responsible.',
    )
    student_id = fields.Many2one(
        'school.student',
        string='Student',
        copy=False,
    )
    sale_order_id = fields.Many2one(
        'sale.order',
        string='Fee Order',
        copy=False,
        readonly=True,
        index=True,
    )
    is_waitlisted = fields.Boolean(string='Waitlisted', copy=False)

    @api.depends(
        'admission_id.responsible_is_existing',
        'admission_id.existing_responsible_id',
        'admission_id.payer_id',
    )
    def _compute_responsible_partner_id(self):
        for line in self:
            admission = line.admission_id
            line.responsible_partner_id = (
                admission.existing_responsible_id if admission.responsible_is_existing
                else admission.payer_id
            )

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        partner = self.partner_id
        if not partner:
            return
        self.name = partner.name
        if partner.image_1920:
            self.image_1920 = partner.image_1920
        self.email = partner.email or self.email
        self.phone = partner.phone or partner.mobile or self.phone
        for field in ('street', 'street2', 'city', 'zip', 'state_id', 'country_id'):
            if partner[field]:
                self[field] = partner[field]
        if partner.lang:
            self.lang_id = self.env['res.lang'].search([('code', '=', partner.lang)], limit=1)
        student = self.env['school.student'].search([('partner_id', '=', partner.id)], limit=1)
        if student:
            self.birth_date = student.birth_date or self.birth_date
            if 'gender' in student._fields and student.gender:
                self.gender = student.gender

    def _find_existing_child_partner(self, payer, used):
        """Child contact of ``payer`` with the same name, not used by another line."""
        self.ensure_one()
        name = ' '.join((self.name or '').split()).casefold()
        if not payer or not name:
            return self.env['res.partner']
        return payer.child_ids.filtered(
            lambda p: not p.is_company
            and p not in used
            and ' '.join((p.name or '').split()).casefold() == name
        )[:1]

    @api.depends(
        'grade_level_id',
        'academic_year_id',
        'academic_year_id.grade_fee_ids',
        'academic_year_id.grade_fee_ids.grade_level_id',
        'academic_year_id.grade_fee_ids.amount_total',
        'optional_service_ids',
        'optional_service_ids.amount',
    )
    def _compute_fee_amount(self):
        for line in self:
            plan = line._get_grade_fee_plan()
            line.grade_fee_id = plan
            base = plan.amount_total if plan else 0.0
            if plan:
                selected = line.optional_service_ids.filtered(
                    lambda s, plan=plan: s.grade_fee_id == plan
                )
            else:
                selected = self.env['school.academic.year.optional.service']
            once = selected.filtered(lambda s: s.billing_period == 'once')
            recurring = selected.filtered(lambda s: s.billing_period in ('monthly', 'term'))
            optional_once = sum(once.mapped('amount'))
            optional_recurring = sum(recurring.mapped('amount'))
            line.fee_base_amount = base
            line.fee_optional_amount = optional_once
            line.fee_recurring_amount = optional_recurring
            line.fee_amount = base + optional_once

    def _get_grade_fee_plan(self):
        self.ensure_one()
        if not self.academic_year_id or not self.grade_level_id:
            return self.env['school.academic.year.grade.fee']
        return self.academic_year_id.grade_fee_ids.filtered(
            lambda g: g.grade_level_id == self.grade_level_id
        )[:1]

    def _sync_optional_services_to_grade_plan(self):
        """Drop optional services that do not belong to the current grade plan."""
        for line in self:
            plan = line._get_grade_fee_plan()
            allowed = (
                plan.optional_service_ids
                if plan else self.env['school.academic.year.optional.service']
            )
            stale = line.optional_service_ids - allowed
            if stale:
                line.with_context(skip_optional_sync=True).write({
                    'optional_service_ids': [(3, service.id) for service in stale],
                })

    @api.onchange('grade_level_id', 'academic_year_id')
    def _onchange_grade_level_optional_services(self):
        plan = self._get_grade_fee_plan()
        if not plan:
            self.optional_service_ids = [(5, 0, 0)]
            return
        self.optional_service_ids = self.optional_service_ids & plan.optional_service_ids

    def write(self, vals):
        res = super().write(vals)
        if self.env.context.get('skip_optional_sync'):
            return res
        if 'grade_level_id' in vals or 'admission_id' in vals:
            self._sync_optional_services_to_grade_plan()
        return res

    def _prepare_sale_order_line_vals_list(self, order, include_student_name=False):
        """Build admission SO lines: grade fees + once optionals only.

        Monthly/term optionals are billed via separate subscription orders.
        """
        self.ensure_one()
        plan = self.grade_fee_id or self._get_grade_fee_plan()
        if not plan:
            plan = self._get_grade_fee_plan()
        if not plan or not plan.fee_line_ids:
            raise UserError(
                _('No grade fee lines configured for student "%(student)s" '
                  '(grade "%(grade)s").')
                % {
                    'student': self.name,
                    'grade': self.grade_level_id.display_name,
                }
            )
        vals_list = []
        for fee_line in plan.fee_line_ids.sorted(key=lambda l: (l.sequence, l.id)):
            description = fee_line.name or fee_line.product_id.display_name
            if include_student_name and self.name:
                description = '%s — %s' % (description, self.name)
            line_vals = {
                'order_id': order.id,
                'product_id': fee_line.product_id.id,
                'product_uom_qty': 1.0,
                'price_unit': fee_line.amount,
                'name': description,
            }
            if fee_line.tax_ids:
                line_vals['tax_id'] = [(6, 0, fee_line.tax_ids.ids)]
            vals_list.append(line_vals)

        once_services = self.optional_service_ids.filtered(
            lambda s: s.grade_fee_id == plan and s.billing_period == 'once'
        ).sorted(key=lambda s: (s.sequence, s.id))
        for service in once_services:
            description = service.name or service.product_id.display_name
            if include_student_name and self.name:
                description = '%s — %s' % (description, self.name)
            vals_list.append({
                'order_id': order.id,
                'product_id': service.product_id.id,
                'product_uom_qty': 1.0,
                'price_unit': service.amount,
                'name': description,
            })
        return vals_list
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            admission = self.env['school.admission'].browse(vals.get('admission_id'))
            if admission:
                if not vals.get('street') and admission.street:
                    vals.setdefault('street', admission.street)
                    vals.setdefault('street2', admission.street2)
                    vals.setdefault('city', admission.city)
                    vals.setdefault('zip', admission.zip)
                    vals.setdefault('state_id', admission.state_id.id)
                    vals.setdefault('country_id', admission.country_id.id)
                if not vals.get('lang_id') and admission.lang_id:
                    vals['lang_id'] = admission.lang_id.id
                if not vals.get('phone') and admission.phone:
                    vals['phone'] = admission.phone
        return super().create(vals_list)

    @api.onchange('admission_id')
    def _onchange_admission_id(self):
        if self.admission_id and not self.street and self.admission_id.street:
            self.street = self.admission_id.street
            self.street2 = self.admission_id.street2
            self.city = self.admission_id.city
            self.zip = self.admission_id.zip
            self.state_id = self.admission_id.state_id
            self.country_id = self.admission_id.country_id
        if self.admission_id and not self.lang_id and self.admission_id.lang_id:
            self.lang_id = self.admission_id.lang_id
        if self.admission_id and not self.phone and self.admission_id.phone:
            self.phone = self.admission_id.phone

    def _prepare_partner_vals(self):
        self.ensure_one()
        admission = self.admission_id
        return {
            'name': self.name,
            'image_1920': self.image_1920,
            'email': self.email,
            'phone': self.phone,
            'street': self.street or admission.street,
            'street2': self.street2 or admission.street2,
            'city': self.city or admission.city,
            'zip': self.zip or admission.zip,
            'state_id': (self.state_id or admission.state_id).id,
            'country_id': (self.country_id or admission.country_id).id,
            'lang': (
                self.lang_id.code if self.lang_id
                else (admission.lang_id.code if admission.lang_id else False)
            ),
            'type': 'contact',
            'company_type': 'person',
            'comment': _('Admission %s') % admission.name,
        }

    def _next_student_serial(self):
        self.ensure_one()
        serial = self.env['ir.sequence'].next_by_code('school.student.serial')
        if not serial:
            raise UserError(_('Student serial sequence is not configured.'))
        return serial

    def _get_or_create_student(self):
        """Re-enroll the student already linked to the child contact, or create one."""
        self.ensure_one()
        Student = self.env['school.student']
        student = Student.with_context(active_test=False).search([
            ('partner_id', '=', self.partner_id.id),
            ('school_id', '=', self.school_id.id),
        ], limit=1) if self.partner_id else Student
        if not student:
            return Student.create(self._prepare_student_values())
        if student.state == 'enrolled':
            raise UserError(_(
                '%s is already enrolled in %s. Remove the line or withdraw the student first.'
            ) % (student.display_name, self.school_id.display_name))
        vals = self._prepare_student_values()
        vals.pop('student_code', None)
        vals.pop('partner_id', None)
        vals['active'] = True
        student.write(vals)
        return student

    def _prepare_student_values(self):
        self.ensure_one()
        return {
            'partner_id': self.partner_id.id,
            'school_id': self.school_id.id,
            'student_code': self._next_student_serial(),
            'grade_level_id': self.grade_level_id.id,
            'class_id': self.class_id.id if self.class_id else False,
            'state': 'enrolled',
            'admission_date': fields.Date.context_today(self),
        }


class SchoolAdmissionTag(models.Model):
    _name = 'school.admission.tag'
    _description = 'Admission Tag'

    name = fields.Char(required=True)
    color = fields.Integer()
