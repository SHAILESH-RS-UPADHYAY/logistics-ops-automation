---
title: Automating the back office of a transport and logistics operation
subtitle: Opportunity matrix, architecture, technology stack, costs and roadmap
prepared_for: SLIC (Saileela Infotech Consultancy), Surat, for the Logistics Operations Automation task
prepared_by: Shailesh Upadhyay
date: 11 December 2026
---

<!-- Figures in {{double braces}} come from docs/build/model.py, the same model the XLSX cost model is checked against. -->

## Summary

Automate the back office in three phases over 35 weeks. Start with booking intake, PODs and the cold chain, which score
highest and need the fewest systems. Use plain code wherever the work follows a rule. Of the 30 areas in the brief,
{{tier_rule}} are rules and {{tier_solver}} are solver jobs. A language model is needed in {{tier_model}} areas, where
the input is free text or an image. A person approves every action that changes a charge, a load or a driver's shift.

Table: The case in figures (base case)

| Measure | Value |
| --- | --- |
| Back-office hours a working day on the ten functions today | {{hours_today}} |
| Hours released once all three phases are live | {{hours_released}} ({{share_released}}), the work of {{people_released}} people on an 8-hour day |
| Value of the released hours | {{value_month}} ({{value_month_inr}}) a month |
| Build cost over {{build_months}} months | {{build_total}} ({{build_total_inr}}) |
| Running cost once live | {{run_total}} ({{run_total_inr}}) a month, of which model calls {{run_models}} |
| Payback | Month {{payback}}; months {{payback_range}} in five what-ifs |
| Net after 24 months | {{net_24}} ({{net_24_inr}}) |

The hours are valued at the cost of a back-office person in India, {{backoffice_month_inr}} a month or {{offshore_hour}}
an hour. This is the lower of the two rates in the cost model, so it is the harder test for payback. Valued at the
Australian award rate for a clerk, the same plan pays back in month {{payback_onshore}}.

Model calls cost {{run_models_usd}} a month because rules do most of the work. At these volumes the API is cheaper than
hosting a model. A CPU server for a self-hosted model would cost {{cpu_server}} a month, {{cpu_ratio}} times the
small-model calls it would replace.

Every volume and every minutes-per-item figure is an assumption, listed in Appendix B. Phase 0 is a two-week time study
that replaces them before the build starts. It also measures two things left out of payback: waiting time that is never
billed and deliveries that are never invoiced. On the assumed rates they are worth {{upside_total}} a month,
{{upside_ratio}} times the labour value. If Phase 0 finds even part of that, dwell time (L2) and missing invoices (I3)
move into Phase 1.

## The operation and the scope

The brief describes a company that runs refrigerated transport, general freight, linehaul, local distribution,
warehousing and storage. Its work sits in spreadsheets, email, a transport management system (TMS), telematics platforms
and chat. People carry the data from one to the next: they key bookings, check documents, call drivers, watch screens,
plan runs, match PODs to jobs, reconcile runs and check invoices.

The brief lists ten functions with 30 areas of automation. This report scores all 30 and answers each one in the matrix
(section 3 and Appendix A). Warehousing and storage are not among the ten functions. They share bookings, PODs and
invoices with transport, so the intake, POD and invoice checks cover warehouse jobs once their job types are in the TMS.

The design does not replace the TMS or the telematics platform, and it adds no customer portal or driver app. It reads
from and writes to the systems already in place, through their APIs.

The company's volumes, staffing and systems are not known. The volumes below are working figures for this report. None
of them comes from the company, and Phase 0 measures the real ones.

Table: Volumes assumed for a working day

{{table:volumes}}

Each matrix row also records the business lines the area touches: refrigerated (R), general freight (G), linehaul (L),
local distribution (D) and warehousing (W).

## Opportunity matrix

