# -*- coding: utf-8 -*-


def migrate(cr, version):
    """Optional services move from academic year to grade fee plans."""
    cr.execute(
        """
        SELECT 1
        FROM information_schema.tables
        WHERE table_name = 'school_academic_year_optional_service'
        """
    )
    if not cr.fetchone():
        return
    cr.execute(
        """
        SELECT 1
        FROM information_schema.columns
        WHERE table_name = 'school_academic_year_optional_service'
          AND column_name = 'grade_fee_id'
        """
    )
    if cr.fetchone():
        return
    # Old year-level rows cannot be mapped safely to a single grade.
    cr.execute('DELETE FROM school_academic_year_optional_service')
