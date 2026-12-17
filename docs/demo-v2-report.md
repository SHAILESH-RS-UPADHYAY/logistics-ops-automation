---
title: Booking desk, demo v2
subtitle: What was built after the interview of 16 Dec 2026, and how it scored
date: 17 December 2026
---

## 1. Why this version

In the interview the demo read one clean booking email. Darpan Jain described how SLIC's booking desk works: short
emails from customers who expect SLIC to know their details, four kinds of service, changes on old threads, and a
manager who approves what goes into the TMS. This version builds points 1 to 8 of that process on made-up data.

## 2. The process, as I understood it

1. [11:30 to 14:07] Decide first whether an email is a booking. Confirmations on old threads and other mail are kept
   apart from new bookings.
2. [12:46] A short email ("nine pallets from here to there, chiller") must become a complete booking.
3. [14:07] Four services: local run, linehaul run, storage customer, cross-dock customer. Existing clients do not
   write "storage".
4. [16:51] Same state is local, different states is linehaul, worked out from the postcodes.
5. [17:40 to 17:47] Each customer's default lanes live in a database. A standard form lists the required fields; the
   email fills some and the database the rest.
6. [14:57, 17:47 to 18:30] A complete booking goes straight into the TMS. The manager approves it (keep) or
   disapproves it (delete from the TMS). Disapproved and incomplete emails go to a manual review list.
7. [18:30, 19:46 to 20:45] Every email gets a label (service, inquiry, tracking or ETA, time slot, warehouse, linehaul
   team, manual review), and the desk acts on the label.
8. [21:19] Each day's emails are scanned. An email about an existing booking updates it and never creates a second one.
9. [23:58] The program level: the whole system, beyond the spreadsheet.
10. [33:38] Later: vehicles, drivers, routes, temperature and telematics.
11. [36:15] A form that fills itself from the data it has and learns from each new entry.

## 3. What was built on 17 Dec

Table 1. Points 1 to 8, where each lives and what tests it.

| Point | What the desk does | Where in the code | Tested by |
| --- | --- | --- | --- |
| 1, 7 | Labels every email with rules first and asks qwen3:4b only when the rules are unsure; a short email that is a reply or says thanks, and matches no keyword rule, is a confirmation | `app/triage.py` | `test_triage.py`, 30 tuning emails in `test_tuning.py` |
| 2, 5 | Fills the fields an email leaves out from the customer's most used lane, and records where each value came from (email, lane or profile) | `app/completion.py`, `lanes` table | `test_completion.py` |
| 3, 4 | Storage and cross-dock from the customer's profile; otherwise local or linehaul from the states of the two suburbs | `service_for` in `app/bookings.py`, each suburb's state in `places` | `test_completion.py`, 4 tests on service type |
| 6 | Posts a complete booking to the TMS as pending; approve keeps it, reject deletes it and moves the email to manual review | `app/tms.py`, `approve` and `reject` in `app/inbox.py` | `test_inbox.py`, `test_inbox_api.py` |
| 8 | Runs a day oldest first; finds the booking an email is about by thread, then PO, then customer, lane and date; changes it, keeping old and new values | `app/inbox.py`, `POST /inbox/run`, `app/daily.py` | `test_inbox.py` (31 tests), `test_inbox_api.py` |

The screen has three new pages: Today's inbox (the Run button and every email with its label and team), Review (each
TMS entry with a source tag per field, old and new values for a change, Approve and Reject), and Manual review (each
email with the reason). 237 tests pass with 98% of lines and branches covered; ruff, and mypy in strict mode, are
clean.

## 4. Results

The desk ran twice, each time on an empty database, and its logic did not change after either run. The scorer's
service-type row was later changed to count only the bookings both expected and created, as the field row already
did.

The held-out set is 60 emails over two days, written by a separate AI agent that was given the master data but not
the rules, the completion code or the 30 tuning emails. The week is 500 emails over five days, 100 a day, from 18
made-up customers. Its generator was written with this build and reuses the desk's date rules, so the week tests
volume and speed more than accuracy.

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
| Model tokens in / out | 9,206 / 2,441 | 80,483 / 23,636 |
| Time | 100 s, laptop Ollama outside Docker (device not recorded) | 28.2 min on the laptop CPU in Docker, 17.8 emails a minute |

When an email names no temperature, the model fills one in (usually "ambient"), and completion treats it as if the email
had said it. On the held-out set that sent 7 good bookings to review and booked 1 with the wrong temperature. In the
week it sent 49 good bookings to review, 2 more went there because the model read "-18" as ambient, and it caused 15 of
the 24 wrong bookings. 29 of the week's 36 missed changes and cancellations point at a booking that never reached the
TMS (25 lost to the temperature, 3 to forwarded emails, 1 to a suburb the desk did not read).

