School Management (Core)
========================

Academic core module: schools, academic years, grade levels, subjects per grade,
classes, teachers (HR employees), students, parents, exams, attendance sheets,
timetables and parent requests.

See ``../SCHOOL_MANAGEMENT_README.md`` for the full suite overview and change log.

Features
--------

* Student number from sequence ``STD/<year>/00001`` (manual codes are kept).
* Student profile: gender, nationality, national ID, blood group, special needs,
  avatar, kanban view, siblings (students sharing a parent).
* Parent relations with flags: fee payer (one per student), authorized pickup,
  emergency contact, lives with student, custody notes.
  Helpers: ``get_fee_payer()``, ``get_authorized_pickup_partners()``,
  ``get_emergency_contacts()``, ``get_parents_with_email()``.
* Timetable conflict check: the same class, teacher or room cannot be booked in
  overlapping slots of the same academic year.
* Multi-campus access: *Restricted to Schools* on the user form (Schools tab).
  Global record rules filter schools, classes, students, teachers, exams,
  attendance, timetables and parent requests.
* Teachers may only edit exams and attendance sheets of their own classes
  (homeroom, assigned teacher or teaching assignment); managers edit everything.
* PDF reports on the student: Student ID card (QR code) and Enrollment certificate.

Changes in 17.0.1.36.0
----------------------

* Fixed: demo loader crash without ``sale`` (``invoice_policy`` guard).
* Fixed: waitlist promotion after a withdrawal searched the wrong field.
* Fixed: missing ``@api.depends`` on school and grade level computes.
* New: everything listed under *Features* from "Student number" on.

Related modules
---------------

* ``school_management_academics``: terms, enrollments, promotion, report cards, homework, behavior
* ``school_management_accounting``: fees with payment terms, discounts, bulk billing, reminders, bus routes
* ``school_management_transport``: daily bus runs, check-in, parent alerts, GPS feed
* ``school_management_activities``: sports and clubs, portal registration, competitions
* ``school_management_admission``: admission form (responsible + child), fee payment, student creation
* ``school_management_admission_ai``: import admission student lines from documents via local Ollama
* ``school_management_clinic``: medical profile, clinic visits, medical stock
* ``school_management_library``: catalog, copies, borrowing, fines
* ``school_management_legal``: disciplinary / legal cases
* ``school_management_portal``: parent portal
* ``school_management_trips``: school trips
