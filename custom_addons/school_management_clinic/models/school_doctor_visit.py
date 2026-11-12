# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class SchoolDoctorVisit(models.Model):
    _name = 'school.doctor.visit'
    _description = 'School Doctor Visit'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'visit_date desc, id desc'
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
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    doctor_id = fields.Many2one(
        'school.doctor',
        required=True,
        tracking=True,
        check_company=True,
        domain="[('school_id', '=', school_id)]",
    )
    student_id = fields.Many2one(
        'school.student',
        required=True,
        tracking=True,
        check_company=True,
        domain="[('school_id', '=', school_id)]",
    )
    class_id = fields.Many2one(
        related='student_id.class_id',
        store=True,
        readonly=True,
    )
    visit_date = fields.Datetime(
        required=True,
        default=fields.Datetime.now,
        tracking=True,
    )
    reason = fields.Char(required=True, tracking=True)
    medical_alert = fields.Char(related='student_id.medical_alert', string='Medical Alert')
    temperature = fields.Float(string='Temperature (°C)', digits=(4, 1))
    outcome = fields.Selection(
        [
            ('back_to_class', 'Returned to Class'),
            ('observation', 'Kept Under Observation'),
            ('sent_home', 'Sent Home / Picked Up'),
            ('hospital', 'Referred to Hospital'),
        ],
        default='back_to_class',
        tracking=True,
    )
    notify_parents = fields.Boolean(default=True, help='Email the parents when the visit is completed.')
    parent_notified = fields.Boolean(copy=False, readonly=True)
    diagnosis = fields.Text()
    treatment_notes = fields.Text(string='Treatment / Notes')
    location_id = fields.Many2one(
        'stock.location',
        string='Consume From',
        domain="[('usage', '=', 'internal'), ('company_id', 'in', [company_id, False])]",
        help='Stock location used when medical products are consumed.',
        check_company=True,
    )
    line_ids = fields.One2many(
        'school.doctor.visit.line',
        'visit_id',
        string='Consumed Products',
        copy=True,
    )
    scrap_ids = fields.One2many(
        'stock.scrap',
        'school_doctor_visit_id',
        string='Stock Consumptions',
        copy=False,
    )
    scrap_count = fields.Integer(compute='_compute_scrap_count')
    product_line_count = fields.Integer(compute='_compute_product_line_count')
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('confirmed', 'Confirmed'),
            ('done', 'Done'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        required=True,
        tracking=True,
    )

    @api.depends('scrap_ids')
    def _compute_scrap_count(self):
        for visit in self:
            visit.scrap_count = len(visit.scrap_ids)

    @api.depends('line_ids')
    def _compute_product_line_count(self):
        for visit in self:
            visit.product_line_count = len(visit.line_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('school.doctor.visit') or _('New')
        return super().create(vals_list)

    @api.onchange('school_id')
    def _onchange_school_id(self):
        if self.doctor_id and self.doctor_id.school_id != self.school_id:
            self.doctor_id = False
        if self.student_id and self.student_id.school_id != self.school_id:
            self.student_id = False

    @api.onchange('doctor_id')
    def _onchange_doctor_id(self):
        if self.doctor_id:
            self.school_id = self.doctor_id.school_id
            if self.doctor_id.stock_location_id:
                self.location_id = self.doctor_id.stock_location_id

    @api.onchange('student_id')
    def _onchange_student_id(self):
        if self.student_id and not self.school_id:
            self.school_id = self.student_id.school_id

    @api.constrains('doctor_id', 'student_id', 'school_id')
    def _check_school_consistency(self):
        for visit in self:
            if visit.doctor_id.school_id != visit.school_id:
                raise ValidationError(_('Doctor must belong to the visit school.'))
            if visit.student_id.school_id != visit.school_id:
                raise ValidationError(_('Student must belong to the visit school.'))

    def action_confirm(self):
        for visit in self:
            if visit.state != 'draft':
                raise UserError(_('Only draft visits can be confirmed.'))
        self.write({'state': 'confirmed'})
        return True

    def action_done(self):
        """Complete the visit and consume medical products from stock."""
        for visit in self:
            if visit.state not in ('draft', 'confirmed'):
                raise UserError(_('Only draft/confirmed visits can be completed.'))
            visit._consume_products()
        self.write({'state': 'done'})
        self._notify_parents()
        return True

    def _notify_parents(self):
        template = self.env.ref(
            'school_management_clinic.mail_template_clinic_visit', raise_if_not_found=False
        )
        if not template:
            return
        for visit in self.filtered(lambda v: v.notify_parents and not v.parent_notified):
            if not visit.student_id.get_parents_with_email():
                continue
            template.send_mail(visit.id)
            visit.parent_notified = True

    def action_cancel(self):
        for visit in self:
            if visit.state == 'done' and visit.scrap_ids.filtered(lambda s: s.state == 'done'):
                raise UserError(
                    _('Cannot cancel a visit with completed stock consumptions. '
                      'Reverse inventory separately if needed.')
                )
        self.write({'state': 'cancelled'})
        return True

    def action_reset_draft(self):
        self.filtered(lambda v: v.state == 'cancelled').write({'state': 'draft'})
        return True

    def _get_consume_location(self):
        self.ensure_one()
        location = self.location_id or self.doctor_id.stock_location_id
        if location:
            return location
        warehouse = self.env['stock.warehouse'].search(
            [('company_id', '=', self.company_id.id)],
            limit=1,
        )
        if not warehouse:
            raise UserError(
                _('No stock warehouse found for company %s. '
                  'Configure a clinic stock location on the doctor or visit.')
                % self.company_id.display_name
            )
        return warehouse.lot_stock_id

    def _consume_products(self):
        """Create and validate stock scraps for storable/consumable products."""
        self.ensure_one()
        Scrap = self.env['stock.scrap']
        location = False
        for line in self.line_ids:
            if line.scrap_id and line.scrap_id.state == 'done':
                continue
            if line.product_id.type == 'service':
                line.consumed = True
                continue
            if line.quantity <= 0:
                raise UserError(
                    _('Quantity for product "%s" must be greater than zero.')
                    % line.product_id.display_name
                )
            if not location:
                location = self._get_consume_location()
            scrap_vals = {
                'product_id': line.product_id.id,
                'scrap_qty': line.quantity,
                'product_uom_id': line.uom_id.id,
                'company_id': self.company_id.id,
                'location_id': location.id,
                'origin': self.name,
                'school_doctor_visit_id': self.id,
            }
            if line.lot_id:
                scrap_vals['lot_id'] = line.lot_id.id
            scrap = Scrap.create(scrap_vals)
            scrap.do_scrap()
            line.write({
                'scrap_id': scrap.id,
                'consumed': True,
            })
        if self.line_ids:
            self.message_post(
                body=_('Medical products consumed from stock for visit %s.') % self.name
            )

    def action_view_scraps(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Stock Consumptions'),
            'res_model': 'stock.scrap',
            'view_mode': 'tree,form',
            'domain': [('school_doctor_visit_id', '=', self.id)],
            'context': {'default_school_doctor_visit_id': self.id},
        }


class SchoolDoctorVisitLine(models.Model):
    _name = 'school.doctor.visit.line'
    _description = 'Doctor Visit Consumed Product'
    _rec_name = 'product_id'
    _order = 'id'

    visit_id = fields.Many2one(
        'school.doctor.visit',
        required=True,
        ondelete='cascade',
    )
    company_id = fields.Many2one(
        related='visit_id.company_id',
        store=True,
        readonly=True,
    )
    product_id = fields.Many2one(
        'product.product',
        required=True,
        domain="['|', ('is_school_medical_supply', '=', True), "
               "('type', 'in', ('product', 'consu', 'service'))]",
        check_company=True,
    )
    product_type = fields.Selection(related='product_id.type', readonly=True)
    quantity = fields.Float(required=True, default=1.0, digits='Product Unit of Measure')
    uom_id = fields.Many2one(
        'uom.uom',
        string='Unit of Measure',
        required=True,
    )
    lot_id = fields.Many2one(
        'stock.lot',
        string='Lot/Serial',
        domain="[('product_id', '=', product_id)]",
        check_company=True,
    )
    scrap_id = fields.Many2one('stock.scrap', string='Stock Consumption', copy=False)
    consumed = fields.Boolean(copy=False)
    note = fields.Char()

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('product_id') and not vals.get('uom_id'):
                product = self.env['product.product'].browse(vals['product_id'])
                vals['uom_id'] = product.uom_id.id
        return super().create(vals_list)

    @api.constrains('quantity')
    def _check_quantity(self):
        for line in self:
            if line.quantity <= 0:
                raise ValidationError(_('Consumed quantity must be greater than zero.'))
