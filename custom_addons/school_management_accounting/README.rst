School Management Accounting
============================

Define fee structures (tuition, bus, other) and create student fees as
**sales orders** with standard Odoo **Payment Terms**. Configure multiple due
dates on the payment term to split the invoice into installments — no custom
installment model is required.

Grade fee plans (Academic Year) also carry payment terms; admission fee orders
reuse those terms when available.

Bus fees (Fleet)
----------------

1. Create a fee structure with type **Bus Fee** and a payment term
2. Create a **Bus Route** linked to a Fleet vehicle
3. Student uses **Apply for Bus** (or Bus Applications menu)
4. Submit → Approve creates the bus fee and sales order automatically

Discounts (new in 17.0.2.1.0)
-----------------------------

*Fees & Accounting → Fee Discounts*

* **Sibling** rules apply automatically to the Nth enrolled child of a family
  (siblings are ranked oldest first by birth date). If several sibling rules
  match, the one with the highest position wins.
* **Staff child**, **Scholarship** and **Other** rules apply to the students listed
  on the rule (also editable on the student's *Fees* tab).
* Percentage or fixed amount; per school, per fee type (tuition / bus / other),
  with validity dates. Rules stack.
* A new fee stores the gross amount, the applied discount lines and the net amount
  (``amount_total``). The sales order line shows the breakdown. Use *Recompute
  Discounts* while the fee is still draft. Pass the context key
  ``school_fee_no_discount`` to skip discounts.

Bulk billing (new)
------------------

*Fees & Accounting → Bulk Fee Billing*: choose a school, optional grades and fee
structures. One fee is created per enrolled student who does not already have an
active fee for that structure (structures limited to a grade only bill that grade).
Fee orders can be confirmed and invoices posted in the same step.

Overdue reminders (new)
-----------------------

* ``Next Due Date`` = earliest unpaid installment of the posted invoices.
* *Overdue* search filter on fees.
* Daily cron *School: overdue fee reminders* emails the fee payer using the
  *School: Overdue Fee Reminder* template, every 7 days and at most 3 times per fee.

Access
------

The *Fees / Bus* group can now create and edit fees and fee structures
(previously read-only).
