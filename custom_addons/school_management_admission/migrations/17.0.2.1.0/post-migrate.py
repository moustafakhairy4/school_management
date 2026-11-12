# -*- coding: utf-8 -*-
"""Move flat child fields on school.admission into school.admission.student lines."""


def migrate(cr, version):
    cr.execute(
        """
        SELECT 1
          FROM information_schema.columns
         WHERE table_name = 'school_admission'
           AND column_name = 'child_name'
        """
    )
    if not cr.fetchone():
        return

    cr.execute(
        """
        INSERT INTO school_admission_student (
            admission_id,
            sequence,
            name,
            phone,
            email,
            birth_date,
            gender,
            street,
            street2,
            city,
            zip,
            state_id,
            country_id,
            lang_id,
            grade_level_id,
            class_id,
            partner_id,
            student_id,
            school_id,
            academic_year_id,
            company_id,
            is_waitlisted,
            create_uid,
            write_uid,
            create_date,
            write_date
        )
        SELECT
            a.id,
            10,
            a.child_name,
            a.child_phone,
            a.child_email,
            a.child_birth_date,
            a.child_gender,
            COALESCE(a.child_street, a.street),
            COALESCE(a.child_street2, a.street2),
            COALESCE(a.child_city, a.city),
            COALESCE(a.child_zip, a.zip),
            COALESCE(a.child_state_id, a.state_id),
            COALESCE(a.child_country_id, a.country_id),
            COALESCE(a.child_lang_id, a.lang_id),
            a.grade_level_id,
            a.class_id,
            a.partner_id,
            a.student_id,
            a.school_id,
            a.academic_year_id,
            a.company_id,
            FALSE,
            a.create_uid,
            a.write_uid,
            a.create_date,
            a.write_date
          FROM school_admission a
         WHERE a.child_name IS NOT NULL
           AND a.grade_level_id IS NOT NULL
           AND NOT EXISTS (
                SELECT 1
                  FROM school_admission_student s
                 WHERE s.admission_id = a.id
           )
        """
    )

    for column in (
        'child_name',
        'child_street',
        'child_street2',
        'child_city',
        'child_zip',
        'child_state_id',
        'child_country_id',
        'child_phone',
        'child_email',
        'child_lang_id',
        'child_birth_date',
        'child_gender',
        'partner_id',
        'student_id',
        'grade_level_id',
        'class_id',
    ):
        cr.execute(
            """
            ALTER TABLE school_admission
            DROP COLUMN IF EXISTS %s
            """ % column
        )
