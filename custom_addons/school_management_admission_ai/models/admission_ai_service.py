# -*- coding: utf-8 -*-

import base64
import json
import logging
import re
import time
from datetime import datetime
from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from odoo import _, api, models
from odoo.exceptions import UserError
from odoo.tools import config

_logger = logging.getLogger(__name__)

STUDENT_JSON_SCHEMA_HINT = """
Return ONLY valid JSON (no markdown) with this shape:
{
  "students": [
    {
      "name": "Full Name",
      "birth_date": "YYYY-MM-DD or empty",
      "gender": "male|female|other|empty",
      "phone": "",
      "email": "",
      "street": "",
      "street2": "",
      "city": "",
      "zip": "",
      "country": "country name or code",
      "state": "state/province name",
      "notes": ""
    }
  ]
}

Rules for birth certificates / vital records:
- "name" is the CHILD / STUDENT full name (Full Name of Child), NOT parent names.
- Prefer fields labeled: Full Name of Child, Child's Name, Name of Child, Baby.
- NEVER use father/mother/informant/notary names as the student name.
- "birth_date" is the child's Date of Birth / DOB only.
- IGNORE filing dates, received stamps, affidavit dates, registrar dates (e.g. Jan 1942, MAR 31 2025).
- Convert dates like "July 9, 1911" or month/day/year boxes to YYYY-MM-DD.
- "gender" from Sex (Male/Female).
- Put mother/father names in notes if useful, but do not use them as student name.
- If OCR text is noisy, trust typed form values in the image over OCR noise.
- Extract every distinct child/student. Use empty string when unknown.
"""

# Longest side (px) of the image sent to the vision model.
VISION_MAX_SIDE = 1024
# Seconds kept free under Odoo's limit_time_real so the HTTP call to Ollama
# times out cleanly before Odoo's watchdog kills (and reloads) the server.
OLLAMA_TIMEOUT_MARGIN = 20

IMAGE_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp', '.webp', '.gif')
VISION_FALLBACKS = (
    'minicpm-v',
    'llava:7b',
    'llava',
    'llama3.2-vision',
    'moondream',
    'bakllava',
)
MONTH_NAMES = (
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
)
NAME_NOISE = {
    'baby', 'child', 'male', 'female', 'white', 'texas', 'ohio', 'state',
    'county', 'city', 'unknown', 'none', 'null', 'full', 'name',
}


