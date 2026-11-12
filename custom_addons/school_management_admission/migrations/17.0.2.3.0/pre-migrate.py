# -*- coding: utf-8 -*-
"""Clean leftover CRM admission artifacts and prepare required columns."""


def migrate(cr, version):
    # Orphan CRM school views left in DB after CRM admission removal
    cr.execute(
        """
        DELETE FROM ir_ui_view
         WHERE model = 'crm.lead'
           AND (
                name IN (
                    'crm.lead.form.school.admission',
                    'crm.lead.tree.school.seq',
                    'crm.lead.opportunity.tree.school.seq'
                )
                OR arch_db::text ILIKE '%action_approve_school_lead%'
                OR arch_db::text ILIKE '%school_admission%'
           )
        """
    )

    # Orphan model registry for removed crm.lead.applicant
    cr.execute(
        """
        DELETE FROM ir_model_fields
         WHERE model = 'crm.lead.applicant'
        """
    )
    cr.execute(
        """
        DELETE FROM ir_model_access
         WHERE model_id IN (
            SELECT id FROM ir_model WHERE model = 'crm.lead.applicant'
         )
        """
    )
    cr.execute(
        """
        DELETE FROM ir_model_relation
         WHERE model IN (SELECT id FROM ir_model WHERE model = 'crm.lead.applicant')
            OR name ILIKE '%crm_lead_applicant%'
        """
    )
    cr.execute(
        """
        DELETE FROM ir_model_data
         WHERE name ILIKE '%crm_lead_applicant%'
            OR (
                model = 'ir.model'
                AND res_id IN (SELECT id FROM ir_model WHERE model = 'crm.lead.applicant')
            )
        """
    )
    cr.execute("DELETE FROM ir_model WHERE model = 'crm.lead.applicant'")
    cr.execute("DROP TABLE IF EXISTS crm_lead_applicant CASCADE")
    cr.execute("DROP TABLE IF EXISTS crm_lead_school_parent_rel CASCADE")

    # Fill NULLs so required columns can be set NOT NULL
    cr.execute(
        """
        UPDATE school_admission
           SET contact_name = COALESCE(NULLIF(contact_name, ''), 'Unknown'),
               email_from = COALESCE(NULLIF(email_from, ''), 'unknown@example.com'),
               phone = COALESCE(NULLIF(phone, ''), '-'),
               street = COALESCE(NULLIF(street, ''), '-')
         WHERE contact_name IS NULL
            OR contact_name = ''
            OR email_from IS NULL
            OR email_from = ''
            OR phone IS NULL
            OR phone = ''
            OR street IS NULL
            OR street = ''
        """
    )
