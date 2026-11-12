# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolActivityEvent(models.Model):
    _name = 'school.activity.event'
    _description = 'Competition / Match / Performance'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    activity_id = fields.Many2one('school.activity', required=True, ondelete='cascade', check_company=True)
    school_id = fields.Many2one(related='activity_id.school_id', store=True, readonly=True)
    company_id = fields.Many2one(related='activity_id.company_id', store=True, readonly=True, index=True)
    event_type = fields.Selection(
        [
            ('match', 'Match / Game'),
            ('tournament', 'Tournament'),
            ('performance', 'Performance / Show'),
            ('exhibition', 'Exhibition / Fair'),
        ],
        default='match',
        required=True,
    )
    date = fields.Datetime(required=True, default=fields.Datetime.now)
    venue = fields.Char()
    is_home = fields.Boolean(string='Home Event', default=True)
    opponent = fields.Char(help='Opposing school / team or organizer.')
    participant_ids = fields.Many2many(
        'school.student',
        string='Squad / Participants',
        domain="[('id', 'in', eligible_student_ids)]",
    )
    eligible_student_ids = fields.Many2many('school.student', compute='_compute_eligible_student_ids')
    result = fields.Selection(
        [
            ('pending', 'Not Played Yet'),
            ('win', 'Win'),
            ('draw', 'Draw'),
            ('loss', 'Loss'),
            ('placed', 'Placed / Ranked'),
            ('participated', 'Participated'),
        ],
        default='pending',
        required=True,
        tracking=True,
    )
    score = fields.Char(help='e.g. 3 - 1, or 2nd place out of 12')
    notes = fields.Text()
    achievement_ids = fields.One2many('school.activity.achievement', 'event_id', string='Awards')

    @api.depends('activity_id.registration_ids.state')
    def _compute_eligible_student_ids(self):
        for event in self:
            event.eligible_student_ids = event.activity_id.registration_ids.filtered(
                lambda r: r.state == 'confirmed'
            ).mapped('student_id')

    @api.constrains('participant_ids', 'activity_id')
    def _check_participants(self):
        for event in self:
            outsiders = event.participant_ids - event.activity_id.registration_ids.filtered(
                lambda r: r.state == 'confirmed'
            ).mapped('student_id')
            if outsiders:
                raise ValidationError(
                    _('Not confirmed members of %(activity)s: %(names)s',
                      activity=event.activity_id.name, names=', '.join(outsiders.mapped('name')))
                )


class SchoolActivityAchievement(models.Model):
    _name = 'school.activity.achievement'
    _description = 'Student Achievement / Award'
    _order = 'date desc, id desc'

    student_id = fields.Many2one('school.student', required=True, ondelete='cascade')
    activity_id = fields.Many2one('school.activity', ondelete='set null')
    event_id = fields.Many2one('school.activity.event', ondelete='set null')
    company_id = fields.Many2one(related='student_id.company_id', store=True, readonly=True)
    name = fields.Char(string='Title', required=True, help='e.g. Regional champion, MVP, Best soloist')
    award = fields.Selection(
        [
            ('gold', 'Gold / 1st'),
            ('silver', 'Silver / 2nd'),
            ('bronze', 'Bronze / 3rd'),
            ('certificate', 'Certificate'),
            ('trophy', 'Trophy'),
            ('other', 'Other'),
        ],
        default='certificate',
        required=True,
    )
    date = fields.Date(default=fields.Date.context_today, required=True)
    description = fields.Text()

    @api.onchange('event_id')
    def _onchange_event_id(self):
        if self.event_id:
            self.activity_id = self.event_id.activity_id
            self.date = fields.Date.to_date(self.event_id.date)