Each area is scored from 1 to 5 on value and on ease. Value counts the hours the work takes today, the money at stake
and the cost of a mistake. Ease counts how structured the input is, whether the systems can be reached through an API,
and how much the work varies from case to case. The method is adapted from UiPath's Automation Hub assessment [2],
Deloitte's guide to an automation roadmap [3] and stage 1 of the NSW Automation Guide [4]. The priority score is value
times ease. The phase follows the score and then the dependencies.

Each area then gets the simplest tool that does the job, tried in this order: a rule in code, a solver, a small language
model, a large language model. A model is used only where the input is free text or an image. A person approves where a
wrong action would cost money, spoil a load or put a driver over the hours limit.

![The 30 areas placed by value and ease. Each chip is one area, shaded by its roadmap phase. The number in the corner of each cell is value times ease.](figure:opportunity-grid)

Missing POD detection (P4) is the only area to score 25. It lists delivered jobs that have no POD; today a missing POD
comes to light when a customer queries an invoice. Nine areas score 20. Six of them sit in Phase 1 with the rest of the
intake, POD and cold-chain work. The other three wait for Phase 2 because they need Phase 1's data: constraint checks
(T2) need driver hours and the compliance register, and run reconciliation (I1) and missing invoices (I3) need PODs
matched to jobs. Allocation (T1) and route optimisation (T3) score lowest. They need clean data from the first two
phases, and the allocators have to trust the suggestions before they use them.

Table: How each function is automated

{{table:functions}}

Five areas use a model. Classification (B2) and extraction (B3) read booking emails, which arrive as free text,
spreadsheets and PDFs. Document extraction (K1) reads licences and certificates. OCR (P1) reads POD photos and scans.
Performance insights (M2) uses a large model to write a short note around figures that SQL has already worked out. The
other 25 areas come down to arithmetic, lookups and comparisons: temperature limits, expiry dates, geofences, dwell time,
docket sequences, rate cards and fatigue limits. Code does them the same way every time and costs nothing per run.

## Architecture

Data comes in through one adapter for each source system and lands in one PostgreSQL database. A job runner that keeps
its state in the same database schedules the work and retries what fails. Rules, solvers and a model gateway make the
decisions. A review queue shows people what needs them, and the results go back to the TMS, to drivers and to customers.

![The six layers, from the source systems at the top to what goes out at the bottom.](figure:architecture)

The design rests on five choices.

- One database holds bookings, runs, stops, reefer readings, GPS pings, PODs and invoices. PostGIS adds sites and
  geofences. The job runner (DBOS) stores its state there too, so there is no second system to run and back up.
- Every email, image, reading and API response is stored as it arrived, before it is parsed. When a parser is fixed, it
  can be run again over old data.
- Every inbound item gets a key from its message ID or a hash of its content. A second copy of the same email or POD is
  logged and skipped.
- A model is one step in a workflow and never the controller. Code calls it with a fixed schema, checks the answer and
  decides what happens next.
- Every decision is logged with its input, the rule or model and its version, the output, the tokens and cost, and the
  person who approved it.

### One booking from email to TMS

Table: What happens to one booking email

| Step | What happens | Done by |
| --- | --- | --- |
| 1 | The adapter reads the bookings mailbox through Microsoft Graph, stores the message and its attachments, and skips it if the same message has been seen | Rule |
| 2 | Sender and subject rules label the message as a booking, a change, a cancellation or a query. The small model labels what the rules cannot and returns a confidence score | Rule, then small model |
| 3 | A known customer's spreadsheet or EDI file goes through a parser written for that customer. Free text and PDFs go to the small model, which fills a fixed booking schema in JSON. An answer that fails the schema, or comes back unsure, goes to the large model once | Parser, small model, large model |
| 4 | The booking is checked against master data: account, known address, service, temperature class, vehicle capacity, delivery window, and duplicates of an open booking | Rule |
| 5 | A booking that passes every check is created in the TMS through its API. One that fails a check, or has an unsure field, waits in the review queue with that field marked. Until extraction is proven accurate for a customer, a person confirms every booking from that customer | Rule; a person for exceptions |
| 6 | The audit log records each decision with the model used, the tokens and the cost | Rule |

