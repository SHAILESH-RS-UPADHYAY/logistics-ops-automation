---
title: Automating the back office of a transport and logistics operation
subtitle: Opportunity matrix, architecture, technology stack, costs and roadmap
prepared_for: SLIC (Saileela Infotech Consultancy), Surat, for the Logistics Operations Automation task
prepared_by: Shailesh Upadhyay
date: 11 December 2026
---

<!-- Figures in {{double braces}} come from docs/build/model.py, the same model the XLSX cost model is checked against.
     Those that start with poc_ are read from the result files under backend/poc/results.
     A citation is [[key]]; the build numbers the sources in the order they are first cited.
     A table caption carries an id on the next line, and the text refers to it as @t-name or @f-figure-name. -->

## Summary

The recommendation is to automate the back office in a discovery phase and three build phases, {{weeks_all}} weeks in
all, and to commit first to the {{weeks_first_two}} weeks that end with Phase 2. Those weeks cover discovery, then
booking intake, PODs and the cold chain, then runs, driver hours and invoices. They cost {{build_first_two}}
({{build_first_two_inr}}) and deliver {{share_first_two}} of the hours the full plan releases. Phase 3, planning and
reporting, is decided at week {{weeks_first_two}}, on the time Phase 1 saved in its first live month and on Phase 2's
shadow run.

Plain code does the work wherever the work follows a rule. Of the 30 areas in the brief [[brief]], {{tier_rule}} are
rules and {{tier_solver}} are solver jobs. A language model is needed in {{tier_model}} areas: four read free
text or images, and one writes the weekly note. A person approves any booking that fails a check, each changed charge and each vehicle plan, and a
run that breaks a legal limit is refused with no override.

