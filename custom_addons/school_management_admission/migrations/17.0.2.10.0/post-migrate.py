# -*- coding: utf-8 -*-


def migrate(cr, version):
    """Fee orders moved from the admission to each student line.

    Admissions created before this version have one shared order: link it to every
    student line so payments, rebuilds and refunds keep working. New students added
    later get their own order.
    """
    cr.execute("""
        SELECT 1 FROM information_schema.columns
         WHERE table_name = 'school_admission' AND column_name = 'sale_order_id'
    """)
    if not cr.fetchone():
        return
    cr.execute("""
        UPDATE school_admission_student line
           SET sale_order_id = adm.sale_order_id
          FROM school_admission adm
         WHERE line.admission_id = adm.id
           AND adm.sale_order_id IS NOT NULL
           AND line.sale_order_id IS NULL
    """)
    cr.execute("""
        UPDATE sale_order so
           SET school_admission_student_id = line.id
          FROM school_admission_student line
         WHERE line.sale_order_id = so.id
           AND so.school_admission_student_id IS NULL
           AND (SELECT count(*) FROM school_admission_student l2
                 WHERE l2.sale_order_id = so.id) = 1
    """)
