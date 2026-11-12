# -*- coding: utf-8 -*-


def migrate(cr, version):
    """Drop old flat academic-year fee lines before grade-based structure."""
    cr.execute(
        """
        SELECT 1
        FROM information_schema.tables
        WHERE table_name = 'school_academic_year_fee_line'
        """
    )
    if not cr.fetchone():
        return
    cr.execute(
        """
        SELECT 1
        FROM information_schema.columns
        WHERE table_name = 'school_academic_year_fee_line'
          AND column_name = 'academic_year_id'
        """
    )
    if cr.fetchone():
        cr.execute('DELETE FROM school_academic_year_fee_line')
