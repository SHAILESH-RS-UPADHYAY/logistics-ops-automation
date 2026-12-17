# Where the week's misses come from

The week's misses, grouped by cause and counted on 17 Dec 2026 from the run's database. The bookings themselves, with
their PO, are in `booked` in `results.json`; the source of each value there is as it stood at the end of the run, and
a booking with no PO shows "profile" as the source of its reference, because completion marks every empty source that
way. Nothing was changed in the desk's code after the run.

- 51 good bookings went to manual review as a temperature conflict with the customer's profile. 49 of those emails
  name no temperature: the model filled one in (48 times "ambient", once "chilled") and completion treated it as
  stated. In the other 2 (v1211-090, v1214-019) the email says "-18" and the model read ambient. The held-out set
  found the same problem.
- 29 of the 36 changes and cancellations that missed point at a booking that never reached the TMS: 25 lost to the
  temperature conflict, 3 to the forwarded-email cut below (v1214-068 twice, v1215-029) and 1 to a delivery suburb
  the desk did not read (v1211-048: Regency Park is in master data). All 29 went to review. Of the other 7, 3 found
  their booking but did not apply the new date and were filed as "no field changed" (v1211-099, v1214-035,
  v1215-039; the cause is not traced yet), 2 were filed by the model as another kind of email, and 2 found no
  booking although it was in the TMS (v1211-002 and v1211-006, see the PO item below).
- 15 emails were forwarded bookings, and 14 of them missed. The text cleaner cuts the email at the forwarded "From:"
  line, so only the forwarder's one line ("See below, can you action", "FYI, please book" or "Pls arrange") and the
  "Forwarded message" line are left. 10 went to review with no date, 1 was filed as a change with nothing changed, and 3
  were booked wrong from the lane and a date the model guessed.
- 15 emails were labelled a confirmation by the rule for short emails (when no keyword rule fires, an email
  of 30 words or fewer that is a reply or has a thanks or confirm word is a confirmation). 10 were replies on a thread and 5 had a thanks word. They were 8
  time slot requests, 6 ETA questions and 1 warehouse question.
- 6 newsletters ("Freight Weekly", diesel prices) were labelled inquiries by the "prices" rule.
- The PO is not one of the six scored fields (customer, pickup, delivery, date, pallets, temperature). 137 of the
  140 bookings stored a PO, and the model split 20 of them with a colon. Order numbers are compared without
  punctuation, so 13 of those still match. The other 7 also changed digits (POL-4101 stored as POL-410:101), and a
  later email that quotes the right PO misses the booking, as v1211-002 and v1211-006 did with v1211-001.
- `order_number()` drops a leading "PO" after it strips punctuation, so Polar Pantry's "POL-4343" becomes L4343 and
  the same order written "poPOL-4343" (v1214-005) becomes POL4343. The two no longer match. No email in either run hit this.
- v1217-078 ("7 pals freezer to Laverton North Mon", sent Thu 17 Dec) went to review as "delivery date is missing,
  unclear or in the past"; the cause is not traced yet.
- Three linehaul slot and ETA emails (v1211-032, v1211-079,
  v1211-083) are about bookings that never reached the TMS, so they were filed for customer service instead of the
  linehaul team.
- For "N pals" the model sometimes returns no pallet count. Of 31 booked "pals" emails that were not forwarded, the
  count came from the email for 25 and from the customer's lane for 6, and 5 of those 6 were wrong.

The 24 wrong bookings, with what is wrong (expected, then booked):

| Cause | Emails | What is wrong |
| --- | --- | --- |
| No temperature in the email, model wrote ambient | v1211-052, v1211-075, v1211-097, v1214-004, v1214-027, v1214-071, v1215-023, v1216-018, v1216-048, v1216-058, v1216-069, v1216-088, v1216-099, v1217-015, v1217-030 | temperature chilled, booked ambient |
| No pallet count from the model for "pals", the lane filled its own | v1211-011 (11, 20), v1215-009 (9, 12), v1216-028 (9, 14), v1216-029 (3, 8), v1216-070 (21, 12) | pallets |
| Forwarded email cut by the cleaner | v1214-099, v1215-073, v1215-080 | date 16 Dec, booked 15 Dec; delivery suburb, pallets and service; pallets 4, booked 5 |
| "Mon" in an email sent on Tue 15 Dec | v1215-063 | date Mon 21 Dec, booked Wed 16 Dec |
