# School Management Suite (Odoo 17)

A K-12 school ERP for a private school group with several campuses and fee-paying
parents. It is built as a set of `school_management*` addons on top of standard Odoo
(Sales, Invoicing, HR, Fleet, Stock, Portal, Website).

This page summarises the **whole suite** and, in the second half, **what was changed in
the latest implementation round** (bug fixes, refactors and new modules).

---

## 1. Module map

| Module | Purpose | Status |
|---|---|---|
| `school_management` | Core: schools, academic years, grades, subjects, classes, teachers, students, parents, exams, attendance, timetable, parent requests | extended |
| `school_management_academics` | Terms, enrollment history, promotion, grade scales, weighted gradebook, report cards, homework, behavior | **new** |
| `school_management_accounting` | Fee structures, student fees via sales orders and payment terms, bus routes and applications | extended |
| `school_management_transport` | Daily bus runs, boarding check-in, parent alerts, GPS position feed | **new** |
| `school_management_activities` | Sports, clubs and after-school programs, portal registration, sessions, competitions | **new** |
| `school_management_admission` | Online admission, admission fee, student creation | unchanged |
| `school_management_admission_ai` | Admission document parsing with a local LLM | unchanged |
| `school_management_clinic` | Doctors, clinic visits, medical stock consumption, **medical profile** | extended |
| `school_management_library` | Catalog, copies, borrowing, **fines** | extended |
| `school_management_legal` | Disciplinary / legal cases | unchanged |
| `school_management_portal` | Parent portal (children, fees, requests) | unchanged |
| `school_management_trips` | School trips with consent and payment | unchanged |

Dependency overview:

```
school_management ─┬─ academics (+ mail)
                   ├─ accounting (+ sale, account, fleet) ── transport (+ hr)
                   ├─ activities (+ sale_management, portal, website, hr)
                   ├─ clinic (+ hr, stock)
                   ├─ library
                   ├─ legal
                   ├─ admission ── admission_ai
                   ├─ portal
                   └─ trips
```

---

## 2. What was done in this round

### 2.1 Bug fixes found during the audit

| Where | Problem | Fix |
|---|---|---|
| core `school_demo_loader` | Crash on install when `sale` is not installed: `product.template` has no `invoice_policy` | New helper `_set_invoice_on_order()` sets the field only when it exists (replaced 5 direct assignments) |
| core `school.student.action_withdraw` | Waitlist promotion searched the wrong field, so the next waitlisted student was never promoted | Searches `student_line_ids.class_id` / `is_waitlisted` of waitlisted admissions |
| core `school.school`, `school.grade.level` | Counters / subject lists did not refresh (missing `@api.depends`) | Dependencies added |
| library `school.student` | `library_active_borrow_count` stayed stale; an existing test was failing | `@api.depends('library_borrow_ids.state')` |
| accounting `school.fee` | Fee clerks in the "Fees / Bus" group could only **read** fees and structures | Write/create access for `group_school_accounting` |

### 2.2 Refactors

* Core security: school restriction moved to **global** record rules (they are ANDed), so a
  user limited to some schools can never see other campuses, whatever groups they have.
* Teacher rules are now **write-only** rules (exams and attendance sheets of their own
  classes / subjects); managers keep an override rule. Teachers still read everything in
  their schools.
* `school.fee` sales order line description moved into `_get_order_line_description()`.
* Sale order extra values are taken from `_school_sale_order_extra_vals` only when a module
  provides it.

### 2.3 New features in existing modules

**Core (`school_management` 17.0.1.36.0)**

* Automatic student number: sequence `STD/<year>/00001`.
* Student profile: gender, nationality, national ID, blood group, special needs,
  avatar, kanban view, **siblings** (students sharing a parent, with a stat button).
* Parent relation flags: **fee payer** (only one per student), **authorized pickup**,
  **emergency contact**, lives with student, custody notes. `get_fee_payer()` now prefers
  the flagged payer. Helpers: `get_authorized_pickup_partners()`, `get_emergency_contacts()`.
* **Timetable conflict check**: no double booking of a class, a teacher or a room in
  overlapping slots of the same academic year.
* **Multi-campus users**: new "Schools" page on the user form (`Restricted to Schools`).
  Empty means all schools; otherwise every school document is filtered.
* PDF reports: **Student ID card** (QR code, emergency contacts) and **Enrollment
  certificate**.

**Accounting (`school_management_accounting` 17.0.2.1.0)**

