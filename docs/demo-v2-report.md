---
title: Booking desk, demo v2
subtitle: What I built after the interview of 16 Dec 2026, and how it scored
date: 17 December 2026
---

## 1. What I took from the interview

SLIC's booking process, as it was explained in the interview, in 11 points:

1. First decide whether an email is a booking. Confirmations on old threads and other mail are kept apart from new
   bookings.
2. A short email ("nine pallets from here to there, chiller") must become a complete booking.
3. There are four services: local run, linehaul run, storage customer and cross-dock customer. Existing clients do not
   write "storage".
4. Same state is local and different states is linehaul, worked out from the postcodes.
5. Each customer's default lanes live in a database. The email fills some fields of the booking form and the database
   fills the rest.
6. A complete booking goes straight into the TMS. The manager approves it (keep) or disapproves it (delete from the
   TMS). Disapproved and incomplete emails go to a manual review list.
7. Every email gets a label (service, inquiry, tracking or ETA, time slot, warehouse, linehaul team, manual review),
   and the desk acts on the label.
8. Each day's emails are scanned. An email about an existing booking updates it and never creates a second one.
9. The program level: the whole system, beyond a spreadsheet.
10. Later: vehicles, drivers, routes, temperature and telematics.
11. A form that fills itself from the data it has and learns from each new entry.

## 2. What my first demo was missing

The take-home demo read one clean booking email at a time and returned one booking, with a duplicate check, master-data
checks and the cold-chain, POD and invoice checks. Against the 11 points it had these gaps:

- It sorted emails into five kinds and sent everything except a single new booking to a person. Confirmations were
  not kept apart, and nothing went to a team.
- A short email with missing fields failed its checks. Nothing filled the gaps from the customer's usual lanes.
- It had no service types, so no local, linehaul, storage or cross-dock.
- Nothing went into a TMS. The screen's Approve and Reject buttons ran on sample data, and there was no manual review
  list.
- It had no daily run, and a later email could not change or cancel an earlier booking.
- Points 9 to 11 were not covered.

## 3. What I built to close those gaps

Table 1. Points 1 to 8 and what the desk does now.

| Point | What the desk does |
| --- | --- |
| 1, 7 | Labels every email with rules first and asks a small local model (qwen3:4b) only when the rules are unsure. Each label goes to its team. |
| 2, 5 | Fills the fields an email leaves out from the customer's most used lane, and shows where each value came from (email, lane or profile). |
| 3, 4 | Storage and cross-dock come from the customer's profile. Otherwise local or linehaul comes from the states of the two suburbs. |
| 6 | Posts a complete booking to the TMS as pending. Approve keeps it; reject deletes it and moves the email to manual review. |
| 8 | Runs a day's mail oldest first. Finds the booking a later email is about by thread, then PO, then customer, lane and date, and changes it, keeping old and new values. |

The screen has three new pages: Today's inbox, Review (with Approve and Reject) and Manual review. 237 tests pass with
98% of lines and branches covered.

## 4. The data it was built and tested on

All of it is made up. The rules were built on 30 tuning emails. The held-out set is 60 new emails over two days, not
used while building the rules. The week is 500 emails over five days, 100 a day, from 18 made-up customers with real
suburbs and postcodes. The week's generator was written with this build and uses the same date rules as the desk, so
the week tests volume and speed more than accuracy. The held-out set is the better measure of accuracy.

## 5. Results

The desk ran each set once, on an empty database, and its logic did not change after either run.

Table 2. Scores of the two runs. The six scored fields are customer, pickup, delivery, date, pallets and temperature;
the PO is not scored.

| Measure | Held-out, 60 emails | Week, 500 emails |
| --- | --- | --- |
| Label right | 52 (87%) | 473 (95%) |
| Team right | 40 (67%) | 386 (77%) |
| Action right (booked, updated, cancelled, filed, review) | 42 (70%) | 400 (80%) |
| Bookings created correctly | 11 of 20 | 116 of 204 |
| Fields right, on bookings both expected and created | 71 of 72 | 815 of 840 |
| Service type right, same bookings | 12 of 12 | 139 of 140 |
| Changes and cancellations matched to the right booking | 2 of 9 | 58 of 94 |
| Wrong bookings put in the TMS | 2 | 24 |
| Sent to manual review (the answer key expects) | 18, 30% (7) | 107, 21% (13) |
| Settled by rules alone, no model call | 25 | 182 |
| Time | 100 s, laptop Ollama outside Docker | 28.2 min on the laptop CPU in Docker, 17.8 emails a minute |

Most misses come from three causes:

- Invented temperature. Cause: when an email names no temperature, the model fills one in and completion trusts it.
  This sent 7 held-out and 49 week bookings to review and caused 15 of the week's 24 wrong bookings. Fix: keep a
  temperature only when its wording is in the email.
- Forwarded emails cut. Cause: the text cleaner cuts at the forwarded "From:" line, so 14 of the week's 15 forwarded
  bookings missed and 3 were booked wrong. Fix: keep the forwarded body and read the original sender from it.
