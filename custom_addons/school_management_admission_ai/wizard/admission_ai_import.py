# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SchoolAdmissionAiImportWizard(models.TransientModel):
    _name = 'school.admission.ai.import.wizard'
    _description = 'Admission AI Student Import'
    _rec_name = 'admission_id'

    admission_id = fields.Many2one(
        'school.admission',
        required=True,
        ondelete='cascade',
    )
    school_id = fields.Many2one(
        related='admission_id.school_id',
        store=True,
        readonly=True,
    )
    attachment_ids = fields.Many2many(
        'ir.attachment',
        'school_admission_ai_wizard_attachment_rel',
        'wizard_id',
        'attachment_id',
        string='Documents',
        required=True,
        help='PDF, text, or image/screenshot. Images use the Ollama vision model.',
    )
    replace_existing = fields.Boolean(
        string='Replace existing student lines',
        help='If checked, existing admission student lines are removed before apply.',
    )
    summary = fields.Char(compute='_compute_summary')
    line_ids = fields.One2many(
        'school.admission.ai.import.line',
        'wizard_id',
        string='Students',
    )
    state = fields.Selection(
        [
            ('upload', 'Upload'),
            ('preview', 'Preview'),
        ],
        default='upload',
        required=True,
    )

    @api.depends('line_ids')
    def _compute_summary(self):
        for wizard in self:
            count = len(wizard.line_ids)
            if not count:
                wizard.summary = _('No students extracted yet.')
            elif count == 1:
                wizard.summary = _('Found 1 student. Review fields, then Apply.')
            else:
                wizard.summary = _('Found %s students. Review fields, then Apply.') % count

    def action_extract(self):
        self.ensure_one()
        if self.admission_id.state != 'draft':
            raise UserError(_('AI import is only allowed on draft admissions.'))
        if not self.attachment_ids:
            raise UserError(_('Upload at least one document.'))

        # Bind attachments to this wizard for storage consistency
        self.attachment_ids.write({
            'res_model': self._name,
            'res_id': self.id,
        })
        self._copy_attachments_to_admission()

        service = self.env['school.admission.ai.service']
        students, _raw_text, _response = service.extract_students_from_attachments(
            self.attachment_ids,
            school=self.school_id,
        )
        lines = [(5, 0, 0)]
        for student in students:
            lines.append((0, 0, service.map_student_vals(student, self.school_id)))
        self.write({
            'line_ids': lines,
            'state': 'preview',
        })
        return self._reopen()

    def _copy_attachments_to_admission(self):
        """Persist wizard documents on the admission attachment box."""
        self.ensure_one()
        admission = self.admission_id
        Attachment = self.env['ir.attachment']
        existing = Attachment.search([
            ('res_model', '=', admission._name),
            ('res_id', '=', admission.id),
        ])
        existing_keys = {
            (att.checksum, att.name)
            for att in existing
            if att.checksum
        }
        copied_count = 0
        for att in self.attachment_ids:
            key = (att.checksum, att.name)
            if att.checksum and key in existing_keys:
                continue
            att.copy({
                'res_model': admission._name,
                'res_id': admission.id,
            })
            copied_count += 1
            if att.checksum:
                existing_keys.add(key)
        if copied_count:
            admission.message_post(
                body=_('Copied %s document(s) from AI import to admission attachments.')
                % copied_count,
            )

    def action_back_to_upload(self):
        self.ensure_one()
        self.state = 'upload'
        return self._reopen()

    def action_apply(self):
        self.ensure_one()
        if self.admission_id.state != 'draft':
            raise UserError(_('AI import is only allowed on draft admissions.'))
        if not self.line_ids:
            raise UserError(_('No student lines to apply. Run Extract with AI first.'))

        missing = []
        for line in self.line_ids:
            problems = []
            if not line.name:
                problems.append(_('name'))
            if not line.grade_level_id:
                problems.append(_('grade'))
            if not line.image_1920:
                problems.append(_('picture'))
            if problems:
                missing.append('%s (%s)' % (line.name or _('Unnamed'), ', '.join(problems)))
        if missing:
            raise UserError(
                _('Each student needs name, grade level and picture before apply:\n- %s')
                % '\n- '.join(missing)
            )

        admission = self.admission_id
        if self.replace_existing:
            admission.student_line_ids.unlink()

        sequence = max(admission.student_line_ids.mapped('sequence') or [0]) + 10
        for line in self.line_ids:
            admission.write({
                'student_line_ids': [(0, 0, {
                    'sequence': sequence,
                    'name': line.name,
                    'image_1920': line.image_1920,
                    'phone': line.phone,
                    'email': line.email,
                    'lang_id': line.lang_id.id,
                    'birth_date': line.birth_date,
                    'gender': line.gender,
                    'street': line.street,
                    'street2': line.street2,
                    'city': line.city,
                    'zip': line.zip,
                    'state_id': line.state_id.id,
                    'country_id': line.country_id.id,
                    'grade_level_id': line.grade_level_id.id,
                })],
            })
            sequence += 10
            if line.notes:
                note = (admission.notes or '')
                addition = _('AI import note for %s: %s') % (line.name, line.notes)
                admission.notes = ('%s\n%s' % (note, addition)).strip() if note else addition

        admission.message_post(
            body=_('Imported %s student line(s) via AI document intake.')
            % len(self.line_ids)
        )
        return {'type': 'ir.actions.act_window_close'}

    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }


class SchoolAdmissionAiImportLine(models.TransientModel):
    _name = 'school.admission.ai.import.line'
    _description = 'Admission AI Import Student Line'
    _order = 'id'

    wizard_id = fields.Many2one(
        'school.admission.ai.import.wizard',
        required=True,
        ondelete='cascade',
    )
    school_id = fields.Many2one(related='wizard_id.school_id', readonly=True)
    name = fields.Char(string='Student Name', required=True)
    image_1920 = fields.Image(
        string='Picture',
        max_width=1920,
        max_height=1920,
    )
    phone = fields.Char()
    email = fields.Char()
    lang_id = fields.Many2one('res.lang', string='Language')
    birth_date = fields.Date()
    gender = fields.Selection(
        [
            ('male', 'Male'),
            ('female', 'Female'),
            ('other', 'Other'),
        ],
    )
    street = fields.Char()
    street2 = fields.Char()
    city = fields.Char()
    zip = fields.Char()
    state_id = fields.Many2one('res.country.state', string='State / Province')
    country_id = fields.Many2one('res.country', string='Country')
    grade_level_id = fields.Many2one(
        'school.grade.level',
        string='Grade Level',
        domain="[('school_id', '=', school_id)]",
    )
    notes = fields.Char(string='AI Notes')

    @api.onchange('country_id')
    def _onchange_country_id(self):
        if self.state_id and self.state_id.country_id != self.country_id:
            self.state_id = False