### What fails, and what happens then

Table: Failure cases and how each is handled

| Failure | How it is caught | What happens |
| --- | --- | --- |
| The same email arrives twice, or a customer sends a booking again | The message ID or content hash matches a stored item; an open booking has the same account, reference, date and addresses | The copy is logged and skipped. A near match goes to the review queue |
| A POD photo is blurred, cut off or unsigned | OCR confidence is under the threshold, or the docket number or signature field is empty | The driver gets a message to take it again. The job stays on the missing-POD list (P4) |
| A reefer unit stops sending readings | No reading for longer than the unit's reporting interval plus a margin | A sensor-gap alert goes to the operations owner. The load is not marked compliant for that period |
| The TMS API times out or is down | Timeout or server error | Retries with exponential backoff. After the last retry the job goes to a dead-letter queue and shows on the review screen |
| The model returns broken JSON or a field that fails validation | Pydantic schema check | One retry on the large model, then the review queue |
| A GPS ping jumps across the city | The speed implied between two pings is impossible | The ping is dropped and counted. A unit that keeps doing it raises a fault for IT |

### When an agent, and when plain automation

Anthropic's guide to building agents [5] calls a system a workflow when code fixes the order of its steps, and an
agent when the model chooses its own steps. It advises starting with the simplest option that works. Every area in the
matrix has steps that can be written down in advance, so each one is built as a workflow: code calls a rule, a solver
or a model at a known point.

Investigating an unclear exception has no fixed steps. When a run is late and the reason is not obvious, a person opens the
TMS, the telematics screen, the POD and the messages, and what they look at next depends on what each screen shows.
Phase 3 pilots an agent for this work. It reads those records through read-only tools and writes up what it found for
the person handling the exception. It cannot change a record or message anyone. At {{agent_runs}} investigations a
month (20 a week, an assumption) it costs {{usd_agent}} a month in model calls.

### Tools for the agent: MCP servers and skills

The agent reaches the company's systems through Model Context Protocol (MCP) servers [21]. An MCP server publishes a
set of named tools, and any MCP client can call them. The tools are written once and serve the agent pilot and the
engineers' own coding agents.

Table: MCP servers for the agent pilot

| Server | Built with | What it exposes | Limit |
| --- | --- | --- | --- |
| TMS and telematics | FastMCP, over the adapters the workflows already use | Runs, stops, vehicle positions and reefer readings for a job, a run or a time window | Read tools only. A tool that writes is added later, and only behind a person's approval |
| POD and documents | docling-mcp for PDFs, and our own tool over the POD store | The POD image, the fields already read from it, and a document converted to text | It returns what the OCR step stored and makes no new model call |
| PostgreSQL | FastMCP, with one query tool | SELECT on a set of reporting views | The server connects as a database role that holds SELECT on those views and nothing else. The views are `security_invoker` views, so row-level security on the tables applies to that role |
| Browser | microsoft/playwright-mcp | A TMS screen that has no API | Last resort. It works from the page's accessibility snapshot, so it needs no screenshots and no vision model |

The database enforces the read-only limit, because a flag set by the client can be undone by the client. In August 2025
Datadog Security Labs showed that the reference Postgres MCP server, which wrapped each query in a read-only
transaction, would run `COMMIT;` followed by any other statement [18]. That server is now archived. A role with no
write privilege refuses the write wherever it comes from, and row-level security policies limit which rows the role can
read [19].

The checks the agent needs are packaged as Agent Skills. A skill is a folder with a `SKILL.md` file, which holds a name,
a description and instructions, and it can carry scripts. The agent reads only the name and description at the start,
about 100 tokens a skill, and loads the rest when a task calls for it [20].

Table: Skills for the operations agent

