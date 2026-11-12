# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SchoolTimetable(models.Model):
    _name = 'school.timetable'
    _description = 'Class Timetable'
    _order = 'name'
    _check_company_auto = True

    name = fields.Char(required=True)
    school_id = fields.Many2one(
        'school.school',
        required=True,
        ondelete='cascade',
        check_company=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    class_id = fields.Many2one(
        'school.class',
        required=True,
        ondelete='cascade',
        check_company=True,
        domain="[('school_id', '=', school_id)]",
    )
    academic_year_id = fields.Many2one(
        related='class_id.academic_year_id',
        store=True,
        readonly=True,
    )
    active = fields.Boolean(default=True)
    line_ids = fields.One2many('school.timetable.line', 'timetable_id', string='Slots')
    line_count = fields.Integer(compute='_compute_line_count')

    @api.depends('line_ids')
    def _compute_line_count(self):
        for timetable in self:
            timetable.line_count = len(timetable.line_ids)

    @api.onchange('class_id')
    def _onchange_class_id(self):
        if self.class_id:
            self.school_id = self.class_id.school_id
            if not self.name:
                self.name = 'Timetable - %s' % self.class_id.name


class SchoolTimetableLine(models.Model):
    _name = 'school.timetable.line'
    _description = 'Timetable Slot'
    _rec_name = 'subject_id'
    _order = 'day_of_week, hour_from, id'

    timetable_id = fields.Many2one(
        'school.timetable',
        required=True,
        ondelete='cascade',
    )
    class_id = fields.Many2one(
        related='timetable_id.class_id',
        store=True,
        readonly=True,
    )
    school_id = fields.Many2one(
        related='timetable_id.school_id',
        store=True,
        readonly=True,
    )
    day_of_week = fields.Selection(
        [
            ('0', 'Monday'),
            ('1', 'Tuesday'),
            ('2', 'Wednesday'),
            ('3', 'Thursday'),
            ('4', 'Friday'),
            ('5', 'Saturday'),
            ('6', 'Sunday'),
        ],
        required=True,
    )
    hour_from = fields.Float(required=True, string='From')
    hour_to = fields.Float(required=True, string='To')
    subject_id = fields.Many2one(
        'school.subject',
        required=True,
        domain="[('school_id', '=', school_id)]",
    )
    teacher_id = fields.Many2one(
        'school.teacher',
        required=True,
        domain="[('school_id', '=', school_id)]",
    )
    assignment_id = fields.Many2one(
        'school.teaching.assignment',
        string='Teaching Assignment',
        domain="[('class_id', '=', class_id)]",
    )
    room = fields.Char()

    @api.onchange('assignment_id')
    def _onchange_assignment_id(self):
        if self.assignment_id:
            self.subject_id = self.assignment_id.subject_id
            self.teacher_id = self.assignment_id.teacher_id

    @api.onchange('subject_id', 'class_id')
    def _onchange_subject_class(self):
        if self.subject_id and self.class_id:
            assignment = self.env['school.teaching.assignment'].search([
                ('class_id', '=', self.class_id.id),
                ('subject_id', '=', self.subject_id.id),
            ], limit=1)
            if assignment:
                self.assignment_id = assignment
                self.teacher_id = assignment.teacher_id

    @api.constrains('hour_from', 'hour_to')
    def _check_hours(self):
        for line in self:
            if line.hour_to <= line.hour_from:
                raise ValidationError('Timetable end time must be after start time.')

    def _overlap_domain(self):
        self.ensure_one()
        return [
            ('id', '!=', self.id),
            ('timetable_id.active', '=', True),
            ('timetable_id.academic_year_id', '=', self.timetable_id.academic_year_id.id),
            ('day_of_week', '=', self.day_of_week),
            ('hour_from', '<', self.hour_to),
            ('hour_to', '>', self.hour_from),
        ]

    @api.constrains('day_of_week', 'hour_from', 'hour_to', 'teacher_id', 'room', 'timetable_id')
    def _check_conflicts(self):
        for line in self.filtered(lambda l: l.timetable_id.active):
            domain = line._overlap_domain()
            clash = self.search(domain + [('class_id', '=', line.class_id.id)], limit=1)
            if clash:
                raise ValidationError(
                    'Class "%s" already has "%s" in an overlapping slot.'
                    % (line.class_id.name, clash.subject_id.name)
                )
            clash = self.search(domain + [('teacher_id', '=', line.teacher_id.id)], limit=1)
            if clash:
                raise ValidationError(
                    'Teacher "%s" is already teaching class "%s" in an overlapping slot.'
                    % (line.teacher_id.name, clash.class_id.name)
                )
            if line.room:
                clash = self.search(domain + [('room', '=ilike', line.room)], limit=1)
                if clash:
                    raise ValidationError(
                        'Room "%s" is already booked by class "%s" in an overlapping slot.'
                        % (line.room, clash.class_id.name)
                    )
