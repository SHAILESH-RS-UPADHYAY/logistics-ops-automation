# Logistics operations automation

A proposal for automating the back office of a transport and logistics operation, with a proof of concept that runs
four of its checks on test data. It was written for a take-home task. The report, the cost model and the deck are in
`deliverables/`.

### Try the operations screen

<p align="center">
  <a href="https://shailesh-rs-upadhyay.github.io/logistics-ops-automation/frontend/">
    <img src="docs/readme/screen.png" width="860" alt="The operations screen: today's bookings, runs, PODs and invoices, the path one booking takes, and who did the work">
  </a>
</p>

<p align="center">
  <a href="https://shailesh-rs-upadhyay.github.io/logistics-ops-automation/frontend/"><b>Open the screen in a browser</b></a>
  <br>
  <sub>Nothing to install. Made-up sample data, except the Read an email page, which calls the booking service.</sub>
</p>

Approve and reject work on the Approvals page, with undo. The settings move, and the button at the top right
switches between light and dark. The Read an email page sends an email to the booking service and shows the booking
that comes back, the step that settled it, the tokens used and any failed checks. When no service answers, the page
says so and shows a sample reading instead. To run the screen with the service, see [Run it](#run-it).

<img src="docs/readme/flow-light.svg" alt="The path of 26 test emails through the booking service: 1 skipped as a repeat, 1 held before any model call, 2 order forms booked by a parser, and 22 read by the small model, of which 13 were booked and 9 went to a person.">

<img src="docs/readme/numbers-light.svg" alt="Measured numbers: 15 of 15 bookable emails booked right, 10 of 10 held for a person, 260 tokens in and 80 out for a model call, 3.45 seconds median in the Docker service on a laptop GPU, 69 of 69 planted faults found, and all 1,103 clear POD photos read.">

## What happens to one booking

1. The email body is cut where a quoted reply, a signature or a legal footer starts.
2. The sender and the cleaned text are hashed. An email seen before is skipped, so a resend, or a copy the same sender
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

Of 1,188 PODs, 1,103 matched their job by docket number. Of the 55 with no readable docket number and a smudged
name, 41 were matched by name and address and 14 went to a person. The other 30 were unreadable and also went to a person. None was matched
to the wrong job. The 44 sent to a person were also chased as overdue, and the 77 jobs with no matched POD were held
back from invoicing. Nobody planted those, so the table leaves them out.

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
docker compose up -d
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
`docker compose -f compose.yaml -f compose.gpu.yaml up -d` and pass `gpu` to the runner. The service remembers the
emails it has seen, so restart it with `docker compose restart app` before a second run.

The lint, format and type checks run through pre-commit from the repository root:

```sh
uv run --project backend pre-commit run --all-files
```

The documents are built from `docs/build/` with `uv run python build.py [workbook|report|deck|readme]`. The
`readme` step redraws the figures on this page from the files in `backend/poc/results`. The workbook and
deck steps need Excel and PowerPoint on Windows, and the report step needs Microsoft Edge.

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
| `backend/app/intake.py` | Cleaning an email and recognising one seen before |
| `backend/app/extraction.py` | The parser, the call to Ollama, and the order in which readers are tried |
| `backend/app/bookings.py` | The booking schema, date handling and the master-data checks |
| `backend/app/cold_chain.py` | Temperature excursions, gaps in readings and the record for a load |
| `backend/app/pods.py` | Docket gaps, deliveries with no POD, the fields read from a POD photo, and matching a POD to its job |
| `backend/app/invoices.py` | Pricing a job from the rate card and reconciling a run |
| `backend/app/main.py` | The web service: `POST /bookings/read` and a health check |
| `backend/tests/` | One test for each rule and each failure case |
| `backend/poc/` | Test emails with their answer key, the sample day, the runners and their results |
| `backend/Dockerfile`, and `compose.yaml` and `compose.gpu.yaml` in the root | The service image, and the stack with Ollama on the CPU or the GPU |
| `frontend/` | The operations screen as plain HTML, CSS and JavaScript. The sample data is in `data.js`, and the Read an email page calls the service |
| `docs/` | Sources for the report, the cost model and the deck, and `00-trace.md`, which maps the brief to the answers |
| `deliverables/` | The built report (PDF), cost model (XLSX) and deck (PPTX and PDF) |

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
| The same email arrives twice | The hash of the sender and the cleaned body matches, and the copy is skipped |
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
- There is no TMS or telematics adapter and no database. The operations screen runs on made-up data, and only its
  Read an email page calls the service. There is no sign-in, which the report puts on the production screen (section
  5). The service keeps the emails it has seen in memory, so a restart forgets them. TMS timeouts and retries are
  designed in the report (section 4.2) and not built here.
- The service reads the text of an email. A booking that arrives as a scanned PDF or a fax is not read here. The
  report (section 4.2) sends it through OCR first and then to a person.
- A sender whose domain is not in master data is matched to a customer by the name in the email. In production that
  email would be held for a person until the sender is on file.
- No API model was called. The cost per call is worked out from the measured token counts and list prices.
- The larger second reader is supported in code and was not used in the measured runs.
- The volumes behind the cost model are assumptions. The report's roadmap starts with two weeks of discovery that
  replace them with measured ones.

## Changes after the deadline

The deadline was the end of 11 Dec 2026. The version on GitHub at that point is tagged `submitted-version`.

- 13 Dec 2026: the frontend showed sample data only. It now sends a booking email to `POST /bookings/read` and shows
  the live result, and falls back to sample data when the backend is not running. Extraction logic, rules and
  measured numbers are unchanged.
