School Management Library
=========================

Integrated school library catalog and student borrow workflow.

Features
--------

* **Books** catalog per school (title, author, ISBN, category)
* **Copies** with barcode/code and availability state
* **Borrows** linked to enrolled students

  * Draft → Confirm Borrow → Return
  * Overdue (daily cron)
  * Lost / Cancel

* Smart button on **Student** form for borrow history
* Settings: default borrow days, max active borrows per student
* **Fines** (new in 17.0.1.1.0): a late fine per day is set when a book is
  returned late, and a lost-book fee when a copy is marked lost (both configured in
  Settings, 0 disables). Fines can be marked *paid* or *waived* (manager).

Install
-------

Install ``school_management_library`` from Apps (depends on ``school_management``).
