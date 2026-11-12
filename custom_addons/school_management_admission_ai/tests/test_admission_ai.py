# -*- coding: utf-8 -*-

import base64
import json
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

_TEST_IMAGE = (
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQ'
    'AAAABJRU5ErkJggg=='
)


@tagged('post_install', '-at_install')
class TestSchoolAdmissionAi(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school = cls.env['school.school'].create({
            'name': 'AI Admission School',
            'code': 'AI-ADM',
        })
        cls.grade = cls.env['school.grade.level'].create({
            'name': 'Grade 3',
            'code': 'G3',
            'school_id': cls.school.id,
        })
        cls.admission = cls.env['school.admission'].create({
            'school_id': cls.school.id,
            'contact_name': 'Parent AI',
            'relation_type': 'father',
            'email_from': 'parent.ai@example.com',
            'phone': '+201111111111',
            'street': '1 Test Street',
            'student_line_ids': [],
        })

    def _make_txt_attachment(self, text, name='students.txt'):
        return self.env['ir.attachment'].create({
            'name': name,
            'type': 'binary',
            'mimetype': 'text/plain',
            'datas': base64.b64encode(text.encode('utf-8')),
        })

    def test_extract_text_from_txt_attachment(self):
        attachment = self._make_txt_attachment(
            'Student: Ada Lovelace\nBirth date: 2015-06-01\nGrade: Grade 3'
        )
        text = self.env['school.admission.ai.service'].extract_text_from_attachments(
            attachment
        )
        self.assertIn('Ada Lovelace', text)

    def test_parse_students_json(self):
        service = self.env['school.admission.ai.service']
        payload = {
            'students': [
                {
                    'name': 'Ada Lovelace',
                    'birth_date': '2015-06-01',
                    'gender': 'female',
                }
            ]
        }
        students = service._parse_students_json(json.dumps(payload))
        self.assertEqual(len(students), 1)
        self.assertEqual(students[0]['name'], 'Ada Lovelace')

    def test_map_student_vals_leaves_grade_empty(self):
        service = self.env['school.admission.ai.service']
        vals = service.map_student_vals(
            {
                'name': 'Ada Lovelace',
                'birth_date': '2015-06-01',
                'gender': 'female',
                'city': 'Cairo',
            },
            self.school,
        )
        self.assertEqual(vals['name'], 'Ada Lovelace')
        self.assertNotIn('grade_level_id', vals)
        self.assertEqual(vals['gender'], 'female')
        self.assertEqual(str(vals['birth_date']), '2015-06-01')

    def test_wizard_extract_and_apply_with_mocked_ollama(self):
        attachment = self._make_txt_attachment(
            'Child Name: Ada Lovelace\nDOB: 2015-06-01\nGrade: Grade 3'
        )
        wizard = self.env['school.admission.ai.import.wizard'].create({
            'admission_id': self.admission.id,
            'attachment_ids': [(6, 0, attachment.ids)],
        })
        fake_response = {
            'message': {
                'content': json.dumps({
                    'students': [{
                        'name': 'Ada Lovelace',
                        'birth_date': '2015-06-01',
                        'gender': 'female',
                        'city': 'Cairo',
                    }]
                })
            }
        }
        with patch.object(
            type(self.env['school.admission.ai.service']),
            '_http_post_json',
            return_value=fake_response,
        ):
            wizard.action_extract()

        self.assertEqual(wizard.state, 'preview')
        self.assertEqual(len(wizard.line_ids), 1)
        line = wizard.line_ids
        self.assertEqual(line.name, 'Ada Lovelace')
        self.assertFalse(
            line.grade_level_id,
            'AI extract should leave grade level empty for manual selection',
        )
        admission_attachments = self.env['ir.attachment'].search([
            ('res_model', '=', 'school.admission'),
            ('res_id', '=', self.admission.id),
            ('name', '=', attachment.name),
        ])
        self.assertTrue(
            admission_attachments,
            'AI extract should copy documents onto the admission',
        )

        with self.assertRaises(UserError):
            wizard.action_apply()

        line.image_1920 = _TEST_IMAGE
        line.grade_level_id = self.grade
        wizard.action_apply()
        self.assertEqual(len(self.admission.student_line_ids), 1)
        student = self.admission.student_line_ids
        self.assertEqual(student.name, 'Ada Lovelace')
        self.assertEqual(student.grade_level_id, self.grade)
        self.assertEqual(student.gender, 'female')

    def test_image_uses_vision_model_without_tesseract(self):
        attachment = self.env['ir.attachment'].create({
            'name': 'scan.png',
            'type': 'binary',
            'mimetype': 'image/png',
            'datas': _TEST_IMAGE,
        })
        fake_response = {
            'message': {
                'content': json.dumps({
                    'students': [{
                        'name': 'Vision Student',
                    }]
                })
            }
        }
        captured = {}

        def _fake_post(url, payload, timeout=120):
            captured['payload'] = payload
            return fake_response

        service = self.env['school.admission.ai.service']
        with patch.object(
            type(service),
            '_list_ollama_models',
            return_value=['minicpm-v:latest'],
        ), patch.object(type(service), '_http_post_json', side_effect=_fake_post):
            students, raw, _response = service.extract_students_from_attachments(
                attachment,
                school=self.school,
            )
        self.assertEqual(students[0]['name'], 'Vision Student')
        self.assertIn('images', captured['payload']['messages'][1])
        self.assertTrue(captured['payload']['model'].startswith('minicpm-v'))
        self.assertIn('scan.png', raw)

    def test_vision_model_falls_back_when_configured_missing(self):
        service = self.env['school.admission.ai.service']
        self.env['ir.config_parameter'].sudo().set_param(
            'school_management_admission_ai.ollama_vision_model',
            'llama3.2-vision',
        )
        with patch.object(
            type(service),
            '_list_ollama_models',
            return_value=['minicpm-v:latest'],
        ):
            model = service._get_ollama_vision_model()
        self.assertEqual(model, 'minicpm-v:latest')

    def test_ollama_unreachable_raises(self):
        service = self.env['school.admission.ai.service']
        with patch.object(
            type(service),
            '_http_post_json',
            side_effect=UserError('Cannot reach Ollama'),
        ):
            with self.assertRaises(UserError):
                service.call_ollama_extract_students(
                    document_text='dummy text',
                    school=self.school,
                )