- Short-email confirmation rule. Cause: an email of 30 words or fewer that is a reply or says thanks becomes a
  confirmation. This caused 5 of the 8 held-out label misses and 15 in the week. Fix: apply the rule only when the
  email asks for nothing.

None of these fixes is applied or tested yet, so the scores above are for the code as it was run. With 24 wrong
bookings in 500 emails, the manager's approval step has to stay.

## 6. How the whole system works at scale

<figure><svg viewBox="0 0 760 165" width="100%" font-family="IBM Plex Sans" font-size="11" fill="#1c2430"><defs><marker id="a" viewBox="0 0 8 8" refX="8" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8z" fill="#566170"/></marker></defs><rect x="0" y="10" width="80" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="40.0" y="31" text-anchor="middle">Mailbox</text><line x1="80" y1="27" x2="98" y2="27" stroke="#566170" marker-end="url(#a)"/><rect x="100" y="10" width="80" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="140.0" y="31" text-anchor="middle">Daily run</text><line x1="180" y1="27" x2="198" y2="27" stroke="#566170" marker-end="url(#a)"/><rect x="200" y="10" width="80" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="240.0" y="31" text-anchor="middle">Triage</text><line x1="280" y1="27" x2="298" y2="27" stroke="#566170" marker-end="url(#a)"/><rect x="300" y="10" width="90" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="345.0" y="31" text-anchor="middle">Completion</text><line x1="390" y1="27" x2="408" y2="27" stroke="#566170" marker-end="url(#a)"/><rect x="410" y="10" width="100" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="460.0" y="31" text-anchor="middle">TMS, pending</text><line x1="510" y1="27" x2="528" y2="27" stroke="#566170" marker-end="url(#a)"/><rect x="530" y="10" width="80" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="570.0" y="31" text-anchor="middle">Review</text><line x1="610" y1="27" x2="628" y2="27" stroke="#566170" marker-end="url(#a)"/><rect x="630" y="10" width="130" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6" stroke-dasharray="4 3"/><text x="695.0" y="31" text-anchor="middle">Planning</text><line x1="240" y1="44" x2="240" y2="78" stroke="#566170" marker-end="url(#a)"/><rect x="180" y="80" width="120" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="240.0" y="101" text-anchor="middle">Team lists</text><line x1="270" y1="44" x2="325" y2="78" stroke="#566170" marker-end="url(#a)"/><rect x="315" y="80" width="160" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="395.0" y="101" text-anchor="middle">Change and cancel match</text><line x1="465" y1="80" x2="465" y2="46" stroke="#566170" marker-end="url(#a)"/><line x1="570" y1="44" x2="570" y2="78" stroke="#566170" marker-end="url(#a)"/><rect x="520" y="80" width="110" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="575.0" y="101" text-anchor="middle">Manual review</text><line x1="610" y1="44" x2="665" y2="78" stroke="#566170" marker-end="url(#a)"/><rect x="650" y="80" width="110" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6" stroke-dasharray="4 3"/><text x="705.0" y="101" text-anchor="middle">Learning</text><path d="M705 114 V150 H305 V46" fill="none" stroke="#566170" stroke-dasharray="4 3" marker-end="url(#a)"/><text x="420" y="146" font-size="9.5" fill="#566170">corrections update lanes and defaults</text><text x="598" y="7" font-size="9.5" fill="#566170">approved</text><text x="574" y="62" font-size="9.5" fill="#566170">rejected</text></svg><figcaption>Figure 1. The whole desk. Solid boxes are built; dashed boxes (planning, learning) are the roadmap. Incomplete emails also go to manual review.</figcaption></figure>

One day, end to end: the daily run reads the mailbox oldest first and skips anything already seen. Triage labels each
email. A new booking is completed from the customer's lanes and profile and posted to the TMS as pending; a change or
cancellation is matched to its booking and applied to it; inquiries, ETA, slot and warehouse emails go on team lists.
The manager approves or rejects on the Review page, and rejected or incomplete emails go to manual review. Later,
approved bookings will feed planning and the manager's corrections will feed learning (neither is built yet).

What the week measured: 500 emails in 28.2 minutes on the laptop CPU in Docker, 17.8 emails a minute. The rules
settled 182 of 500 (36%) with no model call, and the 339 model calls took most of the time, about 5.0 s each.

Intake. In production the mailbox is read through its provider's API (Microsoft Graph for Outlook, the Gmail API for
Google Workspace). A scheduler starts the run before the desk opens and again during the day. At higher volume each new
email goes on a queue and several workers read it in parallel, since each email is handled on its own; each email has
a unique fingerprint in the database. For two workers never to post the same email to a real TMS, the email row has to
be saved before the TMS post; that order is still to build. The demo runs one worker and has no queue.

The model. Rules go first, because every email they settle costs no model time. At volume the model runs on a GPU or
as a hosted model. Estimate, not measured: at ten times the week, about 1,000 emails a day, the same share of model
calls gives about 678 calls a day (339 calls / 5 days x 10). That is about 0.9 hours of model time a day at the
measured CPU rate (678 x 5.0 s), or about 0.6 hours at the 3.45 s median measured earlier on the laptop GPU
(678 x 3.45 s).

