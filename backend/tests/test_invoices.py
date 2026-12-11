from decimal import Decimal

from app.invoices import InvoiceLine, Job, Mismatch, Problem, RateCard, price, reconcile

CARD = RateCard(
    per_pallet=Decimal("38.50"),
    fuel_levy_percent=Decimal("17.5"),
    free_minutes_on_site=30,
    waiting_per_block=Decimal("22.00"),
)
CARDS = {"Harbour Fresh Seafoods": CARD}


def job(job_id: str, pallets: int = 10, minutes_on_site: int = 20) -> Job:
    return Job(job_id, "Harbour Fresh Seafoods", pallets, minutes_on_site)


def test_freight_carries_the_fuel_levy() -> None:
    # 10 pallets at 38.50 is 385.00, and 17.5% of that is 67.38 after rounding the total.
    assert price(job("J-1"), CARD) == Decimal("452.38")


def test_waiting_is_charged_for_each_started_block_over_the_free_time() -> None:
    # 47 minutes on site is 17 over the free 30, which starts a second 15-minute block.
    assert price(job("J-1", minutes_on_site=47), CARD) == Decimal("496.38")


def test_time_on_site_within_the_free_time_adds_nothing() -> None:
    assert price(job("J-1", minutes_on_site=30), CARD) == Decimal("452.38")


def test_a_run_with_every_pod_and_every_line_right_has_nothing_to_review() -> None:
    lines = [InvoiceLine("J-1", Decimal("452.38")), InvoiceLine("J-2", Decimal("452.38"))]

    assert reconcile([job("J-1"), job("J-2")], ["J-1", "J-2"], lines, CARDS) == []


def test_a_delivered_job_with_no_pod_is_held_back() -> None:
    lines = [InvoiceLine("J-1", Decimal("452.38"))]

    assert reconcile([job("J-1")], [], lines, CARDS) == [Mismatch("J-1", Problem.NO_POD)]


def test_a_job_with_a_pod_and_no_invoice_line_is_listed_with_what_it_should_bill() -> None:
    assert reconcile([job("J-1")], ["J-1"], [], CARDS) == [
        Mismatch("J-1", Problem.NOT_INVOICED, expected=Decimal("452.38"))
    ]


def test_unbilled_waiting_time_shows_as_a_wrong_charge() -> None:
    waited = job("J-1", minutes_on_site=75)
    lines = [InvoiceLine("J-1", Decimal("452.38"))]

    assert reconcile([waited], ["J-1"], lines, CARDS) == [
        Mismatch("J-1", Problem.WRONG_CHARGE, Decimal("518.38"), Decimal("452.38"))
    ]


def test_an_invoice_line_for_a_job_that_is_not_on_the_run_is_listed() -> None:
    lines = [InvoiceLine("J-9", Decimal("120.00"))]

    assert reconcile([], [], lines, CARDS) == [
        Mismatch("J-9", Problem.NO_SUCH_JOB, invoiced=Decimal("120.00"))
    ]


def test_a_job_invoiced_twice_is_listed() -> None:
    line = InvoiceLine("J-1", Decimal("452.38"))

    assert reconcile([job("J-1")], ["J-1"], [line, line], CARDS) == [
        Mismatch("J-1", Problem.INVOICED_TWICE, invoiced=Decimal("452.38"))
    ]


def test_a_customer_with_no_rate_card_is_listed_and_the_run_still_checked() -> None:
    stranger = Job("J-2", "Nobody Pty Ltd", 4, 10)
    lines = [InvoiceLine("J-2", Decimal("99.00"))]

    assert reconcile([stranger], ["J-2"], lines, CARDS) == [
        Mismatch("J-2", Problem.NO_RATE_CARD, invoiced=Decimal("99.00"))
    ]