| Skill | What it does |
| --- | --- |
| Cold-chain excursion check | Runs the rule from R2 over one load's readings and returns each excursion with its start, length and peak temperature |
| POD sequence audit | Runs the check from P3 for one driver and day and returns the gaps in docket numbers and the stops out of order |
| Invoice reconciliation | Runs the matching from I1 and I2 for one run and returns the jobs with no POD or no invoice line, and the lines that differ from the rate card |
| caveman | Clipped wording for what the agent writes between tool calls, and a local proxy that trims tool output before the model reads it [17] |

The first three run the same tested code as the workflows. The agent calls them and reports what they return, and it
does no arithmetic on temperatures, docket numbers or charges itself.

## Technology stack

The design assumes the company uses Microsoft 365 and Azure, so everything runs in its own Azure tenancy in Australia
East under its own sign-in, backup and security controls. The same design runs on AWS or Google Cloud with their
equivalent services. Every component below is open source except the hosted model API and the Azure services. Appendix
E lists the projects with their licences.

Table: Recommended stack, with the alternatives turned down

| Layer | Choice | Licence | Why | Turned down |
| --- | --- | --- | --- | --- |
| Adapters | Python, httpx for APIs, tenacity for retries | PSF, BSD-3-Clause, Apache-2.0 | One language for adapters, rules and model calls | A low-code integration platform: logic hidden in screens, priced per run |
| Store | PostgreSQL with PostGIS, as Azure Database for PostgreSQL flexible server | PostgreSQL, GPL-2.0 (PostGIS) | One store for operations data, geofences and job state, with managed backups | A separate time-series database: not needed at {{reefer_runs}} refrigerated runs a day |
| Durable jobs | DBOS Transact | MIT | Workflows, timers and retries kept in the same PostgreSQL; nothing extra to host | Temporal: a cluster of its own to run. n8n: under the Sustainable Use License, which is not open source |
| Rules | Plain Python functions with pytest | (our code) | Each rule is a function with tests; limit values sit in tables the operations team can read | A rules engine: one more language to learn and harder to test |
| Schemas | Pydantic | MIT | Every model answer is checked against a typed schema before use | Parsing free-text answers |
| Matching | RapidFuzz | MIT | POD-to-job matching on names and addresses | |
| Documents | docling for PDFs and spreadsheets; PaddleOCR for scanned licences | MIT, Apache-2.0 | Runs inside the tenancy | Cloud OCR services: charged per page, and the documents leave the tenancy |
| Model gateway | LiteLLM | MIT, except its enterprise folder | One interface to hosted and self-hosted models; tokens, cost and budget per call | Calling each provider's SDK directly: a provider change touches every caller |
| Small model | Claude Haiku 5.5 through the API; Qwen3-4B or Qwen3-VL-4B under Ollama where data must stay in the tenancy | Commercial API; Apache-2.0 and MIT | Cheapest per call at these volumes (section 6) | Qwen2.5-3B: its licence does not allow commercial use |
| Large model | Claude Sonnet 5.5 | Commercial API | Fallback for failed small-model answers, weekly notes, the agent pilot | Claude Opus 5.5: twice the price per token, and no job here needs it |
| Solvers | OR-Tools for allocation; VROOM with OSRM for routes | Apache-2.0, BSD-2-Clause | Open-source solvers; road times from OpenStreetMap | A routing API charged per request |
| Reporting | Metabase, open-source edition | AGPL-3.0 | Managers build their own questions on the reporting tables | Superset (Apache-2.0) if the AGPL is a concern for the company |
| Model logging | Own tables first; Langfuse when full traces are needed | MIT, except its enterprise folders | Tokens and cost per call from the first day | |
| Agent tools | MCP servers built with FastMCP; docling-mcp for documents; playwright-mcp for a screen with no API | Apache-2.0, MIT, Apache-2.0 | One protocol for every tool the agent calls (section 4) | The archived reference Postgres MCP server: its read-only mode could be bypassed [18] |

## Model choice and token use

This section covers which model does which job and how token use is kept low. Where an agent is used, and where plain
automation is enough, is covered in section 4.

Table: Model calls a month once all phases are live

{{table:calls}}

