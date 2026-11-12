School Management Academics
===========================

Academic life cycle on top of ``school_management``. Menu: *School → Academics*.

Terms
-----

* ``school.academic.term`` per academic year (draft / open / closed), dates inside
  the year and no overlaps. *Generate Terms* on the academic year creates 3 terms.
* Exams get a term automatically from their date.

Enrollment history and promotion
--------------------------------

* ``school.enrollment``: one row per student and class / year, with the result
  (in progress, promoted, repeated, graduated, transferred, withdrawn). Rows are
  created when a student's class changes and on install for existing students.
* *Promotion Wizard*: for a class, proposes promote / repeat / graduate / leave per
  student (failing students are kept back), picks the next grade by sequence and a
  class with free seats, then moves the students and closes their enrollment rows.

Grading and report cards
------------------------

* Grade scales (default A+ 95, A 90, B 80, C 65, D 50, F 0 with GPA points).
* Assessment types with weights (Quiz 10, Homework 10, Project 20, Midterm 25,
  Final 35); exams carry a type and weight.
* ``school.report.card`` per student and term: *Compute* builds a weighted
  average per subject from completed exam results, the grade letter, attendance /
  late counts, behavior points and the class rank. *Validate* → *Publish* emails
  the PDF to the parents. *Generate Report Cards* wizard creates them for a class.

Homework
--------

Publishing a homework creates one submission per student of the class. A daily cron
flags late submissions.

Behavior
--------

Behavior categories with signed points (positive / negative). Notes can email the
parents and be escalated to a legal case (``school_management_legal``).

Attendance
----------

* Approved parent requests (sick leave / absence) covering the date mark the student
  *excused* on the attendance sheet.
* Confirming a sheet emails the parents of absent students once.
