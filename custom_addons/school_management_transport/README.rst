School Management Transport
===========================

Daily bus operations on top of the bus routes of ``school_management_accounting``.
Menu: *School → Transport*.

Routes and applications
-----------------------

* Route: service (morning / afternoon / both), driver and attendant employees,
  run weekdays (``0,1,2,3,4`` = Monday–Friday), capacity checked against the
  vehicle seats, tracking token, last GPS position.
* Stops have latitude / longitude.
* Bus application: pickup stop, drop-off stop, uses morning / afternoon.

Bus runs
--------

* ``school.bus.trip`` (``RUN/...``): one per route, date and direction. A daily cron
  generates the runs of the day; *Generate Today's Runs* on the route does it
  manually.
* Each run lists the approved students of the route for that direction and stop.
* Staff mark *Boarded*, *Dropped* or *Absent*; parents are emailed each time.
* Afternoon hand-over: the person picking up must be an authorized pickup contact of
  the student.
* Finishing an afternoon run is blocked while students are still on board; students
  never boarded are marked absent.

GPS feed
--------

``POST /school/transport/position`` (JSON-RPC, public) with
``route_code``, ``token``, ``latitude``, ``longitude`` updates the route position
and the running trip. The token is generated on the route (managers only) and
compared in constant time.

Security
--------

* *Bus Staff (Driver / Attendant)*: sees only runs where they are the driver or
  attendant.
* *Transport Manager*: all runs (school managers get it automatically).