These counts follow from the volumes in section 2. Token counts per call are assumptions until the proof of concept
measures them on sample emails and PODs. Prices are Anthropic's list prices on 11 December 2026 [7].

The fallback line costs the most. It assumes that {{fallback_share}} of messages and PODs go on to the large model, and
that tenth costs {{usd_fallback}} a month, twice the {{usd_small}} spent on the small model for everything else. The log
records the fallback rate per customer from the first day, so it can be watched and brought down.

Six rules keep token use low.

1. No model call where a rule will do. {{tier_no_model}} of the 30 areas make no model call at all.
2. Clean input. Signatures, quoted replies, disclaimers and HTML are stripped before an email reaches the model, and only
   the attachment text that matters is sent.
3. A fixed JSON schema for the answer. The model returns the fields and nothing else. Output tokens cost five times as
   much as input tokens on both models.
4. Caching for what repeats. The instructions and the customer list are the same in every call. On Haiku 5.5 a cache
   hit costs US$0.01 per million tokens, a tenth of the normal input price [7].
5. Batch for what can wait. The weekly notes and the licence and certificate extraction can wait, so they go through
   the Batch API at half price [7].
6. Small model first, large model only when the small one fails or is unsure. The Hybrid LLM paper sends each query to
   a small or a large model by its predicted difficulty, and reports up to 40% fewer calls to the large model with no
   drop in response quality [6].

The `caveman` project [17] has two parts. Its skill tells the model to answer in clipped words. The project's own tests
put the default voice 3% shorter than a plain instruction to answer concisely, and its strongest setting 35% shorter.
Its local proxy trims logs, JSON and other tool output before the model reads them. On the project's benchmark of 32
coding and operations tasks with Sonnet 5.5, sessions used 16.3% fewer input tokens and cost 42.9% less. The extraction
calls here gain little from either part, because code already cleans the input and the answer is short JSON. It fits
the agent pilot, where the model reads tool output and writes between tool calls. The proof of concept measures the
skill against plain instructions on the same samples.

Table: Self-hosting the small model, against the API

{{table:hosting}}

A self-hosted CPU server matches the API's cost at about {{cpu_break_even}} items a month, and a GPU server at
{{gpu_break_even}}. The forecast is {{small_items}}. Use the API, with the data controls in section 11, and keep the
self-hosted path ready for any data that may not leave the tenancy. The proof of concept runs Qwen3 [12] under Ollama on
the same samples, so that choice can rest on measured accuracy and speed.

## Business outcomes and how they are measured

![Hours released a working day, by work item, once each phase is live.](figure:hours-released)

POD handling and booking intake release the most time, followed by run reconciliation and charge checks. Planning
releases little, because the cost model assumes allocators keep three quarters of their planning time to check and
accept every plan.

The brief asks for less manual work with better accuracy, visibility and efficiency. Each gets measures that can be
counted the same way before go-live, in the Phase 0 baseline, and after it.

Table: How each outcome is measured

| Outcome | Measure | Where it comes from |
| --- | --- | --- |
| Efficiency | Back-office hours a working day on the 15 work items | Phase 0 time study, then the audit log |
| Efficiency | Bookings created in the TMS with no one touching them, as a share of all bookings | Audit log |
| Accuracy | Booking fields corrected after creation, per 100 bookings | TMS change history |
| Accuracy | Invoice lines that differ from the rate card, found before the invoice goes out | Charge checks (I2) |
| Visibility | Minutes from a temperature excursion to the alert reaching its owner | Reefer readings and the alert log |
| Visibility | Hours from delivery to POD attached in the TMS | TMS and the POD store |
| Revenue | Waiting time billed, against waiting time recorded at sites | Dwell records (L2) and invoices |
| Compliance | Runs allocated to a driver over the hours limit or with an expired licence; the target is none | Constraint checks (T2) and the compliance register |

## Costs and payback

