# Roadmap for points 9, 10 and 11

Written 17 Dec 2026, after the interview on 16 Dec. Points 1 to 8 are built and measured in
`docs/demo-v2-report.md`. Point 9 is the production form of parts the demo has; point 10 has no planning code (only the take-home's cold-chain checks), point 11 has none, and
nothing in the code learns.

## 9. The program level

The process explained in the interview needs the whole system, beyond a spreadsheet. The demo has each part, with two stand-ins:

| Part | Owns | In the demo | In production |
| --- | --- | --- | --- |
| Mailbox | Which emails exist and which are new | A folder of JSON files per day (`backend/data/inbox/<date>/`) | The bookings mailbox, read through its provider's API (Microsoft Graph for Outlook, the Gmail API for Google Workspace) |
| Daily run | When a day is read, and that each email is read once | `POST /inbox/run` or `python -m app.daily --date` | The same command on a schedule (cron or Windows Task Scheduler): once before the desk opens, then (Assumption, to be agreed with the desk) every 15 minutes in office hours |
| Labels and actions | The label, the team and what happens to each email | `app/triage.py`, `app/inbox.py` | Unchanged |
| Booking form completion | The values an email leaves out, and where each came from | `app/completion.py` with the `lanes` and `customers` tables | Unchanged; the tables are filled from SLIC's past bookings |
| TMS | The booking as the TMS holds it | The `tms_bookings` table behind `FakeTms` (`app/tms.py`) | A client for SLIC's TMS that implements the same four calls: post, update, set status, delete |
| Manager | Whether a booking stays in the TMS | The Review page: approve or reject | Unchanged, behind a login |
| Manual review | Emails the desk could not settle, with the reason | The Manual review page | The same page, with a filter for each team (not built yet) |
| Record | Who changed what, and the old and new values | The `audit_log` table | Unchanged; kept for the retention period SLIC sets |
| Store | Customers, places, lanes, emails, bookings and the record | SQLite on a Docker volume | PostgreSQL, with the same tables |

What runs every morning: the scheduler starts the daily run before the desk opens, and later runs pick up mail that
arrives during the day. The run reads the day's mail,
posts complete bookings to the TMS as pending, applies changes and cancellations, files the rest for each team, and
fills the manual review list. The manager then works through the Review page.

What a person still does: approves or rejects every booking the desk puts in the TMS, works the manual review list, and
answers the inquiries, ETA chasers, time slot and warehouse emails the desk has filed for each team. The desk drafts no
replies to customers.

At higher volume: each new email goes on a queue and several workers read it in parallel; the unique fingerprint
on each email in the database catches a repeat, and the email row still has to be saved before the TMS post (to build)
so two workers never post the same email. Rules stay first, and the model moves to a GPU or a hosted model. The TMS
client still needs retries, passing the desk's booking id as the TMS reference, so a retry never makes a second booking. Three numbers are watched each day: wrong bookings found by the manager, the share sent to manual
review, and misses by cause (the week's starting point: 24 wrong bookings in 500 emails, 21% to manual review).
Estimate, not measured: at about 1,000 emails a day the week's share of model calls gives about 678 calls a day,
about 0.9 hours of model time on the laptop CPU or 0.6 hours at the GPU median (`backend/poc/volume/results.md`).

What SLIC would share to go live: read access to the bookings mailbox, the TMS's API documentation and a test account,
three months of past bookings (to fill the lanes table with real counts), the customer list with each customer's service
profile, and the team names that own each label.

## 10. Planning: vehicles, drivers, routes and temperature

Planning starts from an approved booking in the TMS and has three parts.

1. Which vehicle and driver take which loads. This is an assignment problem with hard limits: pallet capacity (22 on the
   largest vehicle in the demo data), reefer or not for chilled and frozen loads, the driver's licence class, work and
   rest hours, availability (vehicles off the road, drivers not rostered), and temperature classes that cannot share one
   trailer setpoint. Google OR-Tools (Apache-2.0, github.com/google/or-tools) has a constraint solver, CP-SAT, that
   takes these limits as rules and returns a plan or says none exists.
2. The order of stops on each run. VROOM (BSD-2-Clause, github.com/VROOM-Project/vroom) solves vehicle routing with
   time windows and capacities. It asks OSRM (BSD-2-Clause, github.com/Project-OSRM/osrm-backend) for travel times on
   OpenStreetMap roads. Both run on SLIC's own server.
3. Temperature while the load moves. The cold-chain checks already in `backend/app/cold_chain.py` (excursions above
   +5 °C chilled or -18 °C frozen, and gaps in the log) take readings in a plain list. A telematics feed would fill
   that list every few minutes instead of a file at the end of the run, so an excursion shows while the truck is still
   on the road.

Licences and activity were read on the GitHub API on 17 Dec 2026; all three repositories had commits in December 2026.

What SLIC would share for this: the fleet list (registration, pallet capacity, reefer or not, home depot), the driver
roster with licence classes and rostered hours, depot and customer addresses with receiving windows, the telematics
provider and how its data can be read (API or export), and a month of past run sheets, so a plan can be compared with
what the planners did.

## 11. A booking form that learns

Each step goes live only after it makes no more wrong bookings than before on a held-out set that nobody
tuned on.

1. Learn from the manager's corrections. In demo v2 `audit_log` keeps the old and new values of every change made by
   email and every rejection, and `lanes` keeps each customer's usual runs. The next step writes the correction back:
   when the manager fixes a pickup suburb or a pallet count, that customer's lane or default changes with it, and an
   approved booking on a new lane adds that lane. Data needed: the corrections themselves. The Review page has no edit
   yet, only approve and reject, so that edit is built first. Nothing is written back in demo v2; `times_used` is set by
   hand in the made-up data.
2. Build the lanes from SLIC's past bookings. Three months of bookings from the TMS give each customer's real lanes,
   their usual temperature and pallet count, and how often each one runs (`times_used`). The defaults then come from
   what SLIC moved. Data needed: a TMS export of three months of bookings with customer, pickup,
   delivery, date, pallets and temperature.
3. Only if the first two steps leave too many emails for a person: fine-tune a small model on SLIC's corrected emails
   (the email and the booking a person confirmed), on SLIC's own machine. It replaces the current model only if it
   scores better on the held-out set. Data needed (Assumption: a few thousand): emails with a booking or label a person
   checked, with a held-out part kept apart.
