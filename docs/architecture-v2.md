# Booking desk, demo v2: how it fits together

Written 17 Dec 2026. The desk reads one day of the bookings mailbox, labels every email, books what it can complete,
changes or cancels the bookings that later emails are about, and puts everything else on a team's list or in front of
a person. The TMS and the mailbox are stand-ins (a SQLite table and a folder of JSON files).

```mermaid
flowchart LR
    subgraph adapters["Adapters"]
        mail["Mailbox<br/>demo: JSON folder per day<br/>prod: the mailbox API<br/>(Outlook or Gmail, to confirm)"]
        tmsin["TMS<br/>demo: tms_bookings table<br/>prod: SLIC's TMS API"]
        tele["Telematics and reefer<br/>roadmap"]
        pods["PODs<br/>checks built in app/pods.py,<br/>no adapter yet"]
    end
    subgraph store["Store"]
        db[("demo: SQLite<br/>prod: PostgreSQL<br/>customers, places, lanes,<br/>emails, bookings, audit_log")]
    end
    subgraph work["Work"]
        rules["Rules<br/>labels, completion,<br/>service type, matching"]
        model["Small model, qwen3:4b in Ollama<br/>labels when rules are unsure;<br/>reads every booking that is<br/>not an order form"]
        solvers["Solvers<br/>OR-Tools, VROOM + OSRM<br/>roadmap"]
    end
    screen["Review screen<br/>approve, reject,<br/>manual review"]
    mail -- "daily run" --> rules
    rules <--> model
    rules <--> db
    pods -.-> db
    tele -.-> db
    db -.-> solvers
    rules -- "complete booking,<br/>pending" --> tmsin
    solvers -.-> screen
    db --> screen
    screen -- "approve sets status,<br/>reject deletes" --> tmsin
```

One email, start to end: the daily run reads the day's mail oldest first and skips anything seen before. Rules label
each email and ask the small model only when they are not sure. A new booking is read (order-form parser, else the
model), completed from the customer's usual lane and profile, given its service type from the postcodes or the profile,
and posted to the TMS as pending. A change or cancellation finds its booking by thread, then PO, then customer, lane
and date, and changes exactly that one. Everything else goes on a team's list. Anything the desk is not sure of goes
to manual review with the reason. Every change writes old and new values to `audit_log`.

## At scale

At higher volume: each new email goes on a queue and several workers read it in parallel; the unique fingerprint
on each email in the database catches a repeat, and the email row still has to be saved before the TMS post (to build)
so two workers never post the same email. Rules stay first, and the model moves to a GPU or a hosted model. The TMS
client still needs retries, passing the desk's booking id as the TMS reference, so a retry never makes a second booking. Three numbers are watched each day: wrong bookings found by the manager, the share sent to manual
review, and misses by cause (the week's starting point: 24 wrong bookings in 500 emails, 21% to manual review).
Estimate, not measured: at about 1,000 emails a day the week's share of model calls gives about 678 calls a day,
about 0.9 hours of model time on the laptop CPU or 0.6 hours at the GPU median (`backend/poc/volume/results.md`).

## The 11 points from the interview, mapped

| # | What was asked | Where it is |
| --- | --- | --- |
| 1 | Booking or not first; keep confirmations and old threads apart | `app/triage.py`, `triage()`: the label comes before any action; when no keyword rule fires, an email of 30 words or fewer that is a reply or has a thanks or confirm word is a confirmation |
| 2 | Short emails become complete bookings | `app/completion.py`, `complete()` and `best_lane()` |
| 3 | Local, linehaul, storage, cross-dock; existing clients do not write "storage" | `app/bookings.py`, `service_for()`; the profile is in `customers.service_profile` |
| 4 | Same state is local, different states is linehaul, from postcodes | `service_for()` with the `places` table (postcode and state per suburb) |
| 5 | Default lanes in a DB; email fills some fields, DB the rest | `lanes` table (`app/store.py`); each field's source is saved in `bookings.field_sources` and shown on the Review page |
| 6 | Post to the TMS; approve keeps, disapprove deletes; manual review list | `app/tms.py` (`FakeTms`), `app/inbox.py` `approve()` and `reject()`, `GET /review/manual` |
| 7 | Label every email, then act on the label | `app/inbox.py`, `process()` and `_act()`; labels in `triage.Label`, teams in `triage.TEAM` |
| 8 | Daily scan updates bookings, never duplicates them | `POST /inbox/run`, `app/daily.py`; matching in `_thread_bookings()` and `_find_original()`, duplicate checks in `process()` and `_open_days_of_order()` |
| 9 | The program level | `docs/roadmap.md`, section 9. Plan only |
| 10 | Vehicles, drivers, routes, temperature, telematics | `docs/roadmap.md`, section 10. Plan only |
| 11 | A form that fills itself and learns | `docs/roadmap.md`, section 11. Plan only |

## Folder map (new or changed for demo v2)

```text
backend/
  app/
    store.py        SQLite: schema, seed from poc/master.py, load master data, audit log
    bookings.py     service types, places and lanes, service_for()
    extraction.py   the reading prompt and the call to Ollama, shared with triage
    intake.py       thread headers on an email, and the day in the duplicate key
    triage.py       labels and teams: rules, then the small model, then manual review
    completion.py   fills a draft booking from the usual lane and the profile; field sources
    inbox.py        one email end to end; changes, cancellations, approve, reject
    tms.py          TmsClient (four calls) and FakeTms on the tms_bookings table
    daily.py        the daily run from the command line
    main.py         HTTP routes, including /inbox/run, /review/today, /review/manual
  data/inbox/       the mailbox stand-in: one folder per day
  poc/
    master.py       18 made-up customers, 32 suburbs with real postcodes, 30 lanes
    inbox_tuning.json         30 emails the rules were built on
    holdout/inbox_holdout.json 60 new emails, not used while building the rules
    inbox_eval.py             scores a keyed inbox on an empty database
    volume/                   generator, answer key and results of the week of 500 (emails in data/inbox/)
frontend/           Today's inbox, Review and Manual review pages
```

## What is real and what is a stand-in

- Real: the labelling rules, the model calls (qwen3:4b in Ollama, run on a laptop; SLIC would run it on its own server),
  completion, service type, update matching, the SQLite records and the audit log, the screens, and every number in the
  results files.
- Stand-ins: the TMS is the `tms_bookings` table, the mailbox is a folder of JSON files, and all customers, lanes,
  senders and emails are made up. Suburb names and postcodes are real (checked against the
  matthewproctor/australianpostcodes list).
- Not built: points 9 to 11 above, a scheduler (a person starts each run), an edit for the manager, login on the
  manager's screen, and replies to customers.
