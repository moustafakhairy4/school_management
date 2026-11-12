# -*- coding: utf-8 -*-
"""Drop custom installment models replaced by standard payment terms."""


def migrate(cr, version):
    cr.execute(
        """
        DELETE FROM ir_model_data
         WHERE module = 'school_management_accounting'
           AND model IN (
               'school.fee.installment',
               'school.fee.installment.wizard',
               'ir.cron',
               'mail.template'
           )
           AND name IN (
               'model_school_fee_installment',
               'model_school_fee_installment_wizard',
               'email_template_fee_reminder',
               'ir_cron_school_fee_reminder'
           )
        """
    )
    # Best-effort cleanup of leftover tables / columns from the custom installment stack.
    cr.execute("DROP TABLE IF EXISTS school_fee_installment CASCADE")
    cr.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                 WHERE table_name = 'school_fee_structure'
                   AND column_name = 'installment_count'
            ) THEN
                ALTER TABLE school_fee_structure DROP COLUMN installment_count;
            END IF;
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                 WHERE table_name = 'account_move'
                   AND column_name = 'school_fee_installment_id'
            ) THEN
                ALTER TABLE account_move DROP COLUMN school_fee_installment_id;
            END IF;
        END $$;
        """
    )
