# A week of booking-desk mail through the desk

500 made-up emails over 5 days, written by `generate_inbox.py` (seed 17), run day by day through POST /inbox/run on the Docker stack (CPU, qwen3:4b) on an empty database. Nothing was tuned on this week.

## Per day

| Day | Emails | Created | Updated | Cancelled | Filed | Manual review | Duplicates | Rules alone | Model calls | Seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-11 | 100 | 27 | 8 | 3 | 37 | 24 | 1 | 37 | 65 | 332.15 |
| 2026-12-14 | 100 | 21 | 8 | 4 | 38 | 28 | 1 | 35 | 71 | 342.84 |
| 2026-12-15 | 100 | 30 | 9 | 2 | 41 | 17 | 1 | 37 | 72 | 337.61 |
| 2026-12-16 | 100 | 34 | 10 | 4 | 37 | 14 | 1 | 35 | 66 | 341.84 |
| 2026-12-17 | 100 | 28 | 8 | 2 | 37 | 24 | 1 | 38 | 65 | 334.96 |

## Labels per day

| Label | 2026-12-11 | 2026-12-14 | 2026-12-15 | 2026-12-16 | 2026-12-17 |
| --- | --- | --- | --- | --- | --- |
| booking_change | 13 | 13 | 14 | 14 | 11 |
| cancellation | 5 | 5 | 5 | 5 | 5 |
| confirmation_or_old_thread | 10 | 17 | 14 | 12 | 11 |
| cross_dock | 1 | 2 | 1 | 4 | 4 |
| inquiry | 7 | 6 | 6 | 6 | 6 |
| linehaul | 6 | 3 | 5 | 8 | 6 |
| local | 18 | 14 | 21 | 22 | 17 |
| new_booking | 18 | 23 | 11 | 9 | 18 |
| other | 0 | 1 | 1 | 1 | 1 |
| storage | 2 | 2 | 3 | 0 | 1 |
| time_slot | 4 | 1 | 4 | 4 | 4 |
| tracking_eta | 10 | 8 | 7 | 9 | 10 |
| warehouse | 5 | 4 | 7 | 5 | 5 |

## Teams per day

| Team | 2026-12-11 | 2026-12-14 | 2026-12-15 | 2026-12-16 | 2026-12-17 |
| --- | --- | --- | --- | --- | --- |
| booking team | 49 | 51 | 57 | 60 | 49 |
| customer service | 17 | 15 | 18 | 20 | 17 |
| linehaul team | 4 | 1 | 0 | 0 | 4 |
| manual review | 24 | 28 | 17 | 14 | 24 |
| warehouse team | 5 | 4 | 7 | 5 | 5 |

## Against the answer key

| Measure | Result |
| --- | --- |
| Label right | 473 of 500 (95%) |
| Team right | 386 of 500 (77%) |
| Action right (booked, updated, cancelled, filed, review) | 400 of 500 (80%) |
| Bookings created correctly | 116 of 204 (57%) |
| Fields right on those bookings | 815 of 840 (97%) |
| Service type right | 139 of 204 (68%) |
| Changes and cancellations matched | 58 of 94 (62%) |
| Wrong bookings put in the TMS | 24 |
| Sent to manual review | 107 (the key expects 13) |
| Settled by rules alone, no model call | 182 of 500 (36%) |
| Model tokens in / out | 80,483 / 23,636 |
| Time for all 500 emails | 1689.4 s |

## Speed

- 500 emails in 28.2 minutes of run time: 17.8 emails a minute on this laptop's CPU (i7-12700H) in Docker.
- 182 of 500 emails (36%) were settled by the rules with no model call; 339 model calls took the rest of the time, about 5.0 s a call on average.
- The slowest step is the model call. An email the rules settle takes about 3.6 ms (poc/results/deployed.json).
- Ten times this volume, about 1000 emails a day, is about 678 model calls a day: 0.9 hours at this CPU rate, or about 0.6 hours at the 3.45 s median measured on the laptop GPU (poc/results/deployed.json). The rules and the database need no change for that.
## Where the misses come from

Counted by hand from the run's database on 17 Dec 2026; nothing was changed after the run.

- 50 bookings went to manual review as a temperature conflict, and 15 of the 24 wrong bookings have the wrong
  temperature. The emails named no temperature; the model filled one in ("ambient") and completion treated it as
  stated. The held-out set found the same problem.
- 28 changes, cancellations and chasers found no booking, mostly because the booking they point at was one of the
  above and never reached the TMS.
- 11 forwarded bookings went to review with no delivery date: the text cleaner drops what sits below the
  "Forwarded message" line, which is where the order is.
- 6 bookings have the wrong pallet count. "11 pals" was not read as a pallet count, and the customer's usual lane
  filled in its own number.
