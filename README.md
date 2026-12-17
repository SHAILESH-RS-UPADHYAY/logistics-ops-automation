# Logistics operations automation

A proposal for automating the back office of a transport and logistics operation, with a proof of concept that runs
four of its checks on test data, and a booking desk added after the interview that reads a day of booking emails. It
was written for a take-home task. The report, the cost model and the deck are in `deliverables/`.

## Demo v2 (after the interview, 17 Dec)

After the interview of 16 Dec 2026, the booking service grew into the booking desk SLIC described. It reads a whole
day of the bookings mailbox (a folder of made-up JSON emails here), labels every email, completes short bookings from each
customer's usual lanes, and puts them in the TMS (a SQLite table here) for the manager to approve or reject. Later
emails change the booking they are about. The short report is `deliverables/Booking-Desk-Demo-v2_Report.pdf`, and the
plan for what is not built is in `docs/roadmap.md`.

The take-home demo read one clean email at a time. It did not label emails, complete short ones, set a service type,
post to a TMS for approval or run a whole day, so this version adds those (points 1 to 8 below).
The report also covers how the desk runs at higher volume and how points 9 to 11 would be built.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/readme/desk-review-dark.png">
    <img src="docs/readme/desk-review-light.png" width="860" alt="The Review page for 17 Dec: each booking the desk put in the TMS, with a tag on every field saying whether it came from the email, the customer's usual lane or the customer profile, the service type with both postcodes, old and new values for a change, and Approve and Reject buttons">
  </picture>
</p>

| # | What was asked in the interview | Status | Where |
| --- | --- | --- | --- |
| 1 | Booking or not first; keep confirmations and old threads apart | Built | `backend/app/triage.py` |
| 2 | Short emails become complete bookings | Built | `backend/app/completion.py` |
| 3 | Local, linehaul, storage, cross-dock; existing clients do not write "storage" | Built | `service_for` in `backend/app/bookings.py` |
| 4 | Same state is local, different states is linehaul, from postcodes | Built | each suburb's state in the `places` table, `service_for` |
| 5 | Default lanes in a database; the email fills some fields, the database the rest | Built | `lanes` table, `backend/app/completion.py` |
| 6 | Post to the TMS; approve keeps, disapprove deletes; manual review list | Built, TMS is a table | `backend/app/tms.py`, `backend/app/inbox.py` |
| 7 | Label every email, then act on the label | Built | `backend/app/inbox.py` |
| 8 | A daily scan updates bookings and never duplicates them | Built, started by hand | `POST /inbox/run`, `backend/app/daily.py` |
| 9 | The program level | Roadmap | `docs/roadmap.md`, `docs/architecture-v2.md` |
| 10 | Vehicles, drivers, routes, temperature, telematics | Roadmap | `docs/roadmap.md` |
| 11 | A form that fills itself and learns | Roadmap | `docs/roadmap.md` |