class AdmissionAiService(models.AbstractModel):
    _name = 'school.admission.ai.service'
    _description = 'Admission AI Document Service'

    @api.model
    def _get_ollama_url(self):
        return (
            self.env['ir.config_parameter'].sudo().get_param(
                'school_management_admission_ai.ollama_url',
                'http://127.0.0.1:11434',
            ).rstrip('/')
        )

    @api.model
    def _get_ollama_model(self):
        return (
            self.env['ir.config_parameter'].sudo().get_param(
                'school_management_admission_ai.ollama_model',
                'llama3.2',
            ).strip()
            or 'llama3.2'
        )

    @api.model
    def _get_ollama_vision_model(self):
        configured = (
            self.env['ir.config_parameter'].sudo().get_param(
                'school_management_admission_ai.ollama_vision_model',
                'minicpm-v',
            ).strip()
            or 'minicpm-v'
        )
        return self._resolve_available_model(
            preferred=configured,
            fallbacks=VISION_FALLBACKS,
            param_key='school_management_admission_ai.ollama_vision_model',
        )

    @api.model
    def _list_ollama_models(self):
        """Return installed Ollama model names (best-effort)."""
        url = '%s/api/tags' % self._get_ollama_url()
        try:
            request = Request(url, method='GET')
            with urlopen(request, timeout=5) as response:
                data = json.loads(response.read().decode('utf-8'))
        except Exception:
            _logger.debug('Could not list Ollama models', exc_info=True)
            return []
        names = []
        for model in data.get('models') or []:
            name = (model.get('name') or model.get('model') or '').strip()
            if name:
                names.append(name)
        return names

    @api.model
    def _resolve_available_model(self, preferred, fallbacks=(), param_key=None):
        """Pick preferred model if installed, else first available fallback."""
        installed = self._list_ollama_models()
        if not installed:
            return preferred

        def _match(candidate):
            candidate = (candidate or '').strip()
            if not candidate:
                return False
            for name in installed:
                if name == candidate or name.startswith(candidate + ':'):
                    return name
            return False

        matched = _match(preferred)
        if matched:
            return matched
        for fallback in fallbacks:
            matched = _match(fallback)
            if matched:
                if param_key and preferred != matched:
                    self.env['ir.config_parameter'].sudo().set_param(param_key, matched)
                return matched
        return preferred

    @api.model
    def _is_image_attachment(self, attachment):
        name = (attachment.name or '').lower()
        mimetype = (attachment.mimetype or '').lower()
        return mimetype.startswith('image/') or name.endswith(IMAGE_EXTENSIONS)

    @api.model
    def _attachment_b64(self, attachment):
        if not attachment.datas:
            return ''
        # ir.attachment.datas is already base64; Ollama wants raw base64 without data: prefix
        raw = attachment.datas
        if isinstance(raw, bytes):
            raw = raw.decode('ascii')
        return raw.replace('\n', '').strip()

    @api.model
    def extract_students_from_attachments(self, attachments, school=None):
        """Extract students from mixed text/PDF/image attachments via Ollama."""
        if not attachments:
            raise UserError(_('Upload at least one document.'))

        text_parts = []
        image_b64_list = []
        image_names = []

        for attachment in attachments:
            data = base64.b64decode(attachment.datas) if attachment.datas else b''
            if not data:
                continue
            name = (attachment.name or '').lower()
            mimetype = (attachment.mimetype or '').lower()

            if self._is_image_attachment(attachment):
                # Always send image to vision. OCR is only a noisy hint.
                prepared_b64, ocr_text = self._prepare_image_for_ai(data)
                image_b64_list.append(prepared_b64 or self._attachment_b64(attachment))
                image_names.append(attachment.name or 'image')
                if ocr_text:
                    text_parts.append(
                        '### OCR hint from %s (may be noisy)\n%s'
                        % (attachment.name, ocr_text)
                    )
                continue

            if mimetype == 'application/pdf' or name.endswith('.pdf'):
                text = self._extract_pdf_text(data, attachment.name)
            elif mimetype.startswith('text/') or name.endswith(('.txt', '.csv', '.md')):
                text = data.decode('utf-8', errors='ignore')
            else:
                try:
                    text = data.decode('utf-8')
                except UnicodeDecodeError as err:
                    raise UserError(
                        _('Unsupported file type for "%s". Use PDF, text, or image.')
                        % attachment.name
                    ) from err

            text = (text or '').strip()
            if text:
                text_parts.append('### %s\n%s' % (attachment.name, text))
            else:
                raise UserError(
                    _('Could not extract text from "%s".')
                    % attachment.name
                )

        if not text_parts and not image_b64_list:
            raise UserError(_('No readable content found in the uploaded documents.'))

        document_text = '\n\n'.join(text_parts)
        # One time budget for all Ollama calls of this import, so several
        # images together still finish before Odoo's request limit.
        deadline = time.monotonic() + self._ollama_timeout()
        # Process each image alone — multi-image chats confuse smaller vision models
        # on dense birth-certificate forms.
        all_students = []
        responses = []
        if image_b64_list:
            for idx, image_b64 in enumerate(image_b64_list):
                name = image_names[idx] if idx < len(image_names) else 'image'
                # Pair matching OCR chunk when present
                ocr_hint = ''
                marker = '### OCR hint from %s' % name
                for part in text_parts:
                    if part.startswith(marker):
                        ocr_hint = part
                        break
                students, response = self.call_ollama_extract_students(
                    document_text=ocr_hint,
                    school=school,
                    images_b64=[image_b64],
                    image_names=[name],
                    deadline=deadline,
                )
                heuristic = self._heuristic_parse_certificate(ocr_hint)
                heuristic['ocr_text'] = ocr_hint
                students = [
                    self._merge_heuristic_student(student, heuristic)
                    for student in students
                ] or ([heuristic] if heuristic.get('name') else [])
                all_students.extend(students)
                responses.append('### %s\n%s' % (name, response))
        else:
            students, response = self.call_ollama_extract_students(
                document_text=document_text,
                school=school,
                deadline=deadline,
            )
            all_students.extend(students)
            responses.append(response)

        # De-duplicate by normalized name
        unique = []
        seen = set()
        for student in all_students:
            key = (student.get('name') or '').strip().lower()
            if not key or key in seen:
                continue
            seen.add(key)
            unique.append(student)
        if not unique:
            raise UserError(_('Ollama did not find any students in the documents.'))

        raw_summary = document_text
        if image_names:
            vision_note = _('Images sent to Ollama vision: %s') % ', '.join(image_names)
            raw_summary = (
                '%s\n\n%s' % (raw_summary, vision_note)
            ).strip() if raw_summary else vision_note
        return unique, raw_summary, '\n\n'.join(responses)

    @api.model
    def extract_text_from_attachments(self, attachments):
        """Backward-compatible text-only extract (PDF/text; OCR images if available)."""
        chunks = []
        for attachment in attachments:
            data = base64.b64decode(attachment.datas) if attachment.datas else b''
            if not data:
                continue
            name = (attachment.name or '').lower()
            mimetype = (attachment.mimetype or '').lower()
            if self._is_image_attachment(attachment):
                text = self._try_ocr_image(data)
                if not text:
                    raise UserError(
                        _('Image "%s" needs either Tesseract OCR on the server '
                          'or an Ollama vision model (use Import Students AI extract).')
                        % attachment.name
                    )
            elif mimetype == 'application/pdf' or name.endswith('.pdf'):
                text = self._extract_pdf_text(data, attachment.name)
            elif mimetype.startswith('text/') or name.endswith(('.txt', '.csv', '.md')):
                text = data.decode('utf-8', errors='ignore')
            else:
                try:
                    text = data.decode('utf-8')
                except UnicodeDecodeError as err:
                    raise UserError(
                        _('Unsupported file type for "%s". Use PDF, text, or image.')
                        % attachment.name
                    ) from err
            text = (text or '').strip()
            if text:
                chunks.append('### %s\n%s' % (attachment.name, text))
        if not chunks:
            raise UserError(_('No readable text found in the uploaded documents.'))
        return '\n\n'.join(chunks)

    @api.model
    def _extract_pdf_text(self, data, filename):
        try:
            from pypdf import PdfReader
        except ImportError as err:
            raise UserError(
                _('Python package "pypdf" is required to read PDF documents.')
            ) from err
        reader = PdfReader(BytesIO(data))
        pages = []
        for page in reader.pages:
            pages.append(page.extract_text() or '')
        text = '\n'.join(pages).strip()
        if text:
            return text
        raise UserError(
            _('PDF "%s" has no extractable text (likely a scan). '
              'Upload the page as an image so Ollama vision can read it.')
            % filename
        )

    @api.model
    def _prepare_image_for_ai(self, data):
        """Enhance scan, return (jpeg_base64, ocr_text). Falls back gracefully."""
        try:
            from PIL import Image, ImageEnhance, ImageFilter, ImageOps
        except ImportError:
            return '', self._try_ocr_image(data)

        # Image.Resampling only exists from Pillow 9.1 (Odoo 17 pins 9.0.1)
        lanczos = getattr(Image, 'Resampling', Image).LANCZOS
        try:
            image = Image.open(BytesIO(data))
            image = image.convert('RGB')
            max_side = max(image.size)
            if max_side < 1800:
                scale = 1800 / float(max_side)
                image = image.resize(
                    (int(image.width * scale), int(image.height * scale)),
                    lanczos,
                )
            # Focus vision on upper form area (child name / DOB usually here)
            top = image.crop((0, 0, image.width, int(image.height * 0.55)))
            gray = ImageOps.grayscale(image)
            gray = ImageOps.autocontrast(gray)
            gray = ImageEnhance.Contrast(gray).enhance(2.0)
            gray = gray.filter(ImageFilter.SHARPEN)

            ocr_text = self._multi_psm_ocr(gray)

            # Send enhanced top crop to vision for clearer child fields
            top_gray = ImageOps.grayscale(top)
            top_gray = ImageOps.autocontrast(top_gray)
            top_gray = ImageEnhance.Contrast(top_gray).enhance(2.0)
            top_gray = top_gray.filter(ImageFilter.SHARPEN)
            # Vision cost grows with pixel count (models tile the image), so
            # cap the vision copy; the upscaled version above is only for OCR.
            if max(top_gray.size) > VISION_MAX_SIDE:
                top_gray.thumbnail(
                    (VISION_MAX_SIDE, VISION_MAX_SIDE),
                    lanczos,
                )
            vision_img = Image.merge('RGB', (top_gray, top_gray, top_gray))
            out = BytesIO()
            vision_img.save(out, format='JPEG', quality=92, optimize=True)
            return base64.b64encode(out.getvalue()).decode('ascii'), ocr_text
        except Exception:
            _logger.debug('Image preprocess failed', exc_info=True)
            return '', self._try_ocr_image(data)

    @api.model
    def _multi_psm_ocr(self, gray_image):
        try:
            import pytesseract
        except ImportError:
            return ''
        chunks = []
        for psm in (6, 11, 4, 3):
            try:
                text = pytesseract.image_to_string(
                    gray_image,
                    config='--oem 3 --psm %s' % psm,
                )
                if text and text.strip():
                    chunks.append(text.strip())
            except Exception:
                _logger.debug('OCR psm=%s failed', psm, exc_info=True)
        # Preserve order, drop exact duplicates
        unique = []
        seen = set()
        for chunk in chunks:
            if chunk not in seen:
                seen.add(chunk)
                unique.append(chunk)
        return '\n\n'.join(unique)

    @api.model
    def _try_ocr_image(self, data):
        """Return OCR text when pytesseract+Pillow+tesseract exist; else empty."""
        try:
            from PIL import Image, ImageEnhance, ImageFilter, ImageOps
        except ImportError:
            return ''
        try:
            image = Image.open(BytesIO(data))
            gray = ImageOps.grayscale(image)
            gray = ImageOps.autocontrast(gray)
            gray = ImageEnhance.Contrast(gray).enhance(2.0)
            gray = gray.filter(ImageFilter.SHARPEN)
            return self._multi_psm_ocr(gray)
        except Exception:
            _logger.debug('Optional OCR failed', exc_info=True)
            return ''

    @api.model
    def _heuristic_parse_certificate(self, ocr_text):
        """Best-effort child name/DOB/gender from noisy OCR."""
        text = ocr_text or ''
        result = {}
        name = self._heuristic_child_name(text)
        if name:
            result['name'] = name
        birth = self._heuristic_birth_date(text)
        if birth:
            result['birth_date'] = birth
        gender = self._heuristic_gender(text)
        if gender:
            result['gender'] = gender
        return result

    @api.model
    def _heuristic_child_name(self, text):
        patterns = [
            r'(?:FULL\s*NAME\s*OF\s*CHILD|NAME\s*OF\s*CHILD|name\s*ov\s*cnns)'
            r'[^\nA-Za-z]{0,40}([A-Z][a-z]+(?:\s+[A-Z][a-z\']+){1,3})',
            r'FULL\s*NAME\s*OF\s*CHILD[_\s.:-]*([A-Za-z][A-Za-z\' -]{1,40})',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.I)
            if not match:
                continue
            candidate = re.sub(r'\s+', ' ', match.group(1)).strip(' ._:-')
            if self._looks_like_person_name(candidate):
                return candidate.title() if candidate.isupper() else candidate
        return ''

    @api.model
    def _looks_like_person_name(self, value):
        parts = [p for p in re.split(r'\s+', value or '') if p]
        if len(parts) < 1 or len(parts) > 4:
            return False
        if any(not re.match(r"^[A-Za-z][A-Za-z'-]*$", p) for p in parts):
            return False
        lowered = {p.lower() for p in parts}
        if lowered & NAME_NOISE:
            return False
        if len(parts) == 1 and len(parts[0]) < 3:
            return False
        # Reject mixed OCR junk like "Man SON"
        caps_flags = [p.isupper() and len(p) > 1 for p in parts]
        if any(caps_flags) and not all(p.isupper() for p in parts):
            return False
        return True

    @api.model
    def _heuristic_birth_date(self, text):
        # Prefer explicit month-name dates that are not clearly filing stamps.
        month_re = r'(?:%s)' % '|'.join(MONTH_NAMES)
        filing_hint = re.search(
            r'(received|filed|affidavit|registrar|sworn)',
            text,
            flags=re.I,
        )
        candidates = []
        for match in re.finditer(
            rf'\b(({month_re})\s+(\d{{1,2}}),?\s+(\d{{4}}))\b',
            text,
            flags=re.I,
        ):
            raw, month, day, year = match.groups()
            year_i = int(year)
            # Skip very recent stamp-like years on old forms when filing words present
            if filing_hint and year_i >= 1940:
                nearby = text[max(0, match.start() - 40):match.end() + 40]
                if re.search(r'received|filed|affidavit|registrar|sworn', nearby, re.I):
                    continue
            parsed = self._parse_date('%s %s, %s' % (month, day, year))
            if parsed:
                candidates.append(parsed)
        if candidates:
            # Earliest date is usually actual DOB vs later filing
            return min(candidates).isoformat()
        return ''

    @api.model
    def _heuristic_gender(self, text):
        if re.search(r'\bSex\b[^\n]{0,40}\bMale\b|\bMale\b', text, flags=re.I):
            # Prefer Male if both appear; certificates usually one sex
            if re.search(r'\bSex\b[^\n]{0,40}\bFemale\b', text, flags=re.I):
                return 'female'
            return 'male'
        if re.search(r'\bFemale\b', text, flags=re.I):
            return 'female'
        return ''

    @api.model
    def _merge_heuristic_student(self, student, heuristic):
        merged = dict(student or {})
        h_name = heuristic.get('name')
        llm_name = merged.get('name') or ''
        if h_name and self._looks_like_person_name(h_name):
            if not llm_name or not self._looks_like_person_name(llm_name):
                merged['name'] = h_name
            elif len(h_name) >= len(llm_name) + 3:
                # Heuristic clearly more complete (e.g. full name vs surname)
                merged['name'] = h_name
        if heuristic.get('birth_date'):
            llm_date = merged.get('birth_date') or ''
            if (
                not llm_date
                or self._looks_like_filing_date(llm_date, heuristic.get('ocr_text', ''))
            ):
                merged['birth_date'] = heuristic['birth_date']
        if heuristic.get('gender') and not merged.get('gender'):
            merged['gender'] = heuristic['gender']
        return merged

    @api.model
    def _looks_like_filing_date(self, date_str, ocr_text=''):
        parsed = self._parse_date(str(date_str))
        if not parsed:
            return False
        # If OCR mentions received/filed in same year, treat as suspicious
        if ocr_text and re.search(
            r'(received|filed|affidavit).{0,40}%s' % parsed.year,
            ocr_text,
            flags=re.I | re.S,
        ):
            return True
        return False

    @api.model
    def call_ollama_extract_students(
        self,
        document_text='',
        school=None,
        images_b64=None,
        image_names=None,
        deadline=None,
    ):
        """Call local Ollama and return list of student dicts."""
        images_b64 = images_b64 or []
        image_names = image_names or []
        url = '%s/api/chat' % self._get_ollama_url()
        use_vision = bool(images_b64)
        model = self._get_ollama_vision_model() if use_vision else self._get_ollama_model()

        content_parts = [
            'You extract student / child admission data from school documents and birth certificates.',
            STUDENT_JSON_SCHEMA_HINT,
        ]
        if document_text:
            content_parts.append(
                'OCR text (hint only; may contain errors):\n%s'
                % document_text[:12000]
            )
        if images_b64:
            content_parts.append(
                'Carefully read the attached certificate/image(s) (%s). '
                'Find the CHILD full name and CHILD date of birth first.'
                % ', '.join(image_names or ['image'])
            )
        prompt = '\n'.join(part for part in content_parts if part)

        user_message = {
            'role': 'user',
            'content': prompt,
        }
        if images_b64:
            # Ollama handles multiple images; keep a sensible limit
            user_message['images'] = images_b64[:4]

        payload = {
            'model': model,
            'stream': False,
            'format': 'json',
            # Keep the model in memory between imports; reloading it costs
            # several seconds to minutes on small machines.
            'keep_alive': '30m',
            'options': {
                'temperature': 0,
                # Bound generation so a confused model cannot run forever.
                'num_predict': 1024,
            },
            'messages': [
                {
                    'role': 'system',
                    'content': (
                        'You are a careful form/OCR data-extraction assistant for school admissions. '
                        'Reply with JSON only. Prefer typed child name and birth date fields.'
                    ),
                },
                user_message,
            ],
        }
        try:
            raw = self._http_post_json(
                url, payload, timeout=self._ollama_timeout(deadline),
            )
        except UserError as err:
            # Only suggest pulling a model when Ollama says it doesn't have it
            # (HTTP 404), not for timeouts or connection problems.
            cause = err.__cause__
            model_missing = isinstance(cause, HTTPError) and cause.code == 404
            if use_vision and model_missing:
                raise UserError(
                    _('%s\n\nFor screenshots/images, pull a vision model, e.g.:\n'
                      '`ollama pull qwen2.5vl:3b`\n'
                      'Then set School Settings → Admission AI → Ollama vision model '
                      'to that model name.')
                    % err.args[0]
                ) from err
            raise

        content = ''
        if isinstance(raw, dict):
            message = raw.get('message') or {}
            content = message.get('content') or raw.get('response') or ''
        students = self._parse_students_json(content or raw)
        return students, content if isinstance(content, str) else json.dumps(raw)

    @api.model
    def _ollama_timeout(self, deadline=None):
        """HTTP timeout for Ollama that stays under Odoo's request time limit.

        With ``deadline`` (a time.monotonic() value), return the time left
        before it instead, and refuse to start a call that cannot finish.
        """
        if deadline is not None:
            remaining = int(deadline - time.monotonic())
            if remaining < 10:
                raise UserError(_(
                    'Ran out of time before all documents were processed. '
                    'Import fewer images at once, use a smaller vision model, '
                    'or raise limit_time_real in the Odoo config.'
                ))
            return remaining
        limit = config.get('limit_time_real') or 0
        if limit <= 0:
            return 600
        return max(30, limit - OLLAMA_TIMEOUT_MARGIN)

    @api.model
    def _http_post_json(self, url, payload, timeout=120):
        body = json.dumps(payload).encode('utf-8')
        request = Request(
            url,
            data=body,
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode('utf-8'))
        except HTTPError as err:
            detail = err.read().decode('utf-8', errors='ignore') if err.fp else str(err)
            raise UserError(
                _('Ollama request failed (%s): %s\n'
                  'Check URL/model in School Settings and that Ollama is running.')
                % (err.code, detail)
            ) from err
        except TimeoutError as err:
            raise UserError(
                _('Ollama did not answer within %s seconds.\n'
                  'The model is too slow on this machine for this document. '
                  'Try a smaller vision model (School Settings → Admission AI), '
                  'fewer/smaller images, or raise limit_time_real in the Odoo '
                  'config.')
                % timeout
            ) from err
        except URLError as err:
            if isinstance(err.reason, TimeoutError):
                raise UserError(
                    _('Timed out connecting to Ollama at %s after %s seconds.')
                    % (url, timeout)
                ) from err
            raise UserError(
                _('Cannot reach Ollama at %s (%s).\n'
                  'On this Mac: `brew services start ollama` then '
                  '`ollama pull moondream`.\n'
                  'If Odoo runs in Docker, set Ollama URL to '
                  'http://host.docker.internal:11434')
                % (url, err.reason)
            ) from err
        except json.JSONDecodeError as err:
            raise UserError(_('Ollama returned invalid JSON: %s') % err) from err

    @api.model
    def _parse_students_json(self, content):
        if isinstance(content, dict):
            data = content
        else:
            text = (content or '').strip()
            if not text:
                raise UserError(_('Ollama returned an empty response.'))
            fence = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.S)
            if fence:
                text = fence.group(1)
            else:
                start = text.find('{')
                end = text.rfind('}')
                if start >= 0 and end > start:
                    text = text[start:end + 1]
            try:
                data = json.loads(text)
            except json.JSONDecodeError as err:
                raise UserError(
                    _('Could not parse Ollama JSON response: %s\n\n%s')
                    % (err, content[:1000])
                ) from err
        students = data.get('students') if isinstance(data, dict) else None
        if students is None and isinstance(data, list):
            students = data
        if not isinstance(students, list):
            raise UserError(_('Ollama JSON must contain a "students" list.'))
        cleaned = []
        for item in students:
            if not isinstance(item, dict):
                continue
            name = (item.get('name') or '').strip()
            if not name:
                continue
            cleaned.append({
                'name': name,
                'birth_date': (item.get('birth_date') or '').strip(),
                'gender': (item.get('gender') or '').strip().lower(),
                'phone': (item.get('phone') or '').strip(),
                'email': (item.get('email') or '').strip(),
                'street': (item.get('street') or '').strip(),
                'street2': (item.get('street2') or '').strip(),
                'city': (item.get('city') or '').strip(),
                'zip': (item.get('zip') or '').strip(),
                'country': (item.get('country') or '').strip(),
                'state': (item.get('state') or '').strip(),
                'notes': (item.get('notes') or '').strip(),
            })
        if not cleaned:
            raise UserError(_('Ollama did not find any students in the documents.'))
        return cleaned

    @api.model
    def map_student_vals(self, student_data, school):
        """Map raw extracted dict to wizard line values (IDs resolved)."""
        vals = {
            'name': student_data.get('name'),
            'phone': student_data.get('phone') or False,
            'email': student_data.get('email') or False,
            'street': student_data.get('street') or False,
            'street2': student_data.get('street2') or False,
            'city': student_data.get('city') or False,
            'zip': student_data.get('zip') or False,
            'notes': student_data.get('notes') or False,
        }
        birth = student_data.get('birth_date') or ''
        if birth:
            vals['birth_date'] = self._parse_date(birth)
        gender = student_data.get('gender') or ''
        if gender in ('male', 'female', 'other'):
            vals['gender'] = gender
        elif gender in ('m', 'boy'):
            vals['gender'] = 'male'
        elif gender in ('f', 'girl'):
            vals['gender'] = 'female'

        country = self._match_country(student_data.get('country'))
        if country:
            vals['country_id'] = country.id
            state = self._match_state(student_data.get('state'), country)
            if state:
                vals['state_id'] = state.id
        elif student_data.get('state'):
            state = self._match_state(student_data.get('state'), None)
            if state:
                vals['state_id'] = state.id
                vals['country_id'] = state.country_id.id

        # Grade is left empty for manual confirmation in the wizard.
        return vals

    @api.model
    def _parse_date(self, value):
        value = value.strip()
        for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y', '%d-%m-%Y', '%Y/%m/%d'):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                continue
        return False

    @api.model
    def _match_country(self, name):
        if not name:
            return self.env['res.country']
        Country = self.env['res.country']
        country = Country.search([('code', '=ilike', name)], limit=1)
        if country:
            return country
        return Country.search([('name', '=ilike', name)], limit=1)

    @api.model
    def _match_state(self, name, country):
        if not name:
            return self.env['res.country.state']
        domain = [('name', '=ilike', name)]
        if country:
            domain.append(('country_id', '=', country.id))
        return self.env['res.country.state'].search(domain, limit=1)

