# -*- coding: utf-8 -*-
"""Drop CRM lead admission models; admissions are self-contained now."""


def migrate(cr, version):
    cr.execute(
        """
        DELETE FROM ir_model_data
         WHERE module = 'school_management_admission'
           AND name IN (
               'model_crm_lead_applicant',
               'view_crm_lead_form_school_admission',
               'view_crm_lead_form_school_admission_full',
               'view_crm_lead_tree_school_admission',
               'view_crm_lead_tree_school_seq',
               'view_crm_opportunity_tree_school_seq',
               'view_crm_lead_applicant_tree',
               'view_crm_lead_applicant_form',
               'action_school_admission_leads',
               'menu_school_admissions_leads',
               'seq_crm_lead_school',
               'access_crm_lead_applicant_user',
               'access_crm_lead_applicant_manager',
               'access_crm_lead_applicant_salesman'
           )
        """
    )
    cr.execute("DROP TABLE IF EXISTS crm_lead_applicant CASCADE")
    cr.execute("DROP TABLE IF EXISTS crm_lead_school_parent_rel CASCADE")
    cr.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                 WHERE table_name = 'school_admission'
                   AND column_name = 'lead_id'
            ) THEN
                ALTER TABLE school_admission DROP COLUMN lead_id;
            END IF;
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                 WHERE table_name = 'school_admission'
                   AND column_name = 'partner_id'
            ) THEN
                ALTER TABLE school_admission ALTER COLUMN partner_id DROP NOT NULL;
            END IF;
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                 WHERE table_name = 'school_admission'
                   AND column_name = 'payer_id'
            ) THEN
                ALTER TABLE school_admission ALTER COLUMN payer_id DROP NOT NULL;
            END IF;
        END $$;
        """
    )
