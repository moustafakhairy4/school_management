School Clinic
=============

Doctors, student clinic visits and medical stock consumption (stock scrap from
the clinic location), plus a confidential student medical profile.

Medical profile (new in 17.0.1.4.0)
-----------------------------------

On the student form, tab *Medical Profile* (Clinic group and school managers only):

* Conditions: allergies, chronic conditions, regular medication, dietary
  restrictions, with severity, emergency action plan and medication schedule.
* Vaccinations with dose, date, next due date and proof document.
* Insurance provider / number, family doctor, emergency treatment consent,
  fitness (sports / PE) clearance expiry. ``student.is_medically_cleared(date)``
  is available for other modules.

**Medical alert**: severe and life-threatening conditions with *Share with staff*
ticked are summarised in a red banner on the student and visit forms, visible to
all school staff. The rest of the medical file stays restricted.

Clinic visits
-------------

* Draft → Confirm → Complete (consumes the listed medical products from stock).
* New: temperature, outcome (back to class / observation / sent home / hospital),
  and an automatic email to the parents on completion (*Notify parents*, template
  *School: Clinic Visit Notice*).
