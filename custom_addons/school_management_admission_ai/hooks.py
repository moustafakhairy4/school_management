# -*- coding: utf-8 -*-

import json
import logging
import os
import shutil
from urllib.error import URLError
from urllib.request import Request, urlopen

from odoo.exceptions import UserError
from odoo.tools import config

_logger = logging.getLogger(__name__)

DEFAULT_OLLAMA_URL = 'http://127.0.0.1:11434'
PREFERRED_VISION_MODELS = (
    'minicpm-v',
    'llava:7b',
    'llava',
    'llama3.2-vision',
    'moondream',
)


def pre_init_hook(env):
    """Abort install unless local AI prerequisites are available."""
    if os.environ.get('SCHOOL_ADMISSION_AI_SKIP_PRECHECK'):
        _logger.warning(
            'Skipping Admission AI pre-install checks '
            '(SCHOOL_ADMISSION_AI_SKIP_PRECHECK is set).'
        )
        return
    if config.get('test_enable') or config.get('test_file'):
        _logger.info('Skipping Admission AI pre-install checks (test mode).')
        return

    missing = []
    missing.extend(_check_python_packages())
    missing.extend(_check_binaries())
    missing.extend(_check_ollama(env))

    if missing:
        raise UserError(
            'Cannot install School Management Admission AI.\n\n'
            'Missing prerequisites:\n- %s\n\n'
            'Setup example:\n'
            '  brew install ollama tesseract\n'
            '  brew services start ollama\n'
            '  ollama pull minicpm-v\n'
            '  python3 -m pip install Pillow pytesseract pypdf\n\n'
            'To skip this check (not recommended):\n'
            '  SCHOOL_ADMISSION_AI_SKIP_PRECHECK=1'
            % '\n- '.join(missing)
        )


def _check_python_packages():
    missing = []
    for package, import_name in (
        ('pypdf', 'pypdf'),
        ('Pillow', 'PIL'),
        ('pytesseract', 'pytesseract'),
    ):
        try:
            __import__(import_name)
        except ImportError:
            missing.append('Python package "%s" (import %s)' % (package, import_name))
    return missing


def _check_binaries():
    missing = []
    if not shutil.which('tesseract'):
        missing.append('Binary "tesseract" not found on PATH')
    if not shutil.which('ollama'):
        # Ollama CLI is helpful but HTTP API is the real requirement.
        # Only warn via missing if HTTP also fails; still list CLI if absent.
        missing.append('Binary "ollama" not found on PATH')
    return missing


def _check_ollama(env):
    missing = []
    url = DEFAULT_OLLAMA_URL
    try:
        env.cr.execute(
            """
            SELECT value FROM ir_config_parameter
             WHERE key = 'school_management_admission_ai.ollama_url'
            """
        )
        row = env.cr.fetchone()
        if row and row[0]:
            url = row[0].rstrip('/')
    except Exception:
        _logger.debug('Could not read Ollama URL from config', exc_info=True)

    tags_url = '%s/api/tags' % url.rstrip('/')
    try:
        request = Request(tags_url, method='GET')
        with urlopen(request, timeout=5) as response:
            data = json.loads(response.read().decode('utf-8'))
    except URLError as err:
        missing.append(
            'Ollama is not reachable at %s (%s). '
            'Start it with: brew services start ollama'
            % (tags_url, err.reason)
        )
        return missing
    except Exception as err:
        missing.append('Ollama check failed at %s (%s)' % (tags_url, err))
        return missing

    installed = []
    for model in data.get('models') or []:
        name = (model.get('name') or model.get('model') or '').strip()
        if name:
            installed.append(name)

    if not installed:
        missing.append(
            'No Ollama models installed. Pull a vision model: ollama pull minicpm-v'
        )
        return missing

    def _match(candidate):
        for name in installed:
            if name == candidate or name.startswith(candidate + ':'):
                return name
        return False

    if not any(_match(model) for model in PREFERRED_VISION_MODELS):
        missing.append(
            'No supported vision model found. Installed: %s. '
            'Pull one of: %s'
            % (', '.join(installed), ', '.join(PREFERRED_VISION_MODELS))
        )
    return missing
