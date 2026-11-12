# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SchoolPromotionWizard(models.TransientModel):
    _name = 'school.promotion.wizard'
    _description = 'Year-end Promotion Wizard'
    _rec_name = 'school_id'

    school_id = fields.Many2one('school.school', required=True)
    source_year_id = fields.Many2one(
        'school.academic.year',
        string='From Year',
        required=True,
        domain="[('school_id', '=', school_id)]",
    )
    target_year_id = fields.Many2one(
        'school.academic.year',
        string='To Year',
        required=True,
        domain="[('school_id', '=', school_id), ('id', '!=', source_year_id)]",
    )
    class_ids = fields.Many2many(
        'school.class',
        string='Only These Classes',
        domain="[('school_id', '=', school_id)]",
        help='Leave empty to process every enrolled student of the source year. '
             'Classes are reused; students move between them.',
    )
    repeat_failed = fields.Boolean(
        string='Keep Back Failed Students',
        default=True,
        help='Students whose latest report card is not passed default to "Repeat".',
    )
    line_ids = fields.One2many('school.promotion.wizard.line', 'wizard_id', string='Students')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        year = self.env['school.academic.year'].browse(self.env.context.get('active_id'))
        if self.env.context.get('active_model') == 'school.academic.year' and year:
            res.setdefault('school_id', year.school_id.id)
            res.setdefault('source_year_id', year.id)
        return res

    def _next_grade(self, grade):
        grades = self.env['school.grade.level'].search(
            [('school_id', '=', grade.school_id.id)], order='sequence, id'
        )
        ids = grades.ids
        index = ids.index(grade.id) if grade.id in ids else -1
        if index == -1 or index + 1 >= len(ids):
            return self.env['school.grade.level']
        return grades[index + 1]

    def _students_for_source_year(self):
        """Enrolled students whose open history row is the source year."""
        open_rows = self.env['school.enrollment'].search([
            ('school_id', '=', self.school_id.id),
            ('academic_year_id', '=', self.source_year_id.id),
            ('result', '=', 'in_progress'),
        ])
        students = open_rows.mapped('student_id').filtered(lambda s: s.state == 'enrolled')
        if not students:
            classes = self.env['school.class'].search([
                ('school_id', '=', self.school_id.id),
                ('academic_year_id', '=', self.source_year_id.id),
            ])
            students = classes.mapped('student_ids').filtered(lambda s: s.state == 'enrolled')
        if self.class_ids:
            students = students.filtered(lambda s: s.class_id in self.class_ids)
        return students

    def _pick_class(self, student, grade, decision, seats_used):
        """Reuse an existing class of the grade. Do not require a class per year."""
        if (
            decision == 'repeat'
            and student.class_id
            and student.class_id.grade_level_id == grade
        ):
            return student.class_id
        classes = self.env['school.class'].search([
            ('school_id', '=', self.school_id.id),
            ('grade_level_id', '=', grade.id),
            ('id', '!=', student.class_id.id),
        ], order='code, id')
        for school_class in classes:
            used = seats_used.get(school_class.id, 0)
            if school_class.student_count + used < school_class.max_students:
                seats_used[school_class.id] = used + 1
                return school_class
        return self.env['school.class']

    def action_load_students(self):
        self.ensure_one()
        students = self._students_for_source_year()
        has_cards = 'school.report.card' in self.env
        seats_used = {}
        vals = []
        for student in students.sorted(lambda s: (s.class_id.name or '', s.name or '')):
            decision = 'promote'
            if self.repeat_failed and has_cards:
                last_card = self.env['school.report.card'].search([
                    ('student_id', '=', student.id),
                    ('academic_year_id', '=', self.source_year_id.id),
                    ('state', 'in', ('validated', 'published')),
                ], order='term_id desc', limit=1)
                if last_card and not last_card.is_passed:
                    decision = 'repeat'
            next_grade = self._next_grade(student.grade_level_id)
            if decision == 'promote' and not next_grade:
                decision = 'graduate'
            target_grade = {
                'promote': next_grade,
                'repeat': student.grade_level_id,
            }.get(decision, self.env['school.grade.level'])
            target_class = (
                self._pick_class(student, target_grade, decision, seats_used)
                if target_grade else False
            )
            vals.append((0, 0, {
                'student_id': student.id,
                'decision': decision,
                'target_grade_id': target_grade.id,
                'target_class_id': target_class.id if target_class else False,
            }))
        self.line_ids = [(5, 0, 0)] + vals
        return self._reopen()

    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_apply(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(_('Load the students first.'))
        missing = self.line_ids.filtered(
            lambda l: l.decision in ('promote', 'repeat') and not l.target_class_id
        )
        if missing:
            raise UserError(
                _('Choose a target class for: %s')
                % ', '.join(missing.mapped('student_id.name'))
            )
        result_map = {'promote': 'promoted', 'repeat': 'repeated'}
        for line in self.line_ids:
            student = line.student_id
            if line.decision == 'graduate':
                student.with_context(school_enrollment_result='graduated').write({
                    'class_id': False,
                })
                student.action_set_alumni()
            elif line.decision == 'leave':
                student.with_context(school_enrollment_result='withdrawn').write({
                    'class_id': False,
                    'state': 'withdrawn',
                })
            else:
                student.with_context(
                    school_enrollment_result=result_map[line.decision],
                    school_enrollment_year=self.target_year_id.id,
                ).write({
                    'grade_level_id': line.target_class_id.grade_level_id.id,
                    'class_id': line.target_class_id.id,
                })
                student._roll_enrollment(
                    self.target_year_id,
                    result_map[line.decision],
                )
                if line.decision == 'promote':
                    self._create_next_year_fee(student, line.target_grade_id)
            student.message_post(
                body=_('Year-end decision %(from)s → %(to)s: %(decision)s', **{
                    'from': self.source_year_id.name,
                    'to': self.target_year_id.name,
                    'decision': dict(line._fields['decision'].selection)[line.decision],
                })
            )
        return {'type': 'ir.actions.act_window_close'}

    def _create_next_year_fee(self, student, grade):
        """Bill the next academic year grade fee plan when a student is promoted."""
        self.ensure_one()
        year = self.target_year_id
        year._sync_grade_fee_plans()
        plan = year.grade_fee_ids.filtered(lambda g: g.grade_level_id == grade)[:1]
        if not plan or not plan.fee_line_ids:
            raise UserError(_(
                'Configure the %(year)s fee plan for grade %(grade)s '
                'before promoting %(student)s.'
            ) % {
                'year': year.display_name,
                'grade': grade.display_name if grade else '',
                'student': student.display_name,
            })
        SaleOrder = self.env['sale.order']
        existing = SaleOrder.search([
            ('school_student_id', '=', student.id),
            ('school_academic_year_id', '=', year.id),
            ('state', '!=', 'cancel'),
        ], limit=1)
        if existing:
            student.message_post(body=_(
                'Next year fee order %s already exists.'
            ) % existing.name)
            return existing

        payer = student.get_fee_payer()
        if not payer:
            raise UserError(_(
                'Student %s has no responsible to invoice for the next year fee.'
            ) % student.display_name)

        order_vals = {
            'partner_id': payer.id,
            'partner_invoice_id': payer.id,
            'client_order_ref': '%s — %s' % (student.name, year.name),
            'school_student_id': student.id,
            'school_academic_year_id': year.id,
        }
        if hasattr(SaleOrder, '_school_sale_order_extra_vals'):
            order_vals.update(SaleOrder._school_sale_order_extra_vals(payer))
        if plan.payment_term_id:
            order_vals['payment_term_id'] = plan.payment_term_id.id
        order = SaleOrder.create(order_vals)

        OrderLine = self.env['sale.order.line']
        for fee_line in plan.fee_line_ids.sorted(key=lambda line: (line.sequence, line.id)):
            description = '%s — %s' % (
                fee_line.name or fee_line.product_id.display_name,
                student.name,
            )
            line_vals = {
                'order_id': order.id,
                'product_id': fee_line.product_id.id,
                'product_uom_qty': 1.0,
                'price_unit': fee_line.amount,
                'name': description,
            }
            if fee_line.tax_ids:
                line_vals['tax_id'] = [(6, 0, fee_line.tax_ids.ids)]
            line = OrderLine.create(line_vals)
            line.write({
                'name': description,
                'price_unit': fee_line.amount,
            })
        order.with_context(skip_order_confirmation_mail=True).action_confirm()
        student.message_post(body=_(
            'Next year fee order %(order)s created for %(year)s / %(grade)s. '
            'Invoice address: %(payer)s.'
        ) % {
            'order': order.name,
            'year': year.display_name,
            'grade': grade.display_name,
            'payer': payer.display_name,
        })
        return order


class SchoolPromotionWizardLine(models.TransientModel):
    _name = 'school.promotion.wizard.line'
    _description = 'Promotion Wizard Line'
    _rec_name = 'student_id'

    wizard_id = fields.Many2one('school.promotion.wizard', required=True, ondelete='cascade')
    student_id = fields.Many2one('school.student', required=True)
    current_class_id = fields.Many2one(related='student_id.class_id', string='Current Class')
    decision = fields.Selection(
        [
            ('promote', 'Promote'),
            ('repeat', 'Repeat'),
            ('graduate', 'Graduate'),
            ('leave', 'Leaving School'),
        ],
        required=True,
        default='promote',
    )
    target_grade_id = fields.Many2one('school.grade.level', string='Target Grade')
    target_class_id = fields.Many2one(
        'school.class',
        string='Target Class',
        domain="[('school_id', '=', parent.school_id), ('grade_level_id', '=', target_grade_id)]",
    )