Table: The case in figures. Every input is an assumption until Phase 0 measures it
{: #t-case}

| Measure | Phases 0 to 2, committed now | All three phases |
| --- | --- | --- |
| Hours released a working day, of about {{hours_today_about}} spent on the ten functions today | About {{hours_first_two_about}}, the work of about {{people_first_two}} people on an 8-hour day | About {{hours_released_about}} ({{share_released}}), the work of about {{people_released}} people |
| Value of the released hours a month | About {{value_first_two_about}} ({{value_first_two_inr}}) | About {{value_month_about}} ({{value_month_inr}}) |
| Build cost | About {{build_first_two_about}} ({{build_first_two_inr}}) over {{weeks_first_two}} weeks | About {{build_total_about}} ({{build_total_inr}}) over {{weeks_all}} weeks |
| Running cost a month once live | About {{run_two_phases_about}} ({{run_two_phases_inr}}), of which model calls {{run_models_two_phases}} | About {{run_total_about}} ({{run_total_inr}}), of which model calls {{run_models}} |
| Payback | Month {{payback_two_phases}}. Months {{payback_range_two_phases}} when one input moves, and month {{payback_both_two}} when volumes and time saved both fall | Month {{payback}}. Months {{payback_range}} when one input moves, and month {{payback_both}} when volumes and time saved both fall |
| Lowest point of the cash flow, the cash needed before payback | {{deepest_two_phases}} in month {{deepest_month_two_phases}} | {{deepest}} in month {{deepest_month}} |
| Net after 24 months | About {{net_two_phases_about}} ({{net_two_phases_inr}}) | About {{net_24_about}} ({{net_24_inr}}) |
| Who keeps the saving | Billing basis (by the person or by the item) settled before Phase 0. Payback assumes the payer keeps the saving | The same |

The hours are valued at the cost of a back-office person in India, {{backoffice_month_inr}} a month or {{offshore_hour}}
an hour (an assumption, section 2). That is the lower of the two rates in the cost model, so payback is slowest on it. At that rate the full plan clears zero in month {{payback}} by only {{payback_margin}}, and it breaks even inside 24
months as long as {{benefit_floor}} of the base-case benefit arrives (section 8). Valued at the Australian award rate
for a clerk plus 30% on-costs, the same plan pays back in month {{payback_onshore}}. The payback assumes that whoever
pays for the build keeps the saving, as the last row of @t-case says (section 8).

Model calls cost about {{run_models_usd_about}} a month. The bill is small because each call is short and the small
model is cheap: {{small_items}} messages, PODs and documents a month cost {{usd_small}} on it. A server for a
self-hosted model costs {{cpu_server}} to {{gpu_server}} a month, and at the speeds the proof of concept measured, one
email at a time, it costs more per email than the API (section 6). Self-hosting is the choice when data may not leave
the company's cloud tenancy.

A proof of concept was built for this report (section 10). On {{poc_emails}} test emails, a parser and an open
4-billion-parameter model on a laptop booked all {{poc_to_book}} that could be booked, with the seven checked fields
right in each, and held the {{poc_for_a_person}} that needed a person. Its first run had booked
{{poc_first_qwen_booked_should_have_been_held_words}} emails it should have held, and the rules added in code to fix that
were written on these same emails. The pipeline also runs as a service in Docker, on a CPU alone or with a GPU. On
{{poc_ocr_photos}} drawn POD photos an open OCR model read the docket number on {{poc_ocr_clear_read_of}}
clear ones, and {{poc_ocr_wrong_words}} was matched to the wrong job.

The volumes and the minutes for each work item are assumptions (Appendices B and D). Phase 0 is a two-week time study
that replaces those it can time in two weeks, before the build phases start. It also sizes two things left out of
payback: waiting time that is never billed and deliveries that are never invoiced. On the assumed rates they are worth
{{upside_total}} a month, about twice the labour value.

## The operation and the scope {.page}

The brief describes a company that runs refrigerated transport, general freight, linehaul, local distribution,
warehousing and storage [[brief]]. Its work sits in spreadsheets, email, a transport management system (TMS), telematics
platforms and communication channels. People carry the data from one to the next. They key bookings, check documents,
call drivers, watch screens, plan runs, match PODs to jobs, reconcile runs and check invoices. The brief groups that
work into ten functions with 30 areas of automation, and this report scores and answers all 30 in the matrix (section 3
and Appendix A).

It puts the author inside the company as its AI engineer, and it names no country and no back office. This report
assumes the back office and the build team both sit with SLIC in India, and @t-who sets out each assumption for
Phase 0 to confirm line by line.

Table: Who and where, as assumed in this report
{: #t-who}

| Question | Assumed | Basis |
| --- | --- | --- |
| Where the fleet runs | Australia, in states that apply the Heavy Vehicle National Law | SLIC's website says the firm started as a back office for an Australian logistics company [[slic]] |
| Where the back office sits | India, at a loaded cost of {{backoffice_month_inr}} a month for each person | The same source for the place. The cost is an estimate, to be replaced with the real figure |
| Who builds and supports the system | A team of {{team_fte}} in India at a blended {{team_month_inr}} a month each | An estimate, to be replaced with the build team's rate card |
| Who pays, and whose cost falls | The logistics company pays for the build and the running. The hours released are back-office hours | The saving is counted at what a back-office hour costs to provide. If the company pays a fee above that cost, its own saving is higher |

Warehousing and storage are not among the ten functions, and the brief's list of systems has no warehouse management
system, so warehouse work is left for a later round. The matrix marks with W the areas whose logic carries over as it
is: bookings, paperwork and compliance documents, PODs, invoices and reports. The temperature checks (R1 to R3) would
also serve a cold room once its sensors are read.

The design does not replace the TMS or the telematics platform, and it builds no customer portal and no driver app. It
reads from and writes to the systems already in place. It assumes drivers already send POD photos and messages from
their phones through a channel the company uses, and it reaches drivers through that channel or by SMS. Phase 0
confirms the channel.

The company's volumes, staffing and systems are not known. @t-volumes holds the working figures for this report. None
of them comes from the company.

Table: Volumes assumed for a working day
{: #t-volumes}

{{table:volumes}}

On these figures a booking averages four deliveries, which treats most bookings as multi-drop orders. A month is counted
as 22 weekdays and weekend work is left out. If the company runs at weekends, the volumes rise and payback comes
forward.

Each matrix row also records the business lines the area touches: refrigerated (R), general freight (G), linehaul (L),
local distribution (D) and warehousing (W).

## Opportunity matrix {.page}

Each area is scored from 1 to 5 on value and on ease, and the priority score is value times ease. The scores are the
author's judgment from the brief alone, and the operations team scores the areas again in Phase 0. UiPath's Automation
Hub assesses an automation idea on the same two sides. Its questionnaire gives an ease-of-implementation percentage
from six factors, among them how structured the input is, how much the process varies and how many applications it
uses, and an estimated benefit in hours, money and full-time staff [[uipath]]. The five-point scores here are a simpler
first pass at the same idea, with the anchors in @t-anchors.

Table: What a score of 5, 3 and 1 means
{: #t-anchors}

| Score | Value | Ease |
| --- | --- | --- |
| 5 | An error or a delay costs money or breaks a legal or food-safety limit, or the work is the largest block of keying | Structured data already in one system, and the check is a comparison or a query |
| 3 | The work saves time or tidies a record, and a mistake is caught later at little cost | Free text or images, or data that must first be captured, such as rate cards |
| 1 | The work is rare and nothing is at stake | No data exists today, or people must change how they decide |

No area scores below 3 on value, because the brief lists areas the company already wants automated. Scores of 4 and 2
sit between the anchors, and Appendix A gives the reason for each score. The phase follows the score and then the
dependencies (@f-opportunity-grid).

![The 30 areas placed by value and ease. Each chip is one area, shaded by its roadmap phase. The number in the corner of each cell is value times ease.](figure:opportunity-grid)

Missing POD detection (P4) is the only area to score 25. Nine areas score 20. Six of them sit in Phase 1 with the rest
of the intake, POD and cold-chain work. The other three are in Phase 2. Constraint checks (T2) need the driver hours
that D1 to D3 record in the same phase. Run reconciliation (I1) and missing invoices (I3) need Phase 1's PODs matched
to jobs.

Dependencies, and in one case the size of Phase 1, move other areas out of the order of their scores. OCR (P1) scores 12 and sits in Phase 1 because document matching (P2) and missing POD detection (P4) need the
fields it reads. Sequence validation (P3) sits there too, because it runs on the same POD fields. Shift analysis (D3) and dwell-time analysis (L2) score
16 and charge validation (I2) 15, and they wait for Phase 2, which captures the driver hours, site visits and rate
cards they need. Reports (M1) score 16 and wait for Phase 3, because the weekly pack needs the data of both earlier
phases. Each phase still publishes the counts for its own measures (section 7) to the reporting tool when it goes live.
Driver notifications (O1) score 15 and would fit Phase 1, which already carries {{count_p1}} areas, so they wait for
Phase 2. Document extraction (K1) scores 9 and sits in Phase 2, where it reuses Phase 1's
document pipeline to save typing on about three documents a day.

Allocation (T1) and route optimisation (T3) score lowest. They need clean data from the first two phases, and the
allocators have to trust the suggestions before they use them.

Each area gets the simplest tool that does the job, tried in this order: a rule in code, a solver, a small language
model, a large language model. Booking intake, POD management, compliance and reporting are the only functions that
call a model (@t-functions).

Table: How each function is automated
{: #t-functions}

{{table:functions}}

Classification (B2) and extraction (B3) read booking emails, which arrive as free text, spreadsheets and PDFs, and they
use a small model. So do document extraction (K1), which reads licences and certificates, and OCR (P1), which reads POD
photos and scans. Performance insights (M2) uses a large model to write a short note around figures that SQL has
already worked out. Of the other 25 areas, {{tier_rule}} are arithmetic, lookups and comparisons on temperature limits,
expiry dates, geofences, dwell time, docket sequences, rate cards and fatigue limits, and {{tier_solver}} are solver
jobs.

## Architecture

Data comes in through one adapter for each source system and lands in one PostgreSQL database, with files in a blob
store. A job runner that keeps its state in the same database schedules the work and retries what fails. Rules, solvers
and a model gateway make the decisions. A review queue shows people what needs them, and the results go back to the
TMS, to drivers and to customers (@f-architecture).

![The six layers, from the source systems at the top to what goes out at the bottom. Rosters and registers are kept in spreadsheets today.](figure:architecture)

- One database holds bookings, runs, stops, reefer readings, GPS pings, PODs and invoices. PostGIS adds sites and
  geofences. The job runner (DBOS) stores its state there too, so there is no second system to run and back up.
- Registers kept in spreadsheets today, such as the compliance register, rosters and rate cards, are loaded into the
  database in Phase 0, which lists them. From then on their owners keep them on the operations screen, and each change
  is logged.
- Emails, images, readings and API responses are stored as they arrived, before they are parsed. When a parser is
  fixed, it can be run again over old data.
- Raw items are deleted on a schedule, one of the reasonable steps APP 11.2 asks for once personal information is no
  longer needed [[privacy]]. The periods are set with the company in Phase 0. The starting proposal is to keep booking emails and POD
  images as long as the TMS keeps the job, and what was sent to and returned by a model for 90 days.
- An inbound item gets a key from its message ID or a hash of its content. A second copy of the same email or POD is
  logged and skipped.
- In the 30 areas, code calls the model at a fixed step with a fixed schema, checks the answer and decides what happens
  next. The Phase 3 agent pilot is the one exception (section 4.3).
- The decision log holds, for each decision, a reference to its input, the rule or model and its version, the output,
  the tokens and cost, and the person who approved it. It stores references and no copies, so personal information
  stays in one place.

### One booking from email to TMS

A new booking email goes through six steps (@t-booking).

Table: What happens to one booking email
{: #t-booking}

| Step | What happens | Done by |
| --- | --- | --- |
| 1 | The adapter reads the bookings mailbox through Microsoft Graph, stores the message and its attachments, and skips it if the same message has been seen | Rule |
| 2 | Sender and subject rules label the message as a booking, several bookings, a change, a cancellation or a query. The small model labels what the rules cannot. An email that says a detail is still to be confirmed goes to a person without a model call | Rule, then small model |
| 3 | A known customer's spreadsheet, order form or EDI file goes through a parser written for that customer. Free text and PDFs go to the small model, which copies the fields into a fixed booking schema. The model copies and code works out the rest: the date from "Friday", the customer from the sender's address, the pickup from the customer's depot | Parser, small model |
| 4 | The booking is checked against master data: the account, a known suburb and address, the service, a temperature class the customer ships, vehicle capacity, the delivery window, a pickup that differs from the delivery, and no open booking with the same customer, reference and date | Rule |
| 5 | An answer that fails a check goes to the large model once. A booking that passes every check is created in the TMS through its API. One that still fails waits in the review queue with the failed check named. In a customer's first weeks a person confirms every booking, until the measured accuracy for that customer meets the agreed level (section 7). The proposed level, to agree in Phase 0, is 50 of that customer's emails checked by a person with every checked field right on at least 49 | Rule, large model, and a person for exceptions |
| 6 | The decision log records each step with the model used, the tokens and the cost | Rule |

A change or a cancellation is matched to its open booking by customer and reference and always goes to a person, who
sees the old and the new values side by side, so no booking is amended or cancelled unattended.

No step uses a confidence score. The hosted API returns none, and a number the model writes about its own answer would
need a test of its own before anything rested on it. The split between straight-through and review rests on checks
that code can make.

### What fails, and what happens then

Each failure the design expects has a check that catches it and a set next step (@t-failures).

Table: Failure cases and how each is handled
{: #t-failures}

| Failure | How it is caught | What happens |
| --- | --- | --- |
| The same email arrives twice, or a customer sends a booking again | The message ID or content hash matches a stored item, or an open booking has the same customer, reference and date | The copy is logged and skipped. A near match goes to the review queue |
| A POD photo is blurred, cut off or unsigned | The docket number is missing or matches no open job, or the signature field is empty | The driver gets a message to take it again. The job stays on the missing-POD list (P4) |
| A reefer unit stops sending readings | No reading for longer than the unit's reporting interval plus a margin | A sensor-gap alert goes to the operations owner. The load is not marked compliant for that period |
| The TMS API times out or is down | Timeout or server error | Retries with exponential backoff. After the last retry the job goes to a dead-letter queue and shows on the review screen |
| The model API is down or rate limited | Timeout, rate-limit or server error | Retries with backoff, then the message waits in the queue. The rule areas keep running, because they call no model. If the wait passes an agreed time, staff key bookings from the review screen as they do today |
| The model returns a wrong value | The schema check, then the master-data checks of step 4 | One retry on the large model, then the review queue. With structured output the reply fits the schema, so a wrong value is the failure to catch |
| A booking arrives as a scanned PDF or a fax | The PDF has no text layer | OCR reads the page first, then the small model copies the fields. While that customer is in its first weeks the booking goes to a person |
| A small local model runs on without finishing its answer | The output reaches its token cap | The cut-off answer fails the schema and the email moves to the next tier (section 10) |
| A GPS ping jumps across the city | The speed implied between two pings is impossible | The ping is dropped and counted. A unit that keeps doing it raises a fault for IT |
| The platform itself stops | A heartbeat checked from outside the platform every few minutes | An alarm goes to the on-call engineer and the operations owner. The team watches the telematics screens by hand until it is back |

### When an agent, and when plain automation

Anthropic's guide to building agents [[agents]] calls a system a workflow when code fixes the order of its steps, and
an agent when the model chooses its own steps. It advises starting with the simplest option that works. Every area in
the matrix has steps that can be written down in advance, so each one is built as a workflow. Code calls a rule, a
solver or a model at a known point.

Investigating an unclear exception has no fixed steps. When a run is late and the reason is not obvious, a person opens
the TMS, the telematics screen, the POD and the messages, and what they look at next depends on what each one shows. If
Phase 3 goes ahead, it pilots an agent for this work. The agent reads those records through read-only tools, with none
that can change a record or send a message, and writes up what it found for the person handling the exception.

An agent needs a harness, the program that runs the loop: it calls the model, runs the tools the model asks for and
limits what the agent may do. The pilot uses the Claude Agent SDK [[agentsdk]] in a container in the company's tenancy.
Of the harness's built-in tools only the one that loads skills is left on, so the agent has no shell and no file
access, and the only other tools it can call are the pilot's own. Appendix F lists those tools, the skills and their
limits.

At {{agent_runs}} investigations a month (20 a week, an assumption) the pilot costs {{usd_agent}} a month in model
calls. It is measured on two counts: the share of write-ups the handler accepts without reopening the source screens,
and the minutes a handler spends on one investigation. The proposed test, to agree in Phase 0, is that the pilot
carries on after its first month only if handlers accept at least seven write-ups in ten and the median time falls by a
third.

## Technology stack

The design assumes the company uses Microsoft 365 and Azure. The application, the database and the file store run in
the company's own Azure tenancy in Australia East, under its sign-in, backup and security controls. Model calls, the addresses sent to the geocoding fallback and the run sheets sent
through the SMS gateway are the exceptions. On the base plan {{calls_messages}} booking messages, {{calls_pods}} POD photos and {{calls_documents}}
documents a month go to a hosted model API outside the tenancy. On Anthropic's own API, inference runs in the United
States or in any available region, with no Australian option, and data at rest is held in the United States
[[residency]]. Section 11 treats that as an overseas
disclosure, and section 6 gives the self-hosted path. The same design runs on AWS or Google Cloud with their equivalent
services. @t-stack lists each layer, and Appendix E gives the GitHub record of the main open-source projects in it.

Table: Recommended stack, with the alternatives turned down
{: #t-stack}

| Layer | Choice | Licence | Why | Turned down |
| --- | --- | --- | --- | --- |
| Adapters | Python, httpx2 for APIs, tenacity for retries | PSF, BSD-3-Clause, Apache-2.0 | One language for adapters, rules and model calls. The proof of concept moved from httpx to httpx2 because Starlette's test client requires it | A low-code integration platform, which hides logic in screens and charges for each run |
| Store | PostgreSQL with PostGIS, as Azure Database for PostgreSQL flexible server | PostgreSQL, GPL-2.0 (PostGIS) | One store for operations data, geofences and job state, with managed backups | A separate time-series database. One GPS position every 30 seconds over a 10-hour run (an assumption) is about {{gps_rows}} rows a day, which partitioned PostgreSQL tables hold |
| File store | Azure Blob Storage in Australia East | Azure service | Raw emails, POD images and documents, with lifecycle rules that delete on schedule | Files kept in the database, which swell every backup |
| Durable jobs | DBOS Transact | MIT | Workflows, timers and retries kept in the same PostgreSQL, so nothing extra is hosted | Temporal needs a cluster of its own. n8n is under the Sustainable Use License, which is not open source |
| Rules | Plain Python functions, tested with pytest | Our code; pytest is MIT | A rule is a function with tests. Limit values sit in tables the operations team can read | A rules engine, which adds a language to learn and is harder to test |
| Schemas | Pydantic | MIT | A model answer is checked against a typed schema before use | Parsing free-text answers |
| Matching | RapidFuzz | MIT | POD-to-job and name matching with a score threshold | Exact matching alone, which sends every misspelt name to a person |
| Geocoding | Nominatim on OpenStreetMap data, self-hosted | GPL-3.0 | Site and delivery addresses to coordinates for geofences (L1) and routes (T3), with no charge for a lookup | A geocoding API charged per request, kept as the fallback for addresses Nominatim cannot place |
| Documents | docling for PDFs and spreadsheets. RapidOCR, running PaddleOCR's PP-OCRv6 models on ONNX Runtime, for POD photos and scanned licences | MIT, Apache-2.0 | PDFs and spreadsheets become text inside the tenancy. A POD photo goes to the model as an image, as the cost model prices it, except on a CPU server, where RapidOCR reads it first (section 6), as in the proof of concept (section 10) | A cloud OCR service, which adds a charge per page and a second place the documents go |
| Model gateway | LiteLLM | MIT, except its enterprise folder | One interface to hosted and self-hosted models, with tokens, cost and a budget for each call | Each provider's SDK called directly, so a change of provider touches every caller |
| Small model | Claude Haiku 5.5 through the API. Qwen3-4B (the Thinking-2507 build, with thinking off) or Qwen3-VL-4B-Instruct under Ollama for data that must stay in the tenancy | Commercial API. Apache-2.0 [[qwen]] | Cheapest per call at these volumes (section 6). The open model ran in the proof of concept | Llama 3.2 3B, which held {{poc_after_llama_held_could_have_been_booked_words}} of the {{poc_to_book}} good test emails for a person, against {{poc_after_qwen_held_could_have_been_booked_words}} for Qwen3-4B (section 10). Qwen2.5-3B, whose licence bars commercial use |
| Large model | Claude Sonnet 5.5 | Commercial API | A second read of what the small model fails, the weekly notes and the agent pilot | Claude Opus 5.5 at twice the price per token, which no job here needs |
| Solvers | OR-Tools for allocation, VROOM with OSRM for routes | Apache-2.0, BSD-2-Clause | OSRM gives road times from OpenStreetMap with no live traffic, and truck limits need a custom profile | A routing API charged per request |
| Operations screen | FastAPI serving HTML pages, signed in through Microsoft Entra ID | MIT, Azure service | The review queue, alerts and exception lists under the company's own sign-in and roles | A separate single-page app, which is a second codebase for a few screens |
| Messages out | Microsoft Graph for email and Teams, and the company's SMS gateway for drivers | Microsoft 365 | Alerts and driver messages go through channels people already read | A new driver app |
| Reporting | Metabase, open-source edition | AGPL-3.0 | Managers build their own questions on the reporting tables | Superset (Apache-2.0) is kept as the choice if the AGPL is a concern for the company |
| Monitoring and logging | Azure Monitor with a heartbeat checked from outside the platform. Model calls logged in our own tables, and in Langfuse when full traces are needed | Azure service. MIT (Langfuse), except its enterprise folders | A stopped platform raises an alarm of its own (section 11). Tokens and cost are on record for each call from the first day | A tracing product on day one, before there is anything to trace |
| Agent harness and tools | Claude Agent SDK in a container, MCP servers built with FastMCP, docling-mcp for documents | MIT, Apache-2.0, MIT | The harness runs the loop and enforces the tool list, and one protocol serves every tool (Appendix F) | A hosted agent service, which would read records outside the tenancy. The archived reference Postgres MCP server, whose read-only mode could be bypassed [[datadog]] |

## Model choice and token use {.page}

The model calls in @t-calls follow from the volumes in section 2, once all phases are live, and the prices are
Anthropic's list prices on 11 December 2026 [[pricing]].

Table: Model calls a month once all phases are live
{: #t-calls}

{{table:calls}}

The token counts are assumptions sized for real mail with attachments. The proof of concept measured {{poc_tokens_in}}
tokens in and {{poc_tokens_out}} out for each call on its short test emails, about a tenth of the {{message_in}} tokens
in and a quarter of the {{message_out}} out assumed here, so the cost model keeps the larger figures.

The fallback line costs the most. It assumes that {{fallback_share}} of messages and PODs go on to the large model, and
that tenth costs {{usd_fallback}} a month, twice the {{usd_small}} spent on the small model for everything else. The
log records the fallback rate for each customer from the first day, so it can be watched and brought down.

Sending each item to the small model first saves the most money. If every message and POD went to the large model, the
bill would be {{usd_all_large}} a month. Small first for the same items, with a {{fallback_share}} fallback, costs {{usd_routed}}. The
Hybrid LLM paper studies this kind of routing. It picks one model for each query by its predicted difficulty and
reports up to 40% fewer calls to the large model with no drop in response quality [[hybrid]]. The design here is a
cascade, small first and large on a failed check, because code can check an extraction answer. The paper's 40% was
measured on its own benchmark and is no forecast for this system.

Rules come before any model. {{tier_no_model}} of the 30 areas make no model call. Inside the booking path a parser
reads known order forms, a rule drops repeats, and a rule holds emails that say a detail is still to be confirmed. In
the proof of concept {{poc_no_model}} of the {{poc_emails}} test emails were settled with no model call.

The input is cleaned and the output is a fixed schema. Signatures, quoted replies, disclaimers and HTML are stripped
before an email reaches the model, and the model returns the fields and nothing else. Output tokens cost five times as
much as input tokens on both models, and thinking is billed as output [[thinking]]. Both models are called at the
lowest thinking setting the API allows for them, and the log records the billed output tokens of every call, so any
thinking that is charged shows up in the cost.

Caching and the Batch API are worth little at this volume. A cache hit on Haiku 5.5 costs US$0.01 per million tokens, a
tenth of the input price [[pricing]]. Only the instructions repeat from call to call, and at the assumed
{{instruction_tokens}} tokens the saving is {{usd_cache_saving}} a month. The proof of concept's whole prompt, about
{{poc_tokens_in}} tokens, is shorter than the 512 tokens Haiku 5.5 needs before it caches anything [[caching]]. The
Batch API halves the price of calls that can wait [[pricing]]. The weekly notes and the licence extraction can wait,
and batching them saves {{usd_batch_saving}} a month. Neither saving is in @t-calls.

The `caveman` project [[caveman]] has a skill that makes the model write in clipped words and a proxy that trims tool
output before the model reads it. On the project's own benchmark, 32 tasks run once each, sessions through the proxy
cost 42.9% less. The agent pilot, at {{usd_agent}} a month, is where that could matter, and the
pilot measures it before it is kept. The proof of concept tried clipped wording on the booking instructions. On the
{{poc_emails}} test emails with Qwen3-4B, the input fell from {{poc_tokens_in}} to {{poc_clipped_in}} tokens a call
({{poc_clipped_cut}} fewer, {{poc_full_usd}} to {{poc_clipped_usd}} per 1,000 calls at Haiku 5.5 prices), and
{{poc_clipped_wrong_words}} email that asked for two deliveries became a single booking. The saving is cents a month,
so the instructions stay in full sentences.

Six other projects were read on 11 December 2026 for the same purpose. None was installed or measured here, and each
figure in @t-tools is the project's own.

Table: Other tools read for token use and for the agent pilot
{: #t-tools}

| Tool | What it does | Its own figure | Where it could fit | What holds it back |
| --- | --- | --- | --- | --- |
| Headroom [[headroom]] | A local proxy that compresses tool output, logs and files before the model reads them, and keeps the originals | 21 to 57% fewer input tokens on four agent scenarios | The agent pilot, tested beside the caveman proxy | Its scenarios are coding and server work, and the pilot's bill is small |
| rtk [[rtk]] | A program that filters shell command output for coding agents | Up to 90% less command output | The engineers' own coding sessions | The pilot has no shell, and less output is not the same cut in cost |
| TOON [[toon]] | A compact text format for rows of JSON in a prompt | 42.6% fewer tokens than JSON on its benchmark | What the pilot's tools return: reefer readings, stops, invoice lines | Its README says CSV is smaller for flat tables |
| Instructor [[instructor]] | Returns a validated object and retries with the validation error | None quoted | The self-hosted path, which has no large model to fall back on | The proof of concept already gives Ollama the schema, so only the retry is new |
| ms-365-mcp-server [[msgraph]] | An MCP server for Outlook, Excel and OneDrive with a read-only mode | None quoted | Lets the agent read the mail thread behind a late run | A community project, and customer mail would then go to the hosted model |
| MCP Toolbox for Databases [[toolbox]] | A database MCP server whose tools are named queries in a file | None quoted | The pilot's PostgreSQL server, with named queries in place of one SELECT tool | One more service to host, and the read-only role is still needed |

Two were turned down. RouteLLM has had no commit since August 2024. A cache that matches similar prompts, such as
GPTCache, is unsafe for bookings, because two emails can differ only in the date.

Table: Self-hosting the small model, against the API
{: #t-hosting}

{{table:hosting}}

On cost alone (@t-hosting), a CPU server matches the API at about {{cpu_break_even}} items a month and a GPU server at
{{gpu_break_even}}, against a forecast of {{small_items}}. One server reading one email at a time gets nowhere near
that many. The proof of concept read a short booking email in {{poc_seconds_cpu}} seconds on a laptop CPU, and in
{{poc_seconds_gpu}} seconds with {{poc_gpu_share}} of the model on the laptop's 4 GB GPU. Working day and night at the
CPU speed, a server reads about {{poc_server_items}} such emails a month, at {{poc_server_item_aud}} each against
about {{poc_api_item_aud}} for the same short email on the API. A GPU server at the laptop GPU's speed reads about {{poc_gpu_server_items}}, at
{{poc_gpu_item_aud}} each. These are single requests on a laptop. A server that reads several emails at once may do
better, which was not measured, so Phase 0 times the chosen server on real mail before the choice is final.

Self-hosting is therefore a decision about data: for data that may not leave the tenancy, the open model reads every
message, POD and document on a GPU server. There is no large-model fallback, so what the small model fails goes to a
person, and there is no agent pilot. The weekly notes are written from totals that hold no personal information, and
they can stay on the API. That path adds {{gpu_server}} a month for the server and moves payback to month
{{payback_tenancy}} (section 8). More items reach the review queue on it, and that time is not in the cost model.
Whether a cloud provider serves the hosted models from an Australian region is a third option, to check in Phase 0.

## Business outcomes and how they are measured

POD handling and booking intake release the most time (@f-hours-released), followed by run reconciliation and charge
checks. Planning releases little, because the cost model assumes allocators keep three quarters of their planning time
to check and accept each plan.

![Hours released a working day, by work item, once each phase is live.](figure:hours-released)

The brief asks for less manual work with better accuracy, visibility and efficiency. @t-measures gives each outcome a
measure, the place today's value comes from, and a target. The targets are proposals to agree in Phase 0.

Table: How each outcome is measured
{: #t-measures}

| Outcome | Measure | Today's value comes from | Proposed target |
| --- | --- | --- | --- |
| Efficiency | Back-office hours a working day on the 15 work items | The Phase 0 time study | About {{hours_released_about}} fewer once all phases are live, checked by repeating the time study in each phase's first live month |
| Efficiency | Bookings created in the TMS with no one touching them, as a share of all bookings | Assumed to be none today, since bookings are keyed by hand | Half of the bookings from customers past their first weeks, three months after Phase 1 goes live |
| Accuracy | Booking fields corrected after creation, for each 100 bookings | Three months of TMS change history | No higher than today's rate for bookings keyed by hand |
| Accuracy | Invoice lines that differ from the rate card, found before the invoice goes out | Credit notes and re-bills over three months, from accounts | Every line priced from the rate card before it is sent |
| Visibility | Minutes from a temperature excursion to the alert reaching its owner | Assumed: no alert log exists today, so the Phase 1 shadow run gives the first value | Within two reporting intervals of the reefer unit |
| Visibility | Hours from delivery to POD attached in the TMS | Delivery and attachment times in the TMS over three months | Nine in ten within four hours |
| Revenue | Waiting time billed, against waiting time recorded at sites | Assumed: no site times are recorded before L1, so a hand sample of GPS history at five sites sizes it in Phase 0 | Every minute past the free time raised as a charge line for approval |
| Compliance | Runs allocated to a driver over the hours limit or with an expired licence | A replay of two weeks of past allocations through the T2 rules | None |

## Costs and payback {.page}

Amounts are in Australian dollars, with rupees beside the main ones. The exchange rates are cross rates worked out from
the ECB's euro reference rates for 10 December 2026: A$1 = ₹{{aud_inr}} and US$1 = A${{usd_aud}} [[ecb]]. Azure prices
are pay-as-you-go list prices for Australia East on 11 December 2026 [[azure]]. The XLSX cost model holds every input
in its own cell with its source, and the figures in this report are checked against it.

The base case pays back in month {{payback}}, by a margin of {{payback_margin}}. The lowest point is {{deepest}}
({{deepest_inr}}) in month {{deepest_month}}, the end of the build, which is the cash needed before the system pays for
itself. The running cost is covered once {{break_even_hours}} hours a day are released, against {{hours_released}} in
the base case. The {{hours_today}} hours spent on this work today cost about {{cost_today_month}}
({{cost_today_month_inr}}) a month at {{offshore_hour}} an hour. @f-cash-flow shows the 24 months and @t-scenarios the what-ifs.

![Cumulative cash flow over 24 months. The band is the range of the five what-ifs that move one input. The dashed line is volumes 20% lower with time saved 25% lower.](figure:cash-flow)

Table: Payback month and net after 24 months under each what-if, for the full plan and for the plan stopped after Phase 2
{: #t-scenarios}

{{table:scenarios}}

Volumes, time saved and the value of an hour all scale one number, the monthly benefit, so the single what-ifs differ
only by the size of the cut. Two of them together cut deeper: with volumes 20% lower and time saved 25% lower,
payback moves to month {{payback_both}} and the net after 24 months is {{net_both}}. The plan breaks even inside 24
months as long as {{benefit_floor}} of the base-case benefit arrives. The plan stopped after Phase 2 pays back in months
{{payback_range_two_phases}} when one input moves and in month {{payback_both_two}} when both fall, and it breaks even
inside 24 months on {{benefit_floor_two_phases}} of its benefit. Its lowest point is {{deepest_two_phases}} in month
{{deepest_month_two_phases}}.

Timing moves payback as far as any single input. A two-month slip in the build and in each go-live moves it to month
{{payback_late}}. The roadmap carries no slip allowance and the build cost no contingency line, so this row stands in
for both. The row with team rates 30% higher stands in for a build that runs over its budget. It raises the support line of the running cost as well, and it moves
payback to month {{payback_build}}. If the released hours are put to other work three months after each go-live, payback is month
{{payback_lag}}.

### Cost and value by phase

Table: Build cost and value by phase
{: #t-phases}

{{table:phases}}

Shared out by the weeks each phase takes (@t-phases), the build of Phase 1 and of Phase 2 is each repaid by four to
five months of that phase's own value. Phase 3 costs {{build_p3}}, the most of the three, and releases {{hours_p3}} hours a
day worth {{value_p3}} a month, so on released hours alone it takes about {{phase3_years}} years to repay. Stopping
after Phase 2 pays back in month {{payback_two_phases}} with {{net_two_phases}} net after 24 months, against month
{{payback}} and {{net_24}} for all three phases.

Phase 3's case rests on gains that are not counted here: fewer kilometres and fuller vehicles from allocation and
routing, and managers seeing the same figures each week. They cannot be sized without the company's run data. The
recommendation is to commit to Phases 0 to 2 and decide Phase 3 at week {{weeks_first_two}}. By then Phase 1 has been
live for two months and its repeat time study is done, and Phase 2's shadow run has put the company's runs and driver
hours into the database, a first basis for sizing those gains.

### Build

The build team is {{team_fte}} people (a lead AI engineer, two integration engineers, a full-stack engineer and a tester
half time) at a blended {{team_month_inr}} a month each. Half of a back-office lead joins them for design, test data and
acceptance, at {{backoffice_month_inr}} a month. That comes to {{build_month}} a month and {{build_total}}
({{build_total_inr}}) over {{build_months}} months. These rates are assumptions, to be replaced with the build
team's actual rates.

### Running

Table: Running cost a month once all three phases are live
{: #t-running}

{{table:running}}

The servers start in month 3 for the Phase 1 shadow run, and until then the team builds in its own development
environment, which is not priced here (an assumption). Model calls start in month 4, when Phase 1 goes live, and the Phase 3 calls are counted from then too, to stay on the safe side.
@t-running leaves out a standby database, a test environment kept after the build, charges for SMS and for a geocoding
fallback, and support outside working hours. A standby copy of the database would about double the database line,
{{run_db}} a month, which is inside the "running costs 15% higher" what-if.

Reefer and late-run alerts come at night too. The base case assumes they go to the company's own night dispatcher or
on-call person, so the system adds no night shift (an assumption, settled in Phase 0). If SLIC is asked to staff a night
desk instead, 22:00 to 06:00 in Sydney or Melbourne is 16:30 to 00:30 in Surat in December. Covering every night of
the week takes about {{night_desk_people}} back-office people at 22 shifts a month each, about {{night_desk}} a month
before leave cover.

### How released hours become money

An hour of back-office time is valued at {{offshore_hour}} ({{offshore_hour_inr}}). That is {{backoffice_month_inr}} a
month over 22 working days of 8 hours. The onshore comparison uses the Clerks Private Sector Award, Level 2, first
year, A$29.45 an hour [[award]], plus 30% on-costs, which gives {{onshore_hour}}.

The {{hours_released}} hours are spread over 15 work items, the work of about {{people_released}} people. The hours turn
into money in two ways. The same team handles more volume without hiring, or the team gets smaller as people move to
other work and leavers are not replaced. Neither happens in the month a phase goes live. The base case counts half the
value in a phase's first live month and all of it after that, and the three-months-late what-if in @t-scenarios prices
a slower start. The back-office lead owns a plan, agreed before each go-live, for where the released hours go. The
time study is repeated in each phase's first live month, and its result is in before the next phase goes live.

Booking intake is counted at {{intake_share}} of its {{intake_minutes}} minutes released from the month after Phase 1
goes live, although a person still confirms each booking in a customer's first weeks. If confirming a booking the
system filled in takes {{confirm_minutes}} minutes (an assumption), {{intake_share_confirmed}} is released while each
booking is confirmed and {{intake_share_half}} once half of them go straight through, so {{intake_share}} sits between
the two. Phase 0 times the confirmation.

Who keeps the saving depends on how SLIC is paid for the back-office work, which this report does not know. If the
work is billed by the hour or by the person, released hours lower SLIC's fees unless the people move to other work for
the same client. If it is billed by the booking or the item, the saving stays with SLIC. A fee per item set between the
old and the new cost of handling an item splits it. The payback in @t-case assumes that whoever pays for the build
keeps the saving. SLIC and the company settle both before Phase 0 starts.

Three of the 15 work items are checks that the brief lists without saying they are made today: pre-dispatch checks,
charge checks and temperature records (marked † in Appendix D). They carry {{unconfirmed_today}} of the
{{hours_today}} hours counted today and {{unconfirmed_released}} of the hours released. If the time study finds a check
is not made, its hours come out of the released total and the area becomes a new control, valued by the loss it
prevents. With all three removed, payback moves to month {{payback_unconfirmed}}.

### Upside not counted in payback

Table: Revenue that the checks could recover, on assumed rates
{: #t-upside}

{{table:upside}}

Together the two lines in @t-upside come to {{upside_total}} a month, about twice the value of the released hours. Both
rest on guesses about how much revenue leaks today, so neither is counted in payback. Phase 0 sizes the unbilled
deliveries from three months of jobs and invoices. Site times are assumed not to be recorded before L1, so Phase 0
sizes waiting time from a hand sample of GPS history at five sites.

## Roadmap

Each build phase is built, runs beside the team for two weeks and goes live only when it passes its test (@f-roadmap
and @t-roadmap). Before week 1 the company provides:

- a decision on where personal information may be processed, and by whom, before any sample data is shared (section 11);
- read access to the bookings mailbox (Microsoft Graph or IMAP) and API access to the telematics and reefer platforms;
- TMS API documentation and a test account that can create bookings;
- the driver message channel, and an account that can send through it;
- two weeks of past booking emails, POD images, reefer readings, invoices and allocations, as test data;
- three months of TMS jobs with their change history, invoices and credit notes, and GPS history at five sites, for the
  baselines in section 7 and the upside in section 8;
- rate cards, customer contracts with the free time allowed at each site, the compliance register and customer master data;
- a back-office lead for half their time.

![Phase 0 and the three build phases over 35 weeks. A build phase is built, runs beside the team for two weeks, then goes live.](figure:roadmap)

Table: What each phase delivers
{: #t-roadmap}

| Phase | Weeks | Areas | Hours a day | Goes live when |
| --- | --- | --- | ---: | --- |
| 0 Discovery and time study | {{weeks_p0}} | None | | Access is in place, the sample data is collected and the minutes for each item are timed |
| 1 Intake, PODs, cold chain | {{weeks_p1}} | {{areas_p1}} ({{count_p1}} areas) | {{hours_p1}} hours | Booking fields on the shadow-run bookings match what the team keyed, at the agreed rate. A replay of past reefer logs with known excursions raises every one, with false alarms under the agreed limit |
| 2 Runs, drivers, invoices | {{weeks_p2}} | {{areas_p2}} ({{count_p2}} areas) | {{hours_p2}} hours | Phase 1's repeat time study shows the time saved. The charge checks find what the accounts team found on the shadow-run invoices |
| 3 Planning and reporting | {{weeks_p3}} | {{areas_p3}} ({{count_p3}} areas), and the agent pilot | {{hours_p3}} hours | The go-ahead is decided at week {{weeks_first_two}}, on Phase 1's repeat time study and Phase 2's shadow run. Allocators have worked from the suggested plans through the shadow run, and managers have checked the weekly notes against the dashboards |

Phase 1 comes first because its areas score highest. It reads the mailbox, the POD store, the telematics platforms and
the registers, and it writes too: it creates bookings in the TMS and sends messages to drivers. Phase 2 adds driver
times, rosters, rate cards and contract terms as data, and it uses the PODs that Phase 1 matches to jobs. Phase 3 needs
the clean history of the first two phases, and allocators who have seen the system's checks work.

A shadow run compares the system's output with what the team did on the same live work, so it tests accuracy. It cannot
show time saved, because the team still does all the work. Time saved is measured by repeating the time study in the
phase's first live month.

Phase 0 is tight: it has two weeks to get access, collect samples and time 15 work items, some of which are month-end
work. Items that cannot be timed in those two weeks keep their assumed minutes and are marked as such. Phase 1 is tight
too, with {{count_p1}} areas and the operations screen to build in nine weeks, and the two-month slip in section 8
prices a late finish.

The build team trains the back office and the allocators on the operations screen during each phase's two-week shadow run,
using the live work of those weeks. The training days are proposed in the phase plan and agreed in Phase 0. Each area, and
straight-through booking for each customer, has an off switch on the operations screen. The back-office lead owns the
switches. With an area switched off, its work goes back to the team and is done as it is today.

## Proof of concept

The proof of concept was built on 10 and 11 December 2026 and runs on a laptop: an Intel i7-12700H, 16 GB of memory
and an RTX 3050 Ti with 4 GB. Its code, tests, sample data and result files are in the repository under `backend/`. It
does not call a hosted model, because no paid API key was used for this task. Nor does it connect to a TMS or a telematics platform, and the POD photos it reads are drawn by a
program, not taken by drivers. All of the sample data is made up, so the results show how the pipeline behaves and say nothing about accuracy on real mail.
The first check proposed for Phase 0 runs the same {{poc_emails}} emails, and 200 past booking emails that no rule was
written on (a proposed size, to agree in Phase 0), through Haiku 5.5 with the Sonnet 5.5 fallback. Phase 1's shadow
run then measures accuracy on live mail.

### Booking emails through a parser, then an open model

The test set is {{poc_emails}} emails written for it: {{poc_to_book}} that should become a booking,
{{poc_for_a_person}} that should go to a person and {{poc_duplicates_words}} repeat of an earlier one. Those for a
person are a change, a cancellation, a query, a quote for a new customer, two with details missing, a date not yet set,
a date already past, 46 pallets and two bookings in one email. Each email took a shortened form of the path in section
4.1: the checks of step 4 without the address, service and window checks, an open model served by Ollama in place of
the hosted small model, and no large-model second read. A booking counts as right when seven fields match the answer
key: customer, pickup suburb, delivery suburb, date, pallets, temperature class and reference. Weight, delivery
window, street address and service are neither read nor checked.

@t-poc-emails gives each model's outcome in the first run and in the run after the new rules. A rerun in between
measured its GPU row on the CPU by mistake and was discarded.

Table: What happened to the {{poc_emails_less_repeat}} test emails left after the repeat, by model and run
{: #t-poc-emails}

{{table:poc-extraction}}

The first run showed three faults, and it held one good booking because the suburb was written with the state
after it. With Qwen3-4B the pipeline booked {{poc_first_qwen_booked_should_have_been_held_words}}
emails that should have gone to a person. One read "Date TBC, will confirm Monday", and the model gave Monday as the
delivery day. The other asked to add pallets to a run already booked. The model called it a new booking to Dandenong,
and loose name matching accepted that as Dandenong South. Llama 3.2 3B filled in a pickup suburb that
{{poc_first_llama_booked_wrong_words}} emails did not give, by repeating the delivery suburb.

Each fault was fixed with a rule in code, and the prompt was left as it was. An email that says a detail is still to be
confirmed goes to a person before any model call. A suburb has to match on its whole name, after a trailing state such
as "SA" is taken off. A booking with the same pickup and delivery suburb goes to a person. With these rules no model
booked an email wrongly. Qwen3-4B booked all {{poc_to_book}} and held the {{poc_after_held_as_it_should_be}} others.
Llama 3.2 3B held {{poc_after_llama_held_could_have_been_booked_words}} good emails for a person, the ones it had
booked wrongly among them. The second run is on the same emails, so it shows that the rules work on these cases and
says nothing about new ones.

The Qwen3-4B used is the Thinking-2507 build that Ollama 0.40.21 serves as `qwen3:4b`, quantised to Q4_K_M and called
with thinking off [[qwen]]. It took a median of {{poc_seconds_gpu}} seconds an email with {{poc_gpu_share}} of the
model on the 4 GB GPU, and {{poc_seconds_cpu}} seconds on the CPU alone. A call used {{poc_tokens_in}} tokens in and
{{poc_tokens_out}} out on average, which at Haiku 5.5 list prices is {{poc_usd_per_1000}} for 1,000 calls (a guide,
since the two models count tokens differently). Qwen3-0.6B took a median of {{poc_after_tiny_seconds}} seconds and held
{{poc_after_tiny_held_could_have_been_booked_words}} emails it could have booked. On its first attempt it ran on for
minutes inside one answer, until the output was capped at 400 tokens.

### The pipeline as a service in Docker

The booking pipeline also runs as a web service. `POST /bookings/read` takes one email and returns the booking, or the
checks it failed. Docker Compose runs the service in one container and Ollama in another, with the model kept in
memory between emails and Ollama's cloud features turned off. The {{poc_emails}} test emails were sent to it over HTTP
(@t-poc-deployed), once with the model on the CPU alone and once with the laptop's GPU added.

Table: The test emails read through the service in Docker
{: #t-poc-deployed}

| Measure | CPU only | With the GPU |
| --- | ---: | ---: |
| Booked right | {{poc_deployed_cpu_booked}} | {{poc_deployed_gpu_booked}} |
| Held for a person, as they should be | {{poc_deployed_cpu_held}} | {{poc_deployed_gpu_held}} |
| Median seconds for an email that needed the model | {{poc_deployed_cpu_seconds}} | {{poc_deployed_gpu_seconds}} |
| Median milliseconds for one settled by a rule or the parser | {{poc_deployed_cpu_ms}} | {{poc_deployed_gpu_ms}} |
| Seconds for the first request after the containers start | {{poc_deployed_cpu_cold}} | {{poc_deployed_gpu_cold}} |

Both runs gave the outcome of the run with the new rules, and the repeat was answered as a duplicate. The first request
loads the model, which is why the model then stays in memory. Why the load took longer with the GPU was not looked into. If the model server does not answer, the email waits for
a person and the service still replies, and a test covers that case.

### Rules over a sample day

A seeded generator builds one working day of the size assumed in section 2: {{poc_loads}} refrigerated loads with
{{poc_readings}} readings, 150 runs with {{poc_deliveries}} deliveries, their PODs and their invoice lines. Faults are
planted in it, along with {{poc_quiet}} door openings and defrost cycles that must not raise an alert. @t-poc-rules
compares what the rules found with what was planted.

Table: Planted faults and what the rules found on the sample day
{: #t-poc-rules}

{{table:poc-rules}}

The rules found {{poc_faults_found_of}} planted faults and raised {{poc_false_alarms_words}} that
were not planted. The three rule
sets ran over the whole day in {{poc_rules_ms}} milliseconds. The faults were planted by the same hand that wrote the
rules, so this is a test that the code does what it says on a day of realistic size. Each door opening was planted as one five-minute reading, shorter than the ten-minute allowance, so the quiet
openings show the allowance is applied and do not test an opening that runs longer. The 44 PODs sent to a person were
also chased as overdue, and the 77 jobs with no matched POD were held back from invoicing. Nobody planted those, so the
table leaves them out.

The POD matching gave the one result that was not known in advance. Of {{poc_pods}} PODs, {{poc_pods_by_docket}}
matched on the docket number. Another {{poc_pods_no_docket}} had no readable docket number and a smudged name and
address. Of those, {{poc_pods_by_name}} matched on name and address above the threshold of 85,
{{poc_pods_wrong_words}} of them to the wrong job, and {{poc_pods_to_person}} went to a person. The last
{{poc_pods_unreadable}} were unreadable and went to a person.

### POD photos through OCR

The matching above starts from fields already read. To test the reading as well, a program drew a photo of each of the
{{poc_ocr_photos}} PODs: a printed docket form with the docket number, consignee, delivery address and the receiver's
name in a typeface, and a scribbled signature, then tilt, uneven light, blur and JPEG compression. Where the sample day
has a docket number that cannot be read, a thumb covers it, and the unreadable PODs are blurred past reading. RapidOCR,
running PaddleOCR's PP-OCRv6 tiny models on ONNX Runtime on the laptop CPU, read each photo. Code took the docket
number, consignee and address from the text, and the matching above did the rest.

![Three of the drawn POD photos: a clear one, one with the docket number covered, and one blurred past reading. A program drew them, and no real POD was used.](figure:pod-samples)

It read the docket number on {{poc_ocr_clear_read_of}} clear photos, and {{poc_ocr_covered_matched_of}} with a covered
number matched the right job on name and address. The drawn photos print the name and address clearly. On the sample
day above they were smudged, which is why {{poc_pods_to_person}} of those PODs went to a person there. The
{{poc_ocr_unreadable}} blurred ones went to a person, and {{poc_ocr_wrong_words}} was matched to the wrong job. A
photo took a median of {{poc_ocr_seconds}} seconds, {{poc_ocr_minutes}} minutes for the whole day. Handwriting was not
tested, since the names are in a typeface, and a driver's photo can be worse than these. The run shows that a small
open OCR model reads a clean printed docket form on a CPU fast enough for a day's PODs. The cost model still prices a
small-model call with the photo for each POD, the API path.

## Risks and controls

Each risk below has a control and a named owner (@t-risks).

Table: Risks and how each is controlled
{: #t-risks}

| Risk | What could go wrong | Control | Owner |
| --- | --- | --- | --- |
| Personal information sent overseas | Booking emails and PODs carry names, addresses and signatures. Under APP 8.1 the company must take reasonable steps to ensure an overseas recipient does not breach the Australian Privacy Principles, and under section 16C the recipient's acts can be treated as its own [[privacy]]. Staff in India read the records, model inference runs outside Australia [[residency]], and addresses go to the geocoding fallback and run sheets to the SMS gateway | Data is stored in Australia East. The company's agreement with its back office already has to cover APP 8.1, and the build team works under the same terms. Before any sample data is shared, the company decides for each kind of data between the hosted API under contract terms and the self-hosted model (section 6). Text sent to a model leaves out the fields it does not need. Nothing can be removed from a POD image, so for PODs the choice is all or nothing | Privacy officer |
| Decisions about people made by a program | From 10 December 2026, APP 1.7 to 1.9 require the privacy policy to name the kinds of personal information used, and the kinds of decisions made, when a computer program makes a decision, or does something substantially and directly related to making it, that could reasonably be expected to significantly affect a person's rights or interests [[privacy]]. Attendance flags (D2), shift analysis (D3), expiry blocks (K3) and constraint checks (T2) act on drivers. Section 7B(3) exempts an employer's acts on its own employees' records, which may cover employed drivers, but owner-drivers and subcontractors are not employees | The privacy policy is updated before Phase 2 goes live to list these decisions and the information they use, and Phase 0 settles with the privacy officer which drivers it covers. A D2 flag changes nothing until a supervisor resolves it. Legal blocks (K3, T2) apply at once, and the supervisor is told | Privacy officer |
| Security and retention of the data | APP 11.1 requires reasonable steps to protect personal information from misuse, interference and loss, and from unauthorised access, modification or disclosure. APP 11.2 requires reasonable steps to destroy or de-identify it once it is no longer needed for any permitted purpose [[privacy]] | The company's own sign-in, service accounts with the least access they need, secrets in a key vault, a log of every read and decision, and a retention period for each kind of raw item, enforced by a storage rule | IT manager |
| Chain of responsibility | Under the Heavy Vehicle National Law a person who schedules the transport of goods by a heavy vehicle, or the work and rest times of its driver, is a scheduler and a party in the chain of responsibility (section 5). Each party must ensure, so far as is reasonably practicable, the safety of its transport activities (section 26C) [[hvnl]]. An allocation tool that ignored driver hours could encourage a breach | The constraint checks (T2) test every suggested plan before it is shown. A plan that breaks a legal limit is refused, and the refusal cannot be overridden. A commercial warning, such as a missed delivery window, can be overridden with a logged reason. The allocator accepts each plan | Operations manager |
| Fatigue rules coded wrong, or applied to the wrong driver | A wrong limit lets a driver work past the hours allowed. Schedule 1, Table 1 of the Fatigue Management National Regulation sets the standard hours for a solo driver, from 5¼ hours of work in any 5½ hours to 144 hours in 14 days, with 7 continuous hours of stationary rest in any 24 hours [[fatigue]]. Other drivers work under other limits | Every row of the table is held as data with a test for each, the rest rows included. The hours option is recorded for each driver, and Phase 0 lists which drivers and vehicles the standard hours cover. A driver on another option is checked by a supervisor until that option's table is added | Compliance manager |
| Cold chain | A missed excursion can cost a load, and a false alarm wastes a call to the driver. The AFGC guidelines set their limits on the temperature of the product: chilled food never warmer than +5 °C and kept above 0 °C, frozen food never warmer than −18 °C, unless the producer sets its own. They note that product temperature can differ from a trailer's return-air temperature by more than 5 °C [[afgc]]. A reefer unit reports air temperature | An alert is defined for each sensor by a level and a duration. Air above the limit for less than the allowance (a door opening or a defrost) stays quiet. Longer raises an alert, as do a chilled load below 0 °C and a gap in the readings. The driver's probe readings at loading and delivery go into the record when they are sent, and a probe reading above the limit alerts at once. The record says so when it holds air temperatures only. Time out of refrigeration (the guidelines allow 20 minutes for chilled food on a dock with no refrigeration) is checked from site times once L1 is live. Operations decides what happens to the load | Operations manager |
| Outside text creates a booking | An email is written by someone outside the company and read by a model. Text written as an instruction to the model, or a plain mistake, could create a wrong booking | The model's answer is treated as data. It can set only the booking schema's fields, and code checks each against master data. The customer comes from the sender's address. A new sender, a change and a cancellation go to a person | Build lead |
| Wrong extraction | A misread pallet count or date creates a wrong booking | Schema and master-data checks, a second read by the large model, and measured accuracy for each customer before its bookings go straight through. The proof of concept's first run found {{poc_first_qwen_booked_should_have_been_held_words}} such bookings, now held by rules (section 10) | Build lead |
| Released hours are not taken up | People keep checking by hand, or the freed time is given no other work, and the saving does not arrive | Shadow runs on live work. A plan for the released hours, agreed before each go-live. The time study repeated in each phase's first live month, before the next phase goes live | Back-office lead |
| The platform stops and nobody knows | Alerts on reefer units and late runs stop while the team believes all is well | A heartbeat checked from outside the platform, an alarm to the on-call engineer and the operations owner, and a written fallback to the telematics screens. Night cover is agreed in Phase 0 (section 8) | Build lead |
| The model API is unavailable | Booking messages and PODs queue up | The rule areas keep running because they call no model. Messages wait in the queue, and staff key from the review screen if the wait passes an agreed time | Build lead |
| The agent is misled by what it reads | An email or a POD can carry text written as an instruction to the model | The pilot's harness allows read tools only, and each login the agent uses holds a read-only role. Its write-up goes to a person, and every tool call is logged | Build lead |
| Model price or behaviour changes | Costs rise, or answers change after a model update | The cost of each call is logged, with a monthly budget alarm. A fixed test set, which the proof of concept's {{poc_emails}} emails begin, is run again before any model change | Build lead |
| TMS integration | The TMS has no API for a step, or limits the call rate | Checked in Phase 0. File exports are used where there is no API. Screen automation is the last resort, under a login with the narrowest role that does the step | Build lead |

## Appendix A. Full opportunity matrix {.appendix .wide}

V is value and E is ease, each from 1 to 5, and the score is V times E. Lines: refrigerated (R), general freight (G),
linehaul (L), local distribution (D), warehousing (W). The "Assumed today" column restates the brief's areas as work
done by hand. Nothing in it is known about the company, and Phase 0 confirms each row.

Table: The 30 areas, how each is automated and who approves
{: #t-matrix}

{{table:matrix}}

Table: Why each area scores as it does
{: #t-scores}

{{table:scores}}

## Appendix B. Assumptions {.appendix}

Every figure in @t-assumptions is an assumption, and Phase 0 measures the volumes first. The minutes for each work item
and the share of them released are assumptions too, and they are listed in Appendix D. Four more sit in the text:
2 minutes to confirm a booking the system filled in (section 8), one GPS position every 30 seconds over a 10-hour
run (Table 8), the build team's own development environment, and a night dispatcher the company already has (section 8).

Table: Assumed inputs to the cost model
{: #t-assumptions}

{{table:assumptions}}

## Appendix C. Prices, rates and plan dates {.appendix}

Table: Inputs taken from a published source or from the roadmap
{: #t-prices}

{{table:prices}}

## Appendix D. Hours by work item {.appendix .wide .roomy}

Hours today are the volume a day times the minutes for each item. Hours released are hours today times the share
released. The minutes and the shares are the author's assumptions. Phase 0 times the minutes on a sample of each item.
The share released is what is left after people handle what the checks send them, and it is measured by timing the
same sample again in the phase's first live month. The rows marked † are checks the brief lists without saying they
are made today (section 8). Each row is rounded on its own, so the printed rows can add to a tenth of an hour more or
less than the totals.

Table: Hours today and hours released, by work item
{: #t-work}

{{table:work}}

## Appendix E. Open-source projects in the stack {.appendix}

Stars and last push are as the GitHub API reported them on 11 December 2026 [[github]]. The licence is the API's, or
the LICENSE file's where the API names none (LiteLLM, Langfuse and Metabase).

Table: Repositories, licences and what each does here
{: #t-repos}

{{table:repos}}

## Appendix F. Agent pilot: tools, skills and limits {.appendix}

The agent reaches the company's systems through Model Context Protocol (MCP) servers [[mcp]]. An MCP server publishes a
set of named tools, and the harness decides which of them the agent may call. Only the pilot uses these servers. They
are not connected to the engineers' own coding tools, which would put production records into developer sessions.

Table: MCP servers for the agent pilot
{: #t-servers}

| Server | Built with | What it exposes | Limit |
| --- | --- | --- | --- |
| TMS and telematics | FastMCP, over the adapters the workflows already use | Runs, stops, vehicle positions and reefer readings for a job, a run or a time window | Read tools only, under TMS and telematics logins that hold read-only roles. A tool that writes would need a person's approval for each call, and the pilot has none |
| POD and documents | docling-mcp for PDFs, and our own tool over the POD store | The POD image, the fields already read from it, and a document converted to text | It returns what the OCR step stored and makes no new model call |
| PostgreSQL | FastMCP, with one query tool | SELECT on a set of reporting views | The server connects as a database role that holds SELECT on those views and on the tables under them, and no other privilege. The views are `security_invoker` views, so the tables' row-level security policies apply to that role |
| Checks | FastMCP, over the rule functions the workflows use | The excursion check for one load, the docket sequence audit for one driver and day, and the reconciliation of one run | The functions work on data the agent has already read and reach no system themselves |

A browser tool is left out of the pilot. playwright-mcp can drive a TMS screen that has no API, but a browser session
can press any button its login allows. It can be added once the TMS offers a login with a read-only role.

The database enforces the read-only limit, because a flag set by the client can be undone by the client. In August 2025
Datadog Security Labs showed that the reference Postgres MCP server, which wrapped each query in a read-only
transaction, would run `COMMIT;` followed by any other statement [[datadog]]. That server is now archived. A role with
no write privilege refuses the write wherever it comes from. PostgreSQL checks the tables under a `security_invoker`
view against the privileges of the view's user, which is why the role needs SELECT on them, and row-level security
policies then limit the rows it can read [[postgres]].

How to investigate is packaged as Agent Skills. A skill is a folder with a `SKILL.md` file, which holds a name, a
description and instructions, and it can carry scripts. The harness loads only the name and description at the start,
about 100 tokens a skill, and the rest when a task calls for it [[skills]]. A tool fetches data or runs a check. A
skill tells the agent which tools to call for one kind of exception, in what order, and what the write-up must hold.
The pilot's harness has no shell, so its skills carry instructions and no scripts.

Table: Skills for the operations agent
{: #t-skills}

| Skill | What it tells the agent to do |
| --- | --- |
| Cold-chain excursion check | Read the load's readings and door events, run the excursion check from R2, and report each excursion with its start, length and worst temperature, beside where the vehicle was at the time |
| POD sequence audit | Read the driver's stops and PODs for the day, run the sequence audit from P3, and report the gaps in docket numbers and the stops out of order |
| Run reconciliation | Read the run's jobs, PODs and invoice lines, run the matching from I1 and I2, and report the jobs with no POD or no invoice line and the lines that differ from the rate card |

The checks in @t-skills are the same tested code the workflows run. The agent calls them and reports what they return,
and it does no arithmetic of its own on temperatures, docket numbers or charges. The caveman skill and proxy
(section 6) are tested in the pilot before either is added.

## Sources {.appendix .sources}

- [[afgc]]: Australian Food and Grocery Council, Australian Food Cold Chain Logistics Guidelines 2017, pages 10, 13, 14, 28 and 48, read 11 December 2026. https://afgc.org.au/wp-content/uploads/2024/10/Australian-Cold-Chain-Guidelines-2017.pdf
- [[agents]]: Anthropic, "Building effective agents", 19 December 2024, read 11 December 2026. https://www.anthropic.com/research/building-effective-agents
- [[agentsdk]]: Anthropic, Claude Agent SDK documentation, pages on custom tools and skills, read 11 December 2026. https://code.claude.com/docs/en/agent-sdk
- [[award]]: Fair Work Commission, Clerks Private Sector Award 2020 [MA000002], clause 16.1, rates from 1 July 2026, read 10 December 2026. https://awards.fairwork.gov.au/MA000002.html
- [[azure]]: Microsoft, Azure retail prices API, Australia East, pay as you go, Linux, read 11 December 2026. https://prices.azure.com/api/retail/prices
- [[brief]]: SLIC, "AI Engineer Task: Logistics Operations Automation", 2 pages, the brief for this work.
- [[caching]]: Anthropic, Claude API documentation, "Prompt caching", read 11 December 2026. https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- [[caveman]]: J. Brussee, caveman, README read 11 December 2026. https://github.com/JuliusBrussee/caveman
- [[datadog]]: S. Mola, Datadog Security Labs, "MCP vulnerability case study: SQL injection in the Postgres MCP server", 21 August 2025. https://securitylabs.datadoghq.com/articles/mcp-vulnerability-case-study-SQL-injection-in-the-postgresql-mcp-server/
- [[ecb]]: European Central Bank, euro reference rates for 10 December 2026, read on 11 December 2026 through https://api.frankfurter.dev
- [[fatigue]]: Heavy Vehicle (Fatigue Management) National Regulation, Schedule 1, Table 1, reprint current from 1 August 2026, read 10 December 2026. https://www.legislation.qld.gov.au/view/html/inforce/current/sl-2013-0078
- [[github]]: GitHub REST API, repository records, read 11 December 2026. https://docs.github.com/en/rest/repos/repos
- [[headroom]]: Headroom Labs, headroom, README read 11 December 2026. https://github.com/headroomlabs-ai/headroom
- [[hvnl]]: Heavy Vehicle National Law (Queensland), sections 5 and 26C, reprint current from 1 August 2026, read 10 December 2026. https://www.legislation.qld.gov.au/view/html/inforce/current/act-2012-hvnlq
- [[hybrid]]: D. Ding and others, "Hybrid LLM: cost-efficient and quality-aware query routing", 2024. https://arxiv.org/abs/2404.14618
- [[instructor]]: 567 Labs, instructor, README read 11 December 2026. https://github.com/567-labs/instructor
- [[mcp]]: Model Context Protocol specification, revision 2026-07-28, read 11 December 2026. https://modelcontextprotocol.io/specification/latest
- [[msgraph]]: Softeria, ms-365-mcp-server, README read 11 December 2026. https://github.com/Softeria/ms-365-mcp-server
- [[postgres]]: PostgreSQL documentation, "Row security policies" and "CREATE VIEW", read 11 December 2026. https://www.postgresql.org/docs/current/ddl-rowsecurity.html and https://www.postgresql.org/docs/current/sql-createview.html
- [[pricing]]: Anthropic, Claude API pricing, read 11 December 2026. https://platform.claude.com/docs/en/about-claude/pricing
- [[privacy]]: Privacy Act 1988 (Cth), section 16C and Schedule 1, Australian Privacy Principles 1.7 to 1.9, 8.1, 11.1 and 11.2, and section 7B(3). Read in Compilation No. 104 [C2026C00227], in force from 4 June 2026, the latest on the Federal Register of Legislation on 11 December 2026. APP 1.7 to 1.9 come from the Privacy and Other Legislation Amendment Act 2024, Schedule 1, Part 15, items 87 and 88, which commenced on 10 December 2026 and was not yet in a compilation on 11 December. https://www.legislation.gov.au/C2004A03712/latest/text and https://www.legislation.gov.au/C2024A00128/asmade/text
- [[qwen]]: Qwen, model cards for Qwen3-4B-Thinking-2507 and Qwen3-VL-4B-Instruct on Hugging Face, both under Apache-2.0, read 11 December 2026. https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507 and https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct
- [[residency]]: Anthropic, Claude API documentation, "Data residency", read 11 December 2026. https://platform.claude.com/docs/en/manage-claude/data-residency
- [[rtk]]: rtk-ai, rtk, README read 11 December 2026. https://github.com/rtk-ai/rtk
- [[skills]]: Agent Skills specification, read 11 December 2026. https://agentskills.io/specification
- [[slic]]: SLIC (Saileela Infotech Consultancy), company website, read 10 December 2026. https://slic.net.in
- [[thinking]]: Anthropic, Claude API documentation, "Adaptive thinking", read 11 December 2026. https://platform.claude.com/docs/en/build-with-claude/adaptive-thinking
- [[toolbox]]: Google, MCP Toolbox for Databases, README read 11 December 2026. https://github.com/googleapis/mcp-toolbox
- [[toon]]: TOON format, toon, README read 11 December 2026. https://github.com/toon-format/toon
- [[uipath]]: UiPath, Automation Hub user guide, "Detailed assessment algorithm", read 11 December 2026. https://docs.uipath.com/automation-hub/automation-cloud/latest/user-guide/information-about-the-detailed-assessment-algorithm
