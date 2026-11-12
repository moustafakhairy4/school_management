School Management Admission
===========================

Admission applications live on ``school.admission`` (no CRM lead).

Workflow:

1. Create an **Application** with responsible data + one or more **Students** (One2many)
2. School defaults from the school switcher; academic year is set automatically
3. Submit → responsible and child partners are created
4. Create Fee Order (one SO line per student, invoiced to the responsible)
5. Responsible pays the admission fee
6. Each student line is converted with official serial ``STU/YYYY/####``