Amounts are in Australian dollars, with rupees beside the main ones, at the ECB reference rates for 10 December 2026:
A$1 = ₹{{aud_inr}} and US$1 = A${{usd_aud}} [9]. Azure prices are pay-as-you-go list prices for Australia East on
11 December 2026 [8]. The XLSX cost model holds every input in its own cell with its source, and the figures in this
report are checked against it.

The base case pays back in month {{payback}}. The lowest point is {{deepest}} ({{deepest_inr}}) in month
{{deepest_month}}, the end of the build, which is the cash needed before the system pays for itself. The running cost is
covered once {{break_even_hours}} hours a day are released, against {{hours_released}} in the base case, and
{{value_kept}} of the value is left after running costs.

![Cumulative cash flow over 24 months. The band shows the range of the five what-ifs.](figure:cash-flow)

Table: Payback under each what-if

{{table:scenarios}}

The time-saved what-if moves payback furthest. If each work item saves a quarter less time than assumed, payback moves
to month {{payback_share}}. This is why every phase has a two-week shadow run that measures the time saved before the
next phase starts.

### Build

The build team is {{team_fte}} people (a lead AI engineer, two integration engineers, a full-stack engineer and a tester
half time) at a blended {{team_month_inr}} a month each. Half of a back-office lead joins them for design, test data and
acceptance, at {{backoffice_month_inr}} a month. That comes to {{build_month}} a month and {{build_total}}
({{build_total_inr}}) over {{build_months}} months. These rates are assumptions, to be replaced with the build
team's actual rates.

### Running

Table: Running cost a month once all three phases are live

{{table:running}}

The servers start in month 3 for the Phase 1 shadow run. Model calls start in month 4, when Phase 1 goes live.

### Value of an hour

An hour of back-office time is valued at {{offshore_hour}} ({{offshore_hour_inr}}): {{backoffice_month_inr}} a month
over 22 working days of 8 hours. The onshore comparison uses the Clerks Private Sector Award, Level 2, first year,
A$29.45 an hour [10], plus 30% on-costs, which gives {{onshore_hour}}. Each phase starts paying in the month it goes
live, at half value in that first month.

### Upside not counted in payback

Table: Revenue that the checks could recover, on assumed rates

{{table:upside}}

Together this is {{upside_total}} a month, {{upside_ratio}} times the value of the released hours. Both lines rest on
guesses about how much revenue leaks today, so neither is counted in payback. Phase 0 measures them from the rate cards,
the dwell records and the invoices.

## Roadmap

![The four phases over 35 weeks. Each phase is built, runs alongside the team for two weeks, then goes live.](figure:roadmap)

Table: What each phase delivers

| Phase | Weeks | Areas | Released a day | Goes live when |
| --- | --- | --- | ---: | --- |
| 0 Discovery and time study | {{weeks_p0}} | None | | Access is in place, the sample data is collected and the minutes per item are measured |
| 1 Intake, PODs, cold chain | {{weeks_p1}} | {{areas_p1}} ({{count_p1}} areas) | {{hours_p1}} hours | Field accuracy on the shadow-run bookings meets the agreed level, and every excursion in the reefer logs raised an alert |
| 2 Runs, drivers, invoices | {{weeks_p2}} | {{areas_p2}} ({{count_p2}} areas) | {{hours_p2}} hours | The charge checks find what the accounts team found on the shadow-run invoices |
| 3 Planning and reporting | {{weeks_p3}} | {{areas_p3}} ({{count_p3}} areas), and the agent pilot | {{hours_p3}} hours | Allocators have worked from the suggested plans through the shadow run, and managers have checked the weekly notes against the dashboards |

Phase 1 comes first because its areas score highest and need only read access to the mailbox, the POD images, the
reefer readings and the TMS. Phase 2 needs driver times, rate cards and the compliance register as data, and uses the
PODs that Phase 1 matches to jobs. Phase 3 needs the clean history of the first two phases, and allocators who have seen
the system's checks work before they take its plans.

Each phase ends with a two-week shadow run. The system runs alongside the team on live work, its output is compared with
what the team did, and the phase goes live only when the agreed accuracy is met.