The desk ran twice, each time on an empty database, on 17 Dec 2026 on the laptop described under [Measured
numbers](#measured-numbers), and its logic did not change after either run. The held-out set is 60 new emails over two days,
not used while building the rules (`backend/poc/holdout/inbox_holdout.json`). The week is 500 generated emails over five days
(`backend/poc/volume/results.md`); its generator reuses the desk's date rules, so it tests volume and speed more than
accuracy. The six scored fields are customer, pickup, delivery, date, pallets and temperature; the PO is not scored.

| Measure | Held-out, 60 emails | Week, 500 emails |
| --- | --- | --- |
| Label right | 52 (87%) | 473 (95%) |
| Team right | 40 (67%) | 386 (77%) |
| Action right | 42 (70%) | 400 (80%) |
| Bookings created correctly | 11 of 20 | 116 of 204 |
| Fields right, on bookings both expected and created | 71 of 72 | 815 of 840 |
| Service type right, same bookings | 12 of 12 | 139 of 140 |
| Changes and cancellations matched | 2 of 9 | 58 of 94 |
| Wrong bookings put in the TMS | 2 | 24 |
| Sent to manual review (the answer key expects) | 18, 30% (7) | 107, 21% (13) |
| Settled by rules alone | 25 | 182 |
| Model tokens in / out | 9,206 / 2,441 | 80,483 / 23,636 |
| Time | 100 s, laptop Ollama outside Docker (device not recorded) | 28.2 min on the laptop CPU in Docker, 17.8 emails a minute |

When an email names no temperature, the model fills one in and the desk treats it as stated. That sent 7 held-out and
49 week bookings to review and caused 15 of the week's 24 wrong bookings; the other causes are under
[Found by the held-out set and the week](#found-by-the-held-out-set-and-the-week). Every booking waits for the
manager, as SLIC's process requires, and a change made by email puts it back to pending. A cancellation that matches
one booking is applied at once.

To run it, start the stack and pull the model once:

```sh
docker compose up -d --build --wait
docker compose exec ollama ollama pull qwen3:4b
```

Then open the [screen](https://shailesh-rs-upadhyay.github.io/logistics-ops-automation/frontend/), go to Today's
inbox and run the days oldest first (11, 14, 15, 16, 17 Dec), so that later changes find their bookings. A day of 100
emails takes about five and a half minutes on a laptop CPU. To run a day from the command line:
`docker compose exec app /srv/.venv/bin/python -m app.daily --date 2026-12-17`. To start again from an empty desk:
`docker compose rm -sf app`, `docker volume rm slic_ops-db`, `docker compose up -d --build --wait`.

## Try the operations screen

<p align="center">
  <a href="https://shailesh-rs-upadhyay.github.io/logistics-ops-automation/frontend/#/overview">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/readme/screen-dark.png">
      <img src="docs/readme/screen-light.png" width="860" alt="The Overview page of the operations screen: today's bookings, runs, PODs and invoices, the path one booking takes, and who did the work">
    </picture>
  </a>
</p>

<p align="center">
  <a href="https://shailesh-rs-upadhyay.github.io/logistics-ops-automation/frontend/#/overview"><b>Open the screen in a browser</b></a>
  <br>
  <sub>The Overview and the pages below it in the menu run on made-up sample data with nothing to install, except Read an email, which calls the booking service and shows a sample reading when it does not answer. Today's inbox, Review and Manual review need the service running locally (see Demo v2 above).</sub>
</p>

Approve and reject work on the Approvals page, with undo. The settings move, and the button at the top right
switches between light and dark. The Read an email page sends an email to the booking service and shows the booking
that comes back, the step that settled it, the tokens used and any failed checks. When no service answers, the page
says so and shows a sample reading instead. To run the screen with the service, see [Run it](#run-it).

<img src="docs/readme/flow-light.svg" alt="The path of 26 test emails through the booking service: 1 skipped as a repeat, 1 held before any model call, 2 order forms booked by a parser, and 22 read by the small model, of which 13 were booked and 9 went to a person.">

<img src="docs/readme/numbers-light.svg" alt="Measured numbers: 15 of 15 bookable emails booked right, 10 of 10 held for a person, 260 tokens in and 80 out for a model call, 3.45 seconds median in the Docker service on a laptop GPU, 69 of 69 planted faults found, and all 1,103 clear POD photos read.">

## What happens to one booking

1. The email body is cut where a quoted reply, a signature or a legal footer starts.
2. The sender and the cleaned text are hashed. An email seen before on the same day is skipped, so a resend, or a copy the same sender
   forwards, does not become a second booking. A copy forwarded by a colleague has another sender. The PoC books it
   again; the full build catches it by checking each new booking against the open ones in the TMS.
3. An email that says a detail is still to be confirmed goes to a person before any model is called.
4. A parser reads the "Field: value" order form that some customers send.
5. Any other email goes to a small model, which copies what the email says into a fixed JSON schema. A larger model
   can be given as a second reader.
6. Code works out the delivery date and checks the customer, the suburbs, the pallet count and the temperature class
   against master data. A draft that passes becomes a booking. One that fails goes to a person with the failed checks
   listed.

The same email sent twice to the running service, recorded on the CPU just after the containers started:

<img src="docs/readme/terminal.svg" alt="A recorded terminal session: the same booking email is sent to the service twice. The first answer is a booking settled by the small model, and the second is a duplicate.">

## Measured numbers

Measured on 11 December 2026 on a laptop (i7-12700H, RTX 3050 Ti) with Ollama 0.40.21. The emails and the sample day
were written for this test and contain no client data. The counts show that the code does what it was written to do
on this data, and they are not a forecast for a real inbox.

Booking emails: 26 in the set, of which 15 should be booked, 10 need a person and 1 is a duplicate. Four were settled
with no model call. The other 22 averaged 260 tokens in and 80 out.

| Model | Runs on | Booked right | Booked wrong | Held, could have been booked | Held, as it should be | Median seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| qwen3:4b | GPU (66% of the model) | 15 | 0 | 0 | 10 | 3.0 |
| llama3.2 | GPU (80%) | 11 | 0 | 4 | 10 | 3.2 |
| qwen3:0.6b | GPU (all) | 8 | 0 | 7 | 10 | 0.8 |
| qwen3:4b | CPU | 15 | 0 | 0 | 10 | 5.8 |

The first run is kept in `backend/poc/results/extraction_first_run.json`. In it the three models booked eight emails
wrongly between them, among them two that qwen3:4b should have held and three where llama3.2 repeated the delivery
suburb as the pickup suburb. Steps 3 and 6 above gained the rules that now hold those emails.

At the list price of Claude Haiku 5.5, calls of this size would cost US$0.066 per 1,000. No API model was called in
these runs.

The same 26 emails were run on qwen3:4b with the instructions in clipped wording (`poc/prompt_eval.py`). The input fell
from 260 to 179 tokens a call, and one email that asked for two deliveries was booked as a single booking. The
instructions stay in full sentences.

The same pipeline runs as a web service in Docker, with the app in one container and Ollama in another. The model stays
in memory between emails. The 26 emails were sent to it over HTTP, once with the model on the CPU alone and once
with the GPU added (`poc/results/deployed_cpu.json` and `deployed.json`).

| Measure | CPU only | With the GPU |
| --- | ---: | ---: |
| Booked right | 15 | 15 |
| Held for a person, as they should be | 10 | 10 |
| Median seconds for an email that needed the model | 5.72 | 3.45 |
| Median milliseconds for one settled by a rule or the parser | 2.9 | 3.6 |
| Seconds for the first request after the containers start | 15.4 | 66.5 |

Both runs answered the repeat as a duplicate. In the GPU run Ollama held 82% of the model on the GPU and the rest on
the CPU (`deployed_ollama_ps.txt`).

Rules over one sample day (60 refrigerated loads, 150 runs, 1,221 deliveries, 5,892 reefer readings): 69 faults were
planted on purpose and all 69 were found. The 246 door openings and defrosts in the day raised no alert, though each
was planted as a single five-minute reading, so none could reach the ten-minute allowance. The three rule sets
took 16 milliseconds together.

| Check | Planted | Found |
| --- | ---: | ---: |
| Loads above their limit for 10 minutes or more | 8 | 8 |
| Chilled loads below 0 °C for 10 minutes or more | 2 | 2 |
| Loads with a gap in their readings | 4 | 4 |
| PODs held back, chased after 4 hours | 18 | 18 |
| Docket numbers skipped in a driver's book | 6 | 6 |
| Jobs with a POD and no invoice line | 9 | 9 |
| Lines that differ from the rate card | 19 | 19 |
| Lines for a job not on any run | 3 | 3 |

Of 1,188 PODs, 1,103 matched their job by docket number. Of the 55 with no readable docket number and a smudged name, 41
were matched by name and address and 14 went to a person. The other 30 were unreadable and also went to a person. None
was matched to the wrong job. The 44 sent to a person were also chased as overdue, and the 77 jobs with no matched POD
were held back from invoicing. Nobody planted those, so the table leaves them out.

The POD reading was tested on photos as well (`poc/pod_ocr_eval.py`). A program drew one for each of the 1,188 PODs: a
printed docket form with the receiver's name in a typeface and a scribbled signature, then tilt, uneven light, blur
and JPEG compression. A thumb covers the docket number where the sample day has none readable. RapidOCR 3.10.1 with
the PP-OCRv6 tiny models read them on the CPU. It read the docket number on all 1,103 clear photos, the 55 with a
covered number matched the right job on name and address, and the 30 blurred ones went to a person. None was matched
to the wrong job. The photos print the name clearly; on the sample day it was smudged, which is why 14 went to a
person there. A photo took a median of 0.83 seconds, 16.8 minutes for the whole day.

## Run it

You need Python 3.13 and [uv](https://docs.astral.sh/uv/). The model run also needs
[Ollama](https://ollama.com/) with the models pulled.

```sh
cd backend
uv sync
uv run pytest                      # tests, with a 90% coverage floor
uv run python -m poc.rules_eval    # the sample day, writes poc/results/rules.json
uv run python -m poc.pod_ocr_eval  # draws and reads the 1,188 POD photos, about 17 minutes on a CPU

ollama pull qwen3:4b
uv run python -m poc.extraction_eval qwen3:4b qwen3:4b@cpu
```

A model name ending in `@cpu` is run with every layer on the CPU. The runner unloads the model before each run and
stops if the model did not land on the device asked for. RapidOCR downloads its models on first use.

To run it as a service, with the model in its own container (needs Docker; this starts it on the CPU), from the
repository root:

```sh
docker compose up -d --build
docker compose exec ollama ollama pull qwen3:4b
curl -X POST http://127.0.0.1:8000/bookings/read -H "content-type: application/json" \
  -d '{"sender": "orders@bigskybakeries.example", "received": "2026-12-11",
       "body": "Please send 6 pallets ambient from Wetherill Park to Blacktown on Monday. PO 4410"}'
cd backend && uv run python -m poc.deployed_eval cpu   # the 26 emails through the service
```

To use the screen with the service, start the stack and serve the `frontend` folder on this machine. The
`--build` flag rebuilds the service image if an older one is already there:

```sh
docker compose up -d --build
python -m http.server 8792 --bind 127.0.0.1 --directory frontend
```

Then open `http://127.0.0.1:8792/#/read` and press Read the email. The service address is set in one place, the
first field on that page. It starts as `http://127.0.0.1:8000`, and the browser keeps any other address typed there. The
service accepts browser calls only from the GitHub Pages site and from `localhost` or `127.0.0.1` on any port.
The first email after a start waits while Ollama loads the model.

On a machine with an NVIDIA GPU and the NVIDIA container toolkit, start the stack with
`docker compose -f compose.yaml -f compose.gpu.yaml up -d --build --wait` and pass `gpu` to the runner. The service keeps the
emails it has seen in SQLite on the `slic_ops-db` volume, so a second run of the same emails returns duplicates. To
start clean, run `docker compose rm -sf app` and `docker volume rm slic_ops-db`, then start the stack again with the
same two `-f` files and `--build --wait`.

The lint, format and type checks run through pre-commit from the repository root:

```sh
uv run --project backend pre-commit run --all-files
```

The documents are built from `docs/build/` with `uv run python build.py [workbook|report|deck|readme]`. The
`readme` step redraws the figures on this page from the files in `backend/poc/results`. The workbook and
deck steps need Excel and PowerPoint on Windows, and the report step needs Microsoft Edge. The demo v2 report is built
with `uv run python brief.py`, also with Edge.

## How it is built

```
email ──> clean ──> seen before? ──> "to be confirmed"? ──> order-form parser ──> small model ──> larger model
                        │                    │                      │                  │               │
                      skipped             person                    └──── master-data checks ──────────┘
                                                                            │              │
                                                                         booking        person
```

| Path | Holds |
| --- | --- |
| `backend/app/intake.py` | Cleaning an email, its thread headers, and recognising one seen before (the day is part of the duplicate key) |
| `backend/app/extraction.py` | The parser, the reading prompt, the call to Ollama (also used by triage), and the order in which readers are tried |
| `backend/app/bookings.py` | The booking schema, date handling, the master-data checks, and `service_for` (service type from the customer's profile and the suburbs' states) |
| `backend/app/cold_chain.py` | Temperature excursions, gaps in readings and the record for a load |
| `backend/app/pods.py` | Docket gaps, deliveries with no POD, the fields read from a POD photo, and matching a POD to its job |
| `backend/app/invoices.py` | Pricing a job from the rate card and reconciling a run |
| `backend/app/main.py` | The web service: `POST /bookings/read`, `POST /inbox/run`, the review and manual review routes, approve, reject and a health check |
| `backend/app/triage.py` | Labels and teams for each email: rules first, then the small model |
| `backend/app/completion.py` | Filling the fields an email leaves out from the customer's lane and profile |
| `backend/app/inbox.py` | One email end to end: book, change, cancel or file; approve and reject |
| `backend/app/store.py` | The SQLite schema, the seed from master data and the audit log |
| `backend/app/tms.py` | The four TMS calls and the stand-in TMS table |
| `backend/app/daily.py` | A day's run from the command line |
| `backend/tests/` | One test for each rule and each failure case |
| `backend/poc/` | Test emails with their answer key, the sample day, the runners and their results |
| `backend/Dockerfile`, and `compose.yaml` and `compose.gpu.yaml` in the root | The service image, and the stack with Ollama on the CPU or the GPU |
| `frontend/` | The operations screen as plain HTML, CSS and JavaScript. The sample data is in `data.js`. Today's inbox, Review, Manual review and Read an email call the service |
| `backend/data/inbox/` | The mailbox stand-in: one folder of JSON emails per day, the generated week of 500 |
| `docs/` | Sources for the report, the cost model and the deck, `00-trace.md`, which maps the brief to the answers, and the demo v2 report, script, roadmap and architecture |
| `deliverables/` | The built report (PDF), cost model (XLSX) and deck (PPTX and PDF), and the demo v2 report (PDF) |

## Decisions

| Decision | Why | Turned down |
| --- | --- | --- |
| The cold-chain, POD and invoice checks are plain functions | They are arithmetic and comparisons, and each has a test | A model call for each check, which would spend tokens on every one of 5,892 readings and could not be tested row by row |
| The model copies what the email says, and code works out the date | "Next Friday" is resolved against the day the email arrived, in a function with tests | Asking the model for the date itself |
| The faults in the first run were fixed with checks in code | A check in code applies to every model | Rewording the prompt, which would have to be tested again on each model |
| A parser reads the order form before any model | The form has fixed labels, so no tokens are spent. Two of the 26 emails were settled this way | Sending every email to the model |
| The open model is Qwen3 | Its licence is Apache-2.0 | Qwen2.5-3B, whose licence is non-commercial |
| Ollama serves the model in its own container | The app image holds no model files, and the model stays loaded between emails (the first request took 66.5 seconds with the GPU) | Loading the model inside the app process |
| `read_booking` takes its readers as arguments | The tests pass fixed answers and the runner chooses the model | A reader fixed inside the function |

## What fails and how it is handled

| Failure | Handling |
| --- | --- |
| The same email arrives twice | The hash of the sender and the cleaned body matches on the same day, and the copy is skipped |
| The model's answer does not fit the schema | The next reader is tried, then the email goes to a person |
| A customer, suburb or temperature class is not in master data | The email goes to a person with the failed checks listed |
| Pickup and delivery are the same suburb | Held for a person |
| A reefer stops reporting | A gap longer than the reporting interval plus a margin is raised as its own finding |
| A POD has no docket number that can be read | It is matched by name and address. Below a similarity of 85 a person picks the job |
| A POD photo is too blurred to read | It goes to a person |
| The model server does not answer | The email waits for a person and the service still replies |

## Limits and what comes next

- The emails, the PODs and the sample day are made up. The thresholds (10 minutes for an excursion, 4 hours before a
  POD is chased, a similarity of 85) are assumptions to be set with the operations team.
- The POD photos were drawn by a program, with the names in a typeface. Handwriting was not tested, and a driver's
  photo can be worse than these.
- The TMS is a SQLite table behind the four calls a TMS client would make (`backend/app/tms.py`), and the mailbox is
  a folder of JSON files per day. There is no telematics adapter. The desk keeps its data in SQLite on a Docker
  volume, so a restart keeps it. There is no sign-in on the manager's screen, which the report puts on the production
  screen (section 5 of `deliverables/Logistics-Automation_Report.pdf`). The manager can approve or reject a booking
  but not edit it. No scheduler starts the daily run. TMS timeouts and retries are designed in that report (section
  4.2) and not built here.
- Points 9 to 11 from the interview (program level, transport planning, learning) are a plan in `docs/roadmap.md`.
- The service reads the text of an email. A booking that arrives as a scanned PDF or a fax is not read here. The
  report (section 4.2) sends it through OCR first and then to a person.
- A sender whose domain is not in master data is matched to a customer by the name in the email. In production that
  email would be held for a person until the sender is on file.
- No API model was called. The cost per call is worked out from the measured token counts and list prices.
- The larger second reader is supported in code and was not used in the measured runs.
- The volumes behind the cost model are assumptions. The report's roadmap starts with two weeks of discovery that
  replace them with measured ones.

## Changes since 11 Dec

The deadline was the end of 11 Dec 2026. The version on GitHub at that point is tagged `submitted-version`.

- 13 Dec 2026: the frontend showed sample data only. It now sends a booking email to `POST /bookings/read` and shows
  the live result, and falls back to sample data when the backend is not running. Extraction logic, rules and
  measured numbers are unchanged.

## Changes after the interview

The interview was on 16 Dec 2026. Everything below was added on 17 Dec 2026.

- The booking desk: email labels and teams, booking completion from lanes and profiles, service type from postcodes
  or the profile, a TMS table with approve and reject, changes and cancellations matched to their booking, and a
  daily run (`POST /inbox/run`, `python -m app.daily`). Emails, bookings and the audit log are kept in SQLite.
- Three pages on the screen: Today's inbox, Review and Manual review.
- 12 more made-up customers (18 in all) with 30 lanes, and 32 suburbs with real postcodes, in `backend/poc/master.py`.
- A held-out set of 60 emails and a generated week of 500, with their scores.
- `docs/architecture-v2.md`, `docs/roadmap.md`, and `docs/demo-v2-report.md` with its PDF.
- The 26-email measurements under [Measured numbers](#measured-numbers) are from 11 Dec and were not run again on
  this code.

### Found by the held-out set and the week

Nothing below is fixed; the scores are for the code with these faults. The week's misses, grouped by cause, are in
`backend/poc/volume/misses.md`.

- When an email names no temperature, the model fills one in (usually "ambient") and completion treats it as stated.
  Good bookings then go to review as a conflict with the customer's profile, or are booked with the wrong
  temperature. 7 held-out and 49 week bookings went to review this way (2 more in the week where "-18" was read as
  ambient), and it caused 1 of the 2 held-out wrong bookings and 15 of the week's 24.
- Changes and cancellations about a booking that never reached the TMS go to review: 4 of the 7 held-out misses (3
  lost to the temperature, 1 to h15 below), and 29 of the week's 36 (25 lost to the temperature, 3 to forwarded
  emails, 1 to a delivery suburb the desk did not read). Linehaul slot and ETA emails about a lost booking go to
  customer service (h44; v1211-032, v1211-079, v1211-083).
- When no keyword rule fires, a rule labels an email of 30 words or fewer as a confirmation if it is a reply or has a
  thanks or confirm word. In the held-out set it took 2 change requests, a slot request, an ETA question and a change
  that said "I'll confirm first thing tomorrow"; in the week, 15 emails (10 replies, 5 with a thanks word).
- The text cleaner cuts a forwarded email at the forwarded "From:" line: 14 of the week's 15 forwarded bookings
  missed, and 3 of them were booked wrong.
- For "pals" the model sometimes returns no pallet count and the customer's lane fills in its own: 6 of the week's 31
  "pals" bookings that were not forwarded, 5 of them wrong.
- The model split 20 of the week's 137 stored POs with a colon. 13 still match, because order numbers are compared
  without punctuation; the other 7 also changed digits (POL-4101 as POL-410:101), so a later email that quotes the
  right PO misses the booking (v1211-002 and v1211-006).
- `order_number()` drops a leading "PO" after stripping punctuation, so "POL-4343" and "poPOL-4343" give different
  order numbers. No email in either run hit this.
- 3 date changes in the week found their booking but did not apply the new date, and were filed as "no field
  changed" (v1211-099, v1214-035, v1215-039). The cause is not traced yet.
- A keyword rule fires before the newsletter check: an expo advert was labelled tracking for "pallet tracking" (h45),
  and 6 diesel-price newsletters in the week were labelled inquiries for "prices".
- A bulleted email with two loads was booked as one (1 held-out email).
- Single misses: a booking the model labelled tracking (h15), so its cancellation (h31) found nothing; a bare
  "KP-7730" not read as a reference (h35); a change whose booking was in the TMS but not matched (h40); a warehouse
  question labelled a booking and sent to review (h49); and "Mon" booked as the next day (v1215-063).
