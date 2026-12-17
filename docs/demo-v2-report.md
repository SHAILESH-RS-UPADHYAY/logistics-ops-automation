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
9. The program level: the whole system, beyond the spreadsheet.
10. Later: vehicles, drivers, routes, temperature and telematics.
11. A form that fills itself from the data it has and learns from each new entry.

## 2. What my first demo was missing

The take-home demo read one clean booking email at a time and returned one booking, with a duplicate check, master-data
checks and the cold-chain, POD and invoice checks. Against the 11 points it had these gaps:

- It did not decide whether an email was a booking. Every email was treated as one.
- A short email with missing fields failed its checks. Nothing filled the gaps from the customer's usual lanes.
- It had no service types, so no local, linehaul, storage or cross-dock.
- Nothing went into a TMS, and there was no approve, reject or manual review list.
- Emails had no labels and no teams.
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

## 6. How it scales

<figure><svg viewBox="0 0 680 120" width="100%" font-family="IBM Plex Sans" font-size="11" fill="#1c2430"><defs><marker id="a" viewBox="0 0 8 8" refX="8" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8z" fill="#566170"/></marker></defs><rect x="0" y="10" width="80" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="40.0" y="31" text-anchor="middle">Mailbox</text><line x1="80" y1="27" x2="98" y2="27" stroke="#566170" marker-end="url(#a)"/><rect x="100" y="10" width="80" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="140.0" y="31" text-anchor="middle">Daily run</text><line x1="180" y1="27" x2="198" y2="27" stroke="#566170" marker-end="url(#a)"/><rect x="200" y="10" width="80" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="240.0" y="31" text-anchor="middle">Triage</text><line x1="280" y1="27" x2="298" y2="27" stroke="#566170" marker-end="url(#a)"/><rect x="300" y="10" width="90" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="345.0" y="31" text-anchor="middle">Completion</text><line x1="390" y1="27" x2="408" y2="27" stroke="#566170" marker-end="url(#a)"/><rect x="410" y="10" width="110" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="465.0" y="31" text-anchor="middle">TMS, pending</text><line x1="520" y1="27" x2="538" y2="27" stroke="#566170" marker-end="url(#a)"/><rect x="540" y="10" width="140" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="610.0" y="31" text-anchor="middle">Review screen</text><line x1="240" y1="44" x2="240" y2="74" stroke="#566170" marker-end="url(#a)"/><rect x="170" y="76" width="140" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="240.0" y="97" text-anchor="middle">Team lists</text><line x1="610" y1="44" x2="610" y2="74" stroke="#566170" marker-end="url(#a)"/><rect x="530" y="76" width="150" height="34" rx="4" fill="#f1f3f6" stroke="#8a96a6"/><text x="605.0" y="97" text-anchor="middle">Manual review</text><line x1="345" y1="44" x2="560" y2="76" stroke="#566170" marker-end="url(#a)"/></svg><figcaption>Figure 1. One day of mail through the desk. Triage files inquiries, ETA, slot and warehouse emails on team lists; anything incomplete or rejected goes to manual review.</figcaption></figure>

In the demo the mailbox is a folder of JSON files, the TMS is a table behind four calls (post, update, set status,
delete) and a person starts each day's run. In production the mailbox is read through its provider's API (Outlook or
Gmail, to confirm), a scheduler starts the run before the desk opens, the database moves from SQLite to PostgreSQL,
and a TMS client makes the same four calls against SLIC's TMS. The manager's screen needs a sign-in and an edit button.

Measured on the week: 500 emails took 28.2 minutes on the laptop CPU in Docker, 17.8 emails a minute. The rules
settled 182 of 500 (36%) with no model call, and the 339 model calls took most of the time, about 5.0 s each.

Estimate, not measured: at ten times the week's volume, about 1,000 emails a day, the same share of model calls gives
about 678 calls a day (339 calls / 5 days x 10). That is about 0.9 hours of model time a day at the CPU rate, or about
0.6 hours at the 3.45 s median measured on the laptop GPU earlier. So higher volume needs three things, in this
order: more rules first, to cut model calls; a GPU for the model; and more workers reading the mailbox in parallel,
since each email is handled on its own.

## 7. What is not built yet from the interview

- Point 9, the program level. The parts are the mailbox adapter, the daily run, triage, completion, the TMS client and
  the review screen, set up as in section 6. SLIC would share mailbox access, the TMS API documentation with a test
  account, and the customer list.
- Point 10, transport planning. Approved bookings go to Google OR-Tools, which assigns vehicles and drivers within hard
  limits: pallets per trailer, reefer or dry, temperature class, licence class, work and rest hours, availability.
  VROOM with OSRM travel times orders the stops within delivery windows. Telematics and reefer readings feed the
  cold-chain checks the take-home already has. SLIC would share the fleet list, driver rosters and receiving windows.
- Point 11, learning. First, the manager's corrections update the customer's lanes and defaults, which needs the edit
  button on the Review page. Second, the lanes are rebuilt from three months of SLIC's past bookings. Third, only if
  needed, a small model is fine-tuned on corrected emails and kept only if it scores better on a held-out set.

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