* **Fee discounts** (menu *Fees & Accounting → Fee Discounts*):
  * *Sibling* rules apply automatically to the 2nd (or Nth) enrolled child of a family
    (siblings ranked oldest first by birth date).
  * *Staff child*, *Scholarship* and *Other* rules apply to the listed beneficiaries
    (also editable on the student's new **Fees** tab).
  * Percentage or fixed amount, per school, per fee type, validity dates; rules stack.
  * The fee keeps the gross amount, the applied discount lines and the net amount; the
    order line text shows the breakdown. "Recompute Discounts" works while the fee is draft.
* **Bulk Fee Billing** wizard: bill one or more fee structures for a whole school or
  selected grades in one click, skipping students who already have the fee, optionally
  confirming orders and posting invoices.
* **Overdue tracking**: next due date (earliest unpaid installment), *Overdue* filter, daily
  cron emailing the fee payer (every 7 days, at most 3 reminders).
* Student **Fees** tab with outstanding balance.

**Clinic (`school_management_clinic` 17.0.1.4.0)**

* **Medical profile** tab (clinic staff and managers only): conditions, allergies,
  regular medication, dietary restrictions (with severity and an emergency action plan),
  vaccinations with proof and next due date, insurance, family doctor, emergency
  treatment consent, fitness clearance expiry.
* **Medical alert** banner: severe / life-threatening conditions marked "share with
  staff" are shown to every staff member on the student and visit forms, without exposing
  the rest of the medical file.
* Visits: temperature, outcome (back to class / observation / sent home / hospital) and an
  **automatic email to parents** when the visit is completed.

**Library (`school_management_library` 17.0.1.1.0)**

* **Late fines** per day and a **lost-book fee** (Settings → School → Library).
  Fines are set on return / when marked lost, then marked paid or waived (manager).

### 2.4 New modules

**`school_management_academics`** – *School → Academics*

* Academic **terms** per year (generate 3 terms in one click; no overlaps).
* **Enrollment history**: one row per student per year/class, with result (promoted,
  repeated, graduated, transferred, withdrawn).
* **Promotion wizard**: proposes promote / repeat / graduate / leave per student, picks the
  next grade and a class with free seats, keeps failing students back.
* **Grade scales** (A+…F with GPA points) and **assessment types** with weights (quiz,
  homework, project, midterm, final).
* **Report cards**: weighted average per subject, grade letter, attendance and behavior
  summary, class rank; validate → publish emails the PDF to parents. Bulk generation wizard.
* **Homework** with per-student submissions and a late-flag cron.
* **Behavior notes** (positive / negative points, parent email, escalate to a legal case).
* Attendance: approved parent leave requests excuse the student automatically; parents of
  absent students are emailed when the sheet is confirmed.

**`school_management_transport`** – *School → Transport*

* Routes get a service (morning / afternoon / both), driver and attendant employees,
  weekdays, capacity check against vehicle seats, GPS stop coordinates.
* Bus applications get pickup and drop-off stops and morning / afternoon usage.
* **Daily bus runs** (generated by cron for each weekday) with the student list per
  direction; staff board / drop / mark absent; parents are emailed on each event; the
  afternoon hand-over is checked against **authorized pickup** persons; the run cannot be
  finished while students are still on board.
* **GPS feed**: `POST /school/transport/position` (JSON: `route_code`, `token`, `latitude`,
  `longitude`) updates the route's last position (token compared in constant time).
* Groups: *Bus Staff (Driver / Attendant)* (own runs only) and *Transport Manager* (all runs).

**`school_management_activities`** – *School → Activities & Sports*

* Catalog of sports, clubs, arts, academic clubs, after-care and camps with seasons,
  coaches, eligible grades, gender, capacity, fee product, consent text and medical
  clearance requirement.
* Weekly schedule with **venue clash** detection; sessions generated for the whole season
  (calendar view) with attendance.
* **Registrations**: eligibility checks, consent, medical clearance, **waitlist with
  automatic promotion** when a seat is freed, fee sales order to the fee payer, confirmation
  email.
* **Competitions / events** (squad limited to confirmed members, result and score) and
  **achievements** (medals, trophies, certificates) on the student file.
* **Parent portal**: `/my/activities` lists available activities and the children's
  registrations; parents register their children online (with consent checkbox) and get
  a payment link for paid activities.

---

## 3. Tests

Every module has automated tests (`--test-tags=/<module>`). A fresh database with all
12 school modules installed runs **149 tests with 0 failures**, including:

* core: sequence, siblings, fee payer, pickup, timetable conflicts, school restriction,
  teacher rules, PDF reports
* academics: terms, weighted grades, report card publish, promotion wizard, homework,
  behavior, leave-excused attendance
* accounting: sibling and scholarship discounts, bulk billing, overdue reminders
* transport: run generation, boarding, authorized pickup, GPS token
* activities: eligibility, waitlist, fees, consent / medical clearance, sessions, venue
  clash, competitions, **portal registration over HTTP**
* clinic: medical alert, clearance / vaccination dates, parent notification
* library: late fine and lost-book fee

Run them with:

```bash
SCHOOL_ADMISSION_AI_SKIP_PRECHECK=1 .venv/bin/python odoo/odoo-bin \
  -c .config/odoo-test.conf -d <db> --http-port=8973 --test-enable --stop-after-init \
  -i school_management_academics,school_management_transport,school_management_activities \
  --test-tags=/school_management,/school_management_academics,/school_management_accounting,/school_management_transport,/school_management_activities,/school_management_clinic,/school_management_library
```

---

## 4. Upgrading an existing database

Run `-u school_management,school_management_accounting,school_management_clinic,school_management_library`
and install the new modules (`-i school_management_academics,school_management_transport,school_management_activities`).
No data migration is needed: the new fields are optional, existing student codes are kept
and new students get a code from the sequence. The academics module creates enrollment
history rows for existing students who already sit in a class on install.

Note: the new timetable conflict check and the transport route capacity check only apply
when a record is created or edited, so existing double bookings stay until someone edits them.

After upgrading:

1. Set *Restricted to Schools* on campus staff users (Settings → Users → Schools tab).
2. Mark the fee payer, pickup and emergency flags on parent relations.
3. Create fee discount rules (e.g. "Second child -10%").
4. Generate terms for the current academic year (Academic Year → Generate Terms).
5. Set the library fine amounts if wanted.

---

## 5. Roadmap: not done yet

* Online payment for activity and fee orders on the portal through a payment provider
  (the portal already links to the Odoo sale order page).
* SMS / push notifications (emails are sent today; add an SMS template to the same hooks).
* Linking the activities medical clearance to the clinic fitness clearance expiry
  (`is_medically_cleared()` is ready in the clinic module).
* HR module: qualifications, substitutions, duty rosters; canteen wallet; reporting
  dashboards.
