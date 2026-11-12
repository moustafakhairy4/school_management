# -*- coding: utf-8 -*-

from odoo import fields, models


class SchoolAttendanceSheet(models.Model):
    _inherit = 'school.attendance.sheet'

    def action_generate_lines(self):
        res = super().action_generate_lines()
        self._apply_approved_leaves()
        return res

    def _apply_approved_leaves(self):
        """Mark students as excused when an approved sick leave / absence request covers the date."""
        Request = self.env['school.parent.request']
        for sheet in self:
            lines = sheet.line_ids.filtered(lambda l: l.status == 'present')
            if not lines:
                continue
            requests = Request.search([
                ('student_id', 'in', lines.mapped('student_id').ids),
                ('request_type', 'in', ('sick_leave', 'absence')),
                ('state', '=', 'approved'),
                ('date_from', '<=', sheet.date),
                ('date_to', '>=', sheet.date),
            ])
            excused = requests.mapped('student_id')
            for line in lines.filtered(lambda l: l.student_id in excused):
                line.write({'status': 'excused', 'note': line.note or 'Approved leave request'})

    def action_confirm(self):
        res = super().action_confirm()
        self._notify_absent_parents()
        return res

    def _notify_absent_parents(self):
        template = self.env.ref(
            'school_management_academics.mail_template_absence_alert',
            raise_if_not_found=False,
        )
        if not template:
            return
        for line in self.mapped('line_ids').filtered(
            lambda l: l.status in ('absent', 'late') and not l.parents_notified
        ):
            if line.student_id.get_parents_with_email():
                template.send_mail(line.id)
                line.parents_notified = True


class SchoolAttendanceLine(models.Model):
    _inherit = 'school.attendance.line'

    parents_notified = fields.Boolean(readonly=True, copy=False)
