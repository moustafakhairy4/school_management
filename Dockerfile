# Odoo 17 + School Management custom modules.
# The official image already ships wkhtmltopdf (PDF reports) and Pillow.
FROM odoo:17.0

USER root

# tesseract: OCR used by school_management_admission_ai
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

# Extra Python packages for the custom modules. Newer Debian bases mark the
# system Python as externally managed, hence the fallback flag.
COPY requirements.txt /tmp/school-requirements.txt
RUN pip3 install --no-cache-dir -r /tmp/school-requirements.txt \
    || pip3 install --no-cache-dir --break-system-packages -r /tmp/school-requirements.txt

# Not /mnt/extra-addons: the base image declares that path a VOLUME, and Docker
# keeps a volume's first contents when the container is recreated, so a rebuilt
# image's code would never reach the running server.
COPY --chown=odoo:odoo custom_addons /opt/school/custom_addons
COPY --chown=odoo:odoo odoo_apps /opt/school/odoo_apps
COPY docker/entrypoint.sh /usr/local/bin/school-entrypoint.sh
RUN chmod +x /usr/local/bin/school-entrypoint.sh \
    && mkdir -p /mnt/enterprise-addons

USER odoo

ENTRYPOINT ["/usr/local/bin/school-entrypoint.sh"]
CMD ["odoo"]