Data. SQLite moves to PostgreSQL with the same tables: customers, places, lanes, emails, bookings and the audit log.
The lanes table is rebuilt from three months of SLIC's past bookings, so the defaults come from what SLIC moved. The
audit log keeps old and new values of every change, for the retention period SLIC sets.

The TMS client. It makes the same four calls the demo makes (post, update, set status, delete) against SLIC's TMS. Each
post already carries the desk's booking id. Still to build: retries when the TMS is slow or down, with the real client
passing that booking id as the TMS reference, so a retry never creates a second booking in the TMS.

People. The manager approves or rejects every booking before it stays in the TMS, and someone works the manual review
list (a filter per team is not built yet). The desk drafts no replies to customers.

Monitoring. Three numbers each day: wrong bookings found by the manager, the share of email sent to manual review, and
the misses by cause. The week gives the starting point: 24 wrong bookings in 500 emails and 21% sent to manual review.
A screen for these is not built yet.

Planning and learning use the same data. Planning reads approved bookings from the TMS and the same customers and
places. Learning writes the manager's corrections back to the lanes and defaults that completion already reads, using
the old and new values in the audit log.

## 7. How the remaining points will be built

### Point 9, the program level

What it does: runs the desk every day on SLIC's real mailbox and TMS, as in section 6.

Build steps:

1. Write the mailbox adapter for the provider's API and the TMS client for the four calls.
2. Put the daily run on a schedule, once before the desk opens and then through the day at times agreed with the desk.
3. Move the store to PostgreSQL and add a sign-in and an edit button to the manager's screen.
4. Add the queue and workers when the daily volume needs them.

Tools: the mailbox provider's API, a scheduler (cron or Windows Task Scheduler), PostgreSQL, and the existing FastAPI
service and screen.

What SLIC shares: read access to the bookings mailbox, the TMS API documentation with a test account, three months of
past bookings, the customer list with each customer's service profile, and the team that owns each label.

How it plugs in: the labels, completion and matching code stay as they are. The JSON mailbox folder and the TMS table
are replaced by the two adapters, the store moves to PostgreSQL, and the manager's screen gets a sign-in and an edit
button.

### Point 10, transport planning

What it does: turns approved bookings into runs, with a vehicle, a driver and an order of stops, and watches
temperature while the load moves.

Build steps:

1. Assign vehicles and drivers with Google OR-Tools (its CP-SAT solver) within hard limits: pallet capacity (22 on the
   largest vehicle in the demo data), reefer or not, licence class, work and rest hours, availability, and temperature
   classes that cannot share one trailer setpoint. It returns a plan or says none exists.
2. Order the stops on each run with VROOM, using OSRM travel times on OpenStreetMap roads, within delivery windows.
   Both run on SLIC's own server.
3. Feed telematics and reefer readings into the cold-chain checks the take-home already has (above +5 °C chilled or
   -18 °C frozen, and gaps in the log), so an excursion shows while the truck is still on the road.
4. Compare each plan with a month of the planners' own run sheets before anyone relies on it.

Tools: Google OR-Tools, VROOM, OSRM, and the existing cold-chain checks.

What SLIC shares: the fleet list (registration, pallet capacity, reefer or not, home depot), the driver roster with
licence classes and hours, depot and customer addresses with receiving windows, the telematics provider and how its
data can be read, and a month of past run sheets.

How it plugs in: planning reads only approved bookings, and a planner accepts each plan, the same way the manager
approves each booking.

### Point 11, learning

What it does: makes the booking form fill itself better over time from what SLIC corrects and what SLIC has moved.

Build steps:

1. Add the edit button to the Review page. When the manager fixes a pickup suburb or a pallet count, that customer's
   lane or default changes with it, and an approved booking on a new lane adds that lane.
2. Rebuild the lanes from three months of past bookings: each customer's real lanes, usual temperature and pallet
   count, and how often each one runs.
3. Only if the first two steps leave too many emails for a person, fine-tune a small model on SLIC's corrected emails,
   on SLIC's own machine, and use it only if it scores better on a held-out set.

Each step goes live only if it makes no more wrong bookings than before on a held-out set nobody tuned on.

Tools: the lanes table and audit log the desk already has, and for step 3 a fine-tuning run on a small open model.

What SLIC shares: the manager's corrections (they come from using the edit button), a TMS export of three months of
bookings, and for step 3 a few thousand checked emails (an assumption, to confirm).

How it plugs in: completion already reads the lanes and defaults, so corrected lanes reach new bookings with no other
change.

## 8. The first two weeks with SLIC's real data

1. Connect a test account on the TMS API and read the bookings mailbox without changing it.
2. Build the lanes table from three months of past bookings.
3. Fix the three causes above, then run a week of real mail in shadow mode: the desk labels and books into the test
   TMS while the team works as today, and every difference is counted.
4. Score that week by hand on a sample, report the wrong-booking count first, and agree with the manager which checks
   a booking must pass before it reaches the Review page.
5. Add the edit button and the lane updates (learning, step 1), and collect the fleet, roster and window data for
   planning.

Code: https://github.com/SHAILESH-RS-UPADHYAY/logistics-ops-automation
