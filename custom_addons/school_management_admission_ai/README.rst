School Management Admission AI
==============================

Import admission **student lines** from uploaded documents using a **local Ollama**
LLM. No cloud AI subscription is required.

Features
--------

* Button **Import Students (AI)** on draft admissions
* Upload PDF / text / image documents
* Extract text (PDF via ``pypdf``; images via Tesseract when installed)
* Call local Ollama to structure student data as JSON
* Preview / edit lines (set **grade** and **picture**) then apply

Setup
-----

1. Install and start Ollama, then pull a vision model::

       brew install ollama tesseract
       brew services start ollama
       ollama pull minicpm-v

   Optional text model for PDFs::

       ollama pull llama3.2

2. Install Python OCR helpers for the Odoo Python::

       python3 -m pip install Pillow pytesseract pypdf

3. Install this module (``school_management_admission_ai``).

   Install is blocked unless prerequisites are present:

   * Python: ``pypdf``, ``Pillow``, ``pytesseract``
   * Binary: ``tesseract``, ``ollama``
   * Ollama HTTP reachable and a vision model pulled (e.g. ``minicpm-v``)

   To force install without checks (not recommended)::

       SCHOOL_ADMISSION_AI_SKIP_PRECHECK=1


4. In **School → Settings → Admission AI**, set:

   * Ollama URL (default ``http://127.0.0.1:11434``)
   * Ollama model (default ``llama3.2``) — PDF / text
   * Ollama vision model (default ``minicpm-v``) — screenshots / certificates

   If Odoo runs inside Docker on macOS, use
   ``http://host.docker.internal:11434`` as the Ollama URL.

Images are contrast-enhanced, top-cropped, OCR-hinted (multi-PSM), then sent
one-by-one to the vision model. ``moondream`` is too weak for noisy scans.

Usage
-----

1. Open a **draft** admission.
2. Click **Import Students (AI)**.
3. Upload documents → **Extract with AI**.
4. Review lines, set missing grade / picture → **Apply to Admission**.

Responsible contact fields are not filled by AI (student lines only).