When no keyword rule fires, a rule labels an email of 30 words or fewer as a confirmation if it is a reply or has a
thanks or confirm word. It caused 5 of the 8 held-out label misses (2 change requests, a slot request, an ETA question,
and a change that said "I'll confirm first thing tomorrow") and 15 in the week. The text cleaner cuts a forwarded email
at the forwarded "From:" line: 14 of the week's 15 forwarded bookings missed, and 3 were booked wrong. For "pals" the
model sometimes returns no pallet count and the lane fills its own (6 of the week's 31 "pals" bookings that were not forwarded, 5 of them wrong). The model
split 20 of the week's 137 stored POs with a colon, and 7 of them also changed digits (POL-4101 as POL-410:101), so 2
later emails that quoted the right PO missed their booking. In the held-out set, a bulleted email with two loads was
booked as one. The week's other misses, grouped by cause, are in `backend/poc/volume/misses.md`.

A likely fix for the temperature, not tested: keep a temperature only when its wording is in the email, the check the
desk already makes on changes. Its word list would first need "amb", "frzn" and "refrigerated", which the week's
emails use. It is not applied here, so the scores above stay the scores of the code as it was run.

## 5. What a person still does

Every booking waits for the manager to approve or reject it, as SLIC's process requires, and a change made by email
puts the booking back to pending. A cancellation that matches exactly one booking is applied at once; 15 were in the
week. Someone works the manual review list. With 24 wrong bookings in 500 emails, the approval step has to stay.
Inquiries, ETA chasers, time slots and warehouse questions are filed for their teams; the desk drafts no replies.

## 6. What is fake or missing

- The TMS is a table (`tms_bookings`) behind four calls (post, update, set status, delete) that a client for SLIC's
  TMS would have to offer.
- The mailbox is a folder of JSON files per day.
- The customers, lanes and emails are made up; the suburbs and postcodes are real.
- No scheduler: a person starts each day's run.
- The manager can approve or reject but not edit a booking, and the manager's screen has no sign-in.

## 7. Roadmap, not built yet

### Program level (9)

The services are the mailbox adapter, the daily run, triage, completion, the TMS client and the review screen. In
production the mailbox is read through its provider's API, the TMS client implements the four calls against SLIC's
TMS, the run starts on a schedule before the desk opens, and the database moves from SQLite to PostgreSQL. SLIC would
share mailbox access, the TMS API documentation with a test account, and the customer list.

### Transport planning (10)

Approved bookings go to Google OR-Tools (CP-SAT), which assigns vehicles and drivers within hard limits: pallets per
trailer, reefer or dry, temperature class, licence class, work and rest hours, availability. VROOM with OSRM travel
times orders the stops within delivery windows. Telematics and reefer readings feed the cold-chain checks already in
`app/cold_chain.py`. SLIC would share the fleet list, driver rosters and depot and customer receiving windows.

### Learning (11)

First, the manager's corrections update the customer's lanes and defaults. That needs an edit on the Review page,
which is not built; `audit_log` and the `lanes` table are where the corrections would go. Second, the lanes are
rebuilt from three months of SLIC's past bookings. Third, only if needed, a small model is fine-tuned on corrected
emails and kept only if it scores better on a held-out set.

## 8. First two weeks with SLIC's real data

1. Connect a test account on the TMS API and read the bookings mailbox (Outlook or Gmail, to confirm) without
   changing it.
2. Build the lanes table from three months of past bookings.
3. Fix the three largest causes found above (the invented temperature, the forwarded-email cut and the rule for short
   emails), then run a week of real mail in shadow mode: the desk labels and books into the test TMS while the team
   works as today, and every difference is counted.
4. Score that week by hand on a sample, report the wrong-booking count first, and agree with the manager which checks
   a booking must pass before it reaches the Review page.
5. Start step 1 of learning (an edit on the Review page, and corrections that update the lanes) and collect the fleet,
   roster and window data for planning.

## Sources

The interview recording of 16 Dec 2026 (the times are in section 2). The code: https://github.com/SHAILESH-RS-UPADHYAY/logistics-ops-automation. The
scores in `backend/poc/results/inbox_holdout.json` and in `backend/poc/volume/results.json`, `runs.json` and
`misses.md`; scores run, and misses counted, on 17 Dec 2026. The full roadmap in `docs/roadmap.md`, with the OR-Tools (Apache-2.0), VROOM and
OSRM (BSD-2-Clause) licences read on the GitHub API on 17 Dec 2026.