Phase 0 needs these from the company:

- read access to the bookings mailbox, through Microsoft Graph or IMAP;
- TMS API documentation and a test account;
- API access to the telematics and reefer platforms;
- two weeks of past booking emails, POD images, reefer readings and invoices, as test data;
- rate cards and customer contracts, including the free time allowed at each site;
- a decision on where personal information may be processed (section 11);
- a back-office lead for half their time.

## Proof of concept

The proof of concept is being built on 11 December 2026, after this draft. It covers booking extraction, POD reading
with the sequence check, temperature excursions and invoice exceptions with a person approving, and it logs tokens and
cost for every model call. It runs a small open model under Ollama next to the API model on the same samples. Its
measured numbers will replace the assumptions in Appendix B marked "measured in the PoC".

## Risks and controls

Table: Risks and how each is controlled

| Risk | What could go wrong | Control |
| --- | --- | --- |
| Personal information sent overseas | Booking emails and PODs carry names, addresses and signatures. Under APP 8.1, before disclosing personal information to an overseas recipient the company must take reasonable steps to ensure the recipient does not breach the Australian Privacy Principles; under section 16C the recipient's acts can be treated as the company's own [11] | Data is stored in Australia East. Before go-live the company decides, for each kind of data, between the model API under contract terms with fields it does not need removed, and the self-hosted model inside the tenancy ({{cpu_server}} to {{gpu_server}} a month more) |
| Security of the data | APP 11.1 requires reasonable steps to protect personal information from misuse, interference and loss, and from unauthorised access, modification or disclosure [11] | The company's own sign-in, service accounts with the least access they need, secrets in a key vault, an audit log of every read and decision, and retention rules |
| Chain of responsibility | Under the Heavy Vehicle National Law a person who schedules the transport of goods by a heavy vehicle, or the work and rest times of its driver, is a scheduler and a party in the chain of responsibility (section 5). Each party must ensure, so far as is reasonably practicable, the safety of its transport activities (section 26C) [13]. An allocation tool that ignored driver hours could encourage a breach | The constraint checks (T2) test every suggested plan against the driver's hours and licence before it is shown. A plan that breaks a limit is refused. The allocator accepts every plan, and an override needs a logged reason |
| Fatigue rules coded wrong | A wrong limit lets a driver work past the standard hours | The standard hours (12 hours' work in any 24 hours, 72 hours in 7 days, and the shorter periods) come from Schedule 1 of the Fatigue Management National Regulation [14]. They are held as a table with a test for each row |
| Cold chain | A missed excursion spoils a load; a false alarm wastes a call to the driver | Limits follow the AFGC cold chain guidelines (chilled food never warmer than +5 °C, frozen never warmer than −18 °C) unless the producer sets its own [15]. Door openings get an allowance, a gap in readings raises its own alert, and operations decides what happens to the load |
| Wrong extraction | A misread pallet count or date creates a wrong booking | Schema checks, master-data checks, and a person confirming every booking from a customer until extraction for that customer is proven accurate |
| Staff do not trust the output | People keep checking by hand and the hours are not released | Shadow runs on live work; corrections made in the review queue are logged and used to fix rules and prompts |
| The agent is misled by what it reads | An email or a POD can carry text written as an instruction to the model | The agent has read-only tools, so it cannot change a record or message anyone. Its write-up goes to a person. The database role limits what it can read, and every tool call is logged |
| Model price or behaviour changes | Costs rise, or answers change after a model update | Cost per call logged with a monthly budget alarm; a fixed test set re-run before any model change |
| TMS integration | The TMS has no API for a step, or limits the call rate | Checked in Phase 0. File exports where there is no API; screen automation only as a last resort |

## Appendix A. Full opportunity matrix {.appendix .wide}

V is value and E is ease, each from 1 to 5; the score is V times E. Lines: refrigerated (R), general freight (G),
linehaul (L), local distribution (D), warehousing (W).

{{table:matrix}}

## Appendix B. Assumptions {.appendix}

Every figure in this table is an assumption. Phase 0 measures the volumes first.

{{table:assumptions}}

## Appendix C. Prices, rates and plan dates {.appendix}

{{table:prices}}

## Appendix D. Hours by work item {.appendix .page}

Hours today are the volume a day times the minutes per item. Hours released are hours today times the share released.

{{table:work}}

## Appendix E. Open-source projects in the stack {.appendix}

Licence, stars and last commit as reported by the GitHub API on 11 December 2026 [16].

{{table:repos}}

## Sources {.appendix .sources .page}

1. SLIC, "AI Task: Logistics Operations Automation", 2 pages, the brief for this work.
2. UiPath, Automation Hub user guide, "Detailed assessment algorithm".
   https://docs.uipath.com/automation-hub/automation-cloud/latest/user-guide/information-about-the-detailed-assessment-algorithm
3. Deloitte, "Developing an enterprise automation roadmap".
   https://www2.deloitte.com/us/en/pages/financial-advisory/articles/developing-an-enterprise-automation-roadmap.html
4. Digital NSW, NSW Automation Guide, "Stage 1: discover".
   https://www.digital.nsw.gov.au/delivery/nsw-automation-guide/automation-lifecycle/stage-1-discover
5. Anthropic, "Building effective agents", December 2024. https://www.anthropic.com/engineering/building-effective-agents
6. D. Ding and others, "Hybrid LLM: cost-efficient and quality-aware query routing", 2024. https://arxiv.org/abs/2404.14618
7. Anthropic, Claude API pricing, read 11 December 2026. https://platform.claude.com/docs/en/about-claude/pricing
8. Microsoft, Azure retail prices API, Australia East, pay as you go, Linux, read 11 December 2026.
   https://prices.azure.com/api/retail/prices
9. European Central Bank reference rates for 10 December 2026, read through https://api.frankfurter.dev
10. Fair Work Commission, Clerks Private Sector Award 2020 [MA000002], clause 16.1, rates from 1 July 2026.
    https://awards.fairwork.gov.au/MA000002.html
11. Privacy Act 1988 (Cth), Schedule 1, Australian Privacy Principles 8.1 and 11.1, compilation C2026C00227.
    https://www.legislation.gov.au/C2004A03712/latest/text
12. Qwen, Qwen3-4B model card on Hugging Face, licence Apache-2.0. https://huggingface.co/Qwen/Qwen3-4B
13. Heavy Vehicle National Law (Queensland), sections 5 and 26C, reprint current from 1 August 2026.
    https://www.legislation.qld.gov.au/view/html/inforce/current/act-2012-hvnlq
14. Heavy Vehicle (Fatigue Management) National Regulation, Schedule 1, Table 1, reprint current from 1 August 2026.
    https://www.legislation.qld.gov.au/view/html/inforce/current/sl-2013-0078
15. Australian Food and Grocery Council, Australian Cold Chain Guidelines 2017, section 3.
    https://afgc.org.au/wp-content/uploads/2024/10/Australian-Cold-Chain-Guidelines-2017.pdf
16. GitHub REST API, repository records, read 11 December 2026. https://docs.github.com/en/rest/repos/repos
17. J. Brussee, caveman, README read 11 December 2026. https://github.com/JuliusBrussee/caveman
18. S. Mola, Datadog Security Labs, "MCP vulnerability case study: SQL injection in the Postgres MCP server",
    21 August 2025.
    https://securitylabs.datadoghq.com/articles/mcp-vulnerability-case-study-SQL-injection-in-the-postgresql-mcp-server/
19. PostgreSQL documentation, "Row security policies" and "CREATE VIEW" (`security_invoker`).
    https://www.postgresql.org/docs/current/ddl-rowsecurity.html
20. Agent Skills specification. https://agentskills.io/specification
21. Model Context Protocol specification. https://modelcontextprotocol.io/specification/latest
