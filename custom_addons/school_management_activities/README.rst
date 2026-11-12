School Management Activities
============================

Sports teams, clubs, arts, academic clubs, after-care and camps.
Menu: *School → Activities & Sports*.

Catalog
-------

* Categories (sport, club, arts, academic, after school, camp) with defaults
  (football, basketball, swimming, athletics, robotics, chess, music, art,
  after-care, summer camp).
* Activity: school, season dates, registration deadline, coaches (employees),
  venue, eligible grades, gender, capacity (0 = unlimited), free or paid (fee
  product and amount), consent text, medical clearance requirement.
* States: draft → open (registration) → running → done / cancelled.

Schedule and sessions
---------------------

* Weekly slots (weekday, from / to). Two activities of the same school cannot use the
  same venue at overlapping times in overlapping seasons.
* *Generate Sessions* creates one session per slot for the whole season (calendar
  view, timezone aware). Sessions load the confirmed members for attendance.

Registrations
-------------

* ``ACT/...``, one per activity and student; the parent must be linked to the student.
* Eligibility: grade, gender, school, activity state, deadline.
* *Confirm* checks consent and medical clearance; if the activity is full the
  registration goes to the **waitlist**. Otherwise a fee sales order is created for
  the fee payer (paid activities) and a confirmation email is sent.
* Cancelling a confirmed registration cancels its order and **promotes the first
  waitlisted student** automatically. Paid registrations cannot be cancelled.

Competitions and achievements
-----------------------------

* Events (match, tournament, performance, exhibition…) with opponent, venue,
  squad (confirmed members only), result and score; calendar view.
* Achievements (medal, trophy, certificate…) on the student file.

Parent portal
-------------

* ``/my/activities``: open activities of the children's schools and the children's
  registrations (status, link to the order for payment).
* ``/my/activities/<id>``: activity details, schedule, and a form to register one
  or more eligible children (consent checkbox when required).
