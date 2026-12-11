# Trace from the brief to the answers

Every line of the brief (`AI Task.pdf`, 2 pages) and where the submission answers it.

- Report: `deliverables/Logistics-Automation_Report.pdf`, 25 pages.
- Deck: `deliverables/Logistics-Automation_Deck.pptx` and `.pdf`, 21 slides. Slides 1 to 15 are the main deck and 16 to 21 the
  backup slides.
- Cost model: `deliverables/Logistics-Automation_Cost-Model.xlsx`, nine sheets.

Page and slide numbers are those of the build of 11 December 2026. They are checked again after every rebuild.

## The company and the problem (page 1)

| Ref | The brief says | Answered in | Done |
| --- | --- | --- | --- |
| C0 | You are an AI engineer at a leading transport and logistics company | Report section 2, p. 4: the brief puts the author inside the company; Table 2 sets out who builds and supports the system | [x] |
| C1 | Operates across refrigerated transport, general freight, linehaul, local distribution, warehousing and storage | Report section 2, p. 4: the scope, and why warehouse work waits for a later round. Appendix A, p. 20 to 21: the last column lists the business lines each area touches | [x] |
| C2 | Manual work today: data entry, document checking, communication, coordination, planning, tracking, reconciliation, invoicing | Report section 2, p. 4. Appendix A, p. 20 to 21: column "Assumed today" for each of the 30 areas. Appendix D, p. 24: hours a day for each of 15 work items | [x] |
| C3 | Systems: multiple spreadsheets, emails, a TMS, telematics platforms, communication channels | Report section 4, p. 7: Figure 2, one adapter for each source, and the registers kept in spreadsheets today, loaded into the database in Phase 0. Deck slide 5 | [x] |
| C4 | Goal: a more integrated, intelligent and automated operational environment | Report section 4, p. 6 to 8, and section 9, p. 15 to 16. Deck slides 5 and 12 | [x] |
| C5 | Remove manual work while improving accuracy, visibility and operational efficiency | Report section 7, p. 11 to 12: Figure 3 for the hours and Table 12 for the measures of efficiency, accuracy and visibility. Deck slide 10 | [x] |

## Business functions and areas of automation (pages 1 and 2)

Each area has one row in the matrix. The row holds the manual work today, how it is automated, the tier, the data it
needs, value, ease, score, what a person approves, the phase and the business lines. The same 30 rows are in the
"Matrix" sheet of the cost model, and every area is placed on deck slides 3 and 4.

| Ref | Function | Area | Tier | Phase | Matrix row | Done |
| --- | --- | --- | --- | --- | --- | --- |
| B1 | Booking management | Email reading | Rule | 1 | Appendix A, p. 20 | [x] |
| B2 | Booking management | Classification | Small model | 1 | Appendix A, p. 20 | [x] |
| B3 | Booking management | Data extraction | Small model | 1 | Appendix A, p. 20 | [x] |
| B4 | Booking management | Validation | Rule | 1 | Appendix A, p. 20 | [x] |
| T1 | Transport planning | Allocation assistance | Solver | 3 | Appendix A, p. 20 | [x] |
| T2 | Transport planning | Constraint checking | Rule | 2 | Appendix A, p. 20 | [x] |
| T3 | Transport planning | Route optimisation | Solver | 3 | Appendix A, p. 20 | [x] |
| O1 | Daily operations | Driver notifications | Rule | 2 | Appendix A, p. 20 | [x] |
| O2 | Daily operations | Paperwork readiness | Rule | 2 | Appendix A, p. 20 | [x] |
| O3 | Daily operations | Exception alerts | Rule | 1 | Appendix A, p. 20 | [x] |
| R1 | Temperature tracking | Temperature monitoring | Rule | 1 | Appendix A, p. 20 | [x] |
| R2 | Temperature tracking | Excursion detection | Rule | 1 | Appendix A, p. 20 | [x] |
| R3 | Temperature tracking | Compliance reporting | Rule | 1 | Appendix A, p. 20 | [x] |
| D1 | Driver management | Start and end time recording | Rule | 2 | Appendix A, p. 20 | [x] |
| D2 | Driver management | Attendance discrepancies | Rule | 2 | Appendix A, p. 20 | [x] |
| D3 | Driver management | Shift analysis | Rule | 2 | Appendix A, p. 20 | [x] |
| L1 | Customer locations | GPS-based arrival and departure | Rule | 2 | Appendix A, p. 20 | [x] |
| L2 | Customer locations | Dwell-time analysis | Rule | 2 | Appendix A, p. 20 | [x] |
| K1 | Compliance | Document extraction | Small model | 2 | Appendix A, p. 20 | [x] |
| K2 | Compliance | Expiry monitoring | Rule | 1 | Appendix A, p. 20 | [x] |
| K3 | Compliance | Compliance alerts | Rule | 1 | Appendix A, p. 20 | [x] |
| P1 | POD management | OCR | Small model | 1 | Appendix A, p. 20 | [x] |
| P2 | POD management | Document matching | Rule | 1 | Appendix A, p. 21 | [x] |
| P3 | POD management | Sequence validation | Rule | 1 | Appendix A, p. 21 | [x] |
| P4 | POD management | Missing POD detection | Rule | 1 | Appendix A, p. 21 | [x] |
| I1 | Invoicing | Run reconciliation | Rule | 2 | Appendix A, p. 21 | [x] |
| I2 | Invoicing | Charge validation | Rule | 2 | Appendix A, p. 21 | [x] |
| I3 | Invoicing | Missing invoice identification | Rule | 2 | Appendix A, p. 21 | [x] |
| M1 | Management reporting | Automated operational reports | Rule | 3 | Appendix A, p. 21 | [x] |
| M2 | Management reporting | Performance insights | Large model | 3 | Appendix A, p. 21 | [x] |

## Submission requirements (page 2)

| Ref | The brief asks for | Answered in | Done |
| --- | --- | --- | --- |
| S1 | Process-wise automation opportunity matrix | Report section 3, p. 5 to 6, and Appendix A, p. 20 to 21. Cost model, sheet "Matrix". Deck slides 3 and 4 | [x] |
| S2 | Proposed end-to-end automation architecture | Report section 4, p. 6 to 8, and Appendix F, p. 25 to 26. Deck slides 5 and 6, and backup slides 17 and 21 | [x] |
| S3 | Recommended technology stack | Report section 5, p. 8 to 9, section 6, p. 10 to 11, and Appendix E, p. 25. Deck slides 7, 8 and 9, and backup slide 20 | [x] |
| S4 | Expected business outcomes and indicative cost estimates | Report section 7, p. 11 to 12, section 8, p. 13 to 15, and Appendices B to D, p. 22 to 24. Cost model, all sheets. Deck slides 10 and 11, and backup slides 18 and 19 | [x] |
| S5 | Prioritised implementation roadmap | Report section 9, p. 15 to 16. Deck slides 12 and 15 | [x] |
| S6 | A presentation explaining the recommendations | Deck, with speaker notes on every slide | [x] |
| S7 | A small proof of concept is welcome, not mandatory | Code and test data in `backend/`, measured results in `backend/poc/results/`. Report section 10, p. 16 to 18: Tables 18 to 20. Deck slide 13 | [x] |
| S8 | Deadline: within 3 calendar days (Friday 11 December 2026) | Submission | [ ] |
