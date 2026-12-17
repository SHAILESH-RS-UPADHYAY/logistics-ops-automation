---
title: Booking desk, demo v2
subtitle: What was built after the interview of 16 Dec 2026, and how it scored
date: 17 December 2026
---

## 1. Why this version

In the interview the demo read one clean booking email. Darpan Jain described how SLIC's booking desk works: short
emails from customers who expect SLIC to know their details, four kinds of service, changes on old threads, and a
manager who approves what goes into the TMS. This version builds points 1 to 8 of that process on made-up data.

## 2. The process

1. Decide first whether an email is a booking. Confirmations on old threads and other mail are kept
   apart from new bookings.
2. A short email ("nine pallets from here to there, chiller") must become a complete booking.
3. Four services: local run, linehaul run, storage customer, cross-dock customer. Existing clients do not
   write "storage".
4. Same state is local, different states is linehaul, worked out from the postcodes.
5. Each customer's default lanes live in a database. A standard form lists the required fields; the
   email fills some and the database the rest.
6. A complete booking goes straight into the TMS. The manager approves it (keep) or
   disapproves it (delete from the TMS). Disapproved and incomplete emails go to a manual review list.
7. Every email gets a label (service, inquiry, tracking or ETA, time slot, warehouse, linehaul
   team, manual review), and the desk acts on the label.
8. Each day's emails are scanned. An email about an existing booking updates it and never creates a second one.
9. The program level: the whole system, beyond the spreadsheet.
10. Later: vehicles, drivers, routes, temperature and telematics.
11. A form that fills itself from the data it has and learns from each new entry.

## 3. What was built on 17 Dec

Table 1. Points 1 to 8 and what the desk does.

| Point | What the desk does |
| --- | --- |
| 1, 7 | Labels every email with rules first and asks qwen3:4b only when the rules are unsure. A short email that is a reply or says thanks, and matches no keyword rule, is a confirmation. |
| 2, 5 | Fills the fields an email leaves out from the customer's most used lane, and records where each value came from (email, lane or profile). |
| 3, 4 | Storage and cross-dock come from the customer's profile. Otherwise local or linehaul comes from the states of the two suburbs. |
| 6 | Posts a complete booking to the TMS as pending. Approve keeps it; reject deletes it and moves the email to manual review. |
| 8 | Runs a day oldest first. Finds the booking an email is about by thread, then PO, then customer, lane and date, and changes it, keeping old and new values. |

The screen has three new pages: Today's inbox (the Run button and every email with its label and team), Review (each
TMS entry with a source tag per field, old and new values for a change, Approve and Reject), and Manual review (each
email with the reason). 237 tests pass with 98% of lines and branches covered; ruff, and mypy in strict mode, are
clean.

## 4. Results

The desk ran twice, each time on an empty database, and its logic did not change after either run.

The held-out set is 60 new emails over two days, not used while building the rules. The week is 500 emails over five days, 100 a day, from 18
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
| Time | 100 s, laptop Ollama outside Docker | 28.2 min on the laptop CPU in Docker, 17.8 emails a minute |

Most misses come from three causes. The other misses, grouped by cause, are in `backend/poc/volume/misses.md`.

- Invented temperature. Cause: when an email names no temperature, the model fills one in and completion trusts it;
  this sent 7 held-out and 49 week bookings to review and caused 15 of the week's 24 wrong bookings. Fix: keep a temperature only when its wording is in the email.
- Forwarded emails cut. Cause: the text cleaner cuts at the forwarded "From:" line, so 14 of the week's 15 forwarded
  bookings missed and 3 were booked wrong. Fix: keep the forwarded body and read the original sender from it.
- Short-email confirmation rule. Cause: an email of 30 words or fewer that is a reply or says thanks becomes a
  confirmation; this caused 5 of the 8 held-out label misses and 15 in the week. Fix: apply it only when the email
  asks for nothing.

None of these fixes is applied or tested yet, so the scores above are the scores of the code as it was run.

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
times orders the stops within delivery windows. Telematics and reefer readings feed the cold-chain checks the
take-home already has. SLIC would share the fleet list, driver rosters and depot and customer receiving windows.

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

Code: https://github.com/SHAILESH-RS-UPADHYAY/logistics-ops-automation
