# -*- coding: utf-8 -*-

from datetime import datetime, time

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError


def _float_to_time(value):
    hours = int(value)
    minutes = min(int(round((value - hours) * 60)), 59)
    return time(min(hours, 23), minutes)


class SchoolActivitySession(models.Model):
    _name = 'school.activity.session'
    _description = 'Activity Session'
    _order = 'date, hour_from'
    _check_company_auto = True

    name = fields.Char(compute='_compute_name', store=True)
    activity_id = fields.Many2one('school.activity', required=True, ondelete='cascade', check_company=True)
    school_id = fields.Many2one(related='activity_id.school_id', store=True, readonly=True)
    company_id = fields.Many2one(related='activity_id.company_id', store=True, readonly=True, index=True)
    date = fields.Date(required=True)
    hour_from = fields.Float(required=True)
    hour_to = fields.Float(required=True)
    start = fields.Datetime(compute='_compute_datetimes', store=True)
    stop = fields.Datetime(compute='_compute_datetimes', store=True)
    location = fields.Char()
    coach_ids = fields.Many2many(related='activity_id.coach_ids', readonly=True)
    state = fields.Selection(
        [
            ('planned', 'Planned'),
            ('done', 'Done'),
            ('cancelled', 'Cancelled'),
        ],
        default='planned',
        required=True,
    )
    attendance_ids = fields.One2many('school.activity.attendance', 'session_id', string='Attendance')
    present_count = fields.Integer(compute='_compute_present_count')
    notes = fields.Text()

    @api.depends('activity_id.name', 'date')
    def _compute_name(self):
        for session in self:
            session.name = '%s - %s' % (session.activity_id.name or '', session.date or '')

    @api.depends('date', 'hour_from', 'hour_to')
    def _compute_datetimes(self):
        tz = pytz.timezone(self.env.user.tz or 'UTC')
        for session in self:
            if not session.date:
                session.start = session.stop = False
                continue
            for field_name, value in (('start', session.hour_from), ('stop', session.hour_to)):
                local = tz.localize(datetime.combine(session.date, _float_to_time(value)))
                session[field_name] = local.astimezone(pytz.utc).replace(tzinfo=None)

    @api.depends('attendance_ids.status')
    def _compute_present_count(self):
        for session in self:
            session.present_count = len(
                session.attendance_ids.filtered(lambda a: a.status in ('present', 'late'))
            )

    def action_load_attendance(self):
        Attendance = self.env['school.activity.attendance']
        for session in self:
            existing = session.attendance_ids.mapped('registration_id')
            registrations = session.activity_id.registration_ids.filtered(
                lambda r: r.state == 'confirmed' and r not in existing
            )
            Attendance.create([
                {'session_id': session.id, 'registration_id': registration.id}
                for registration in registrations
            ])
        return True

    def action_done(self):
        for session in self:
            if not session.attendance_ids:
                session.action_load_attendance()
            if not session.attendance_ids:
                raise UserError(_('Nobody is registered for "%s" yet.') % session.activity_id.name)
        self.write({'state': 'done'})
        return True

    def action_cancel(self):
        self.write({'state': 'cancelled'})
        return True


class SchoolActivityAttendance(models.Model):
    _name = 'school.activity.attendance'
    _description = 'Activity Session Attendance'
    _rec_name = 'registration_id'
    _order = 'session_id, student_id'

    session_id = fields.Many2one('school.activity.session', required=True, ondelete='cascade')
    registration_id = fields.Many2one('school.activity.registration', required=True, ondelete='cascade')
    student_id = fields.Many2one(related='registration_id.student_id', store=True, readonly=True)
    activity_id = fields.Many2one(related='session_id.activity_id', store=True, readonly=True)
    date = fields.Date(related='session_id.date', store=True, readonly=True)
    company_id = fields.Many2one(related='session_id.company_id', store=True, readonly=True)
    status = fields.Selection(
        [
            ('present', 'Present'),
            ('late', 'Late'),
            ('absent', 'Absent'),
            ('excused', 'Excused'),
        ],
        default='present',
        required=True,
    )
    note = fields.Char()

    _sql_constraints = [
        (
            'session_registration_uniq',
            'unique(session_id, registration_id)',
            'A student can appear only once per session.',
        ),
    ]
