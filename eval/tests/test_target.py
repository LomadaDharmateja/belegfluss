from datetime import date
from decimal import Decimal

from belegfluss.extraction.schema import ExtractedInvoice, to_invoice_model
from belegfluss.reading import InvoiceModel
from belegfluss.reading.model import Line, Party, Totals, VatBreakdown

from belegfluss_eval import manifest
from belegfluss_eval.metrics import FIELDS, compare
from belegfluss_eval.paths import MANIFEST
from belegfluss_eval.target import to_target


def test_the_target_reads_back_as_the_label_for_every_labelled_document() -> None:
    """Trained on these answers, a perfect model scores 100 % with the production mapping."""
    for doc in manifest.load(MANIFEST).documents:
        target = ExtractedInvoice.model_validate_json(to_target(doc.labels).model_dump_json())
        fields = compare(doc.labels, to_invoice_model(target))
        assert all(fields.values()), (doc.id, [name for name in FIELDS if not fields[name]])


def test_amounts_and_dates_are_written_as_the_instructions_ask() -> None:
    labels = InvoiceModel(
        number="RE-1",
        issue_date=date(2026, 11, 18),
        currency="EUR",
        seller=Party(name="Malerbetrieb Groß"),
        totals=Totals(net=Decimal("1000"), vat=Decimal("190.00"), gross=Decimal("1190.00")),
        vat_breakdown=[VatBreakdown(rate=Decimal("19.00"), tax_amount=Decimal("190.00"))],
        lines=[Line(name="Streichen", quantity=Decimal("2"), net_amount=Decimal("1000.00"))],
    )
    target = to_target(labels)
    assert target.issue_date == "2026-11-18"
    assert target.net_total == "1000.00"
    assert target.vat_breakdown[0].rate == "19"
    assert target.lines[0].quantity == "2"
    assert target.is_invoice


def test_the_amount_due_is_only_given_when_it_differs_from_the_total() -> None:
    """The model never calculates: without a separate amount due, code derives it from the total."""
    paid_in_full = InvoiceModel(totals=Totals(gross=Decimal("119.00"), due=Decimal("119.00")))
    partly_paid = InvoiceModel(totals=Totals(gross=Decimal("119.00"), due=Decimal("19.00")))
    assert to_target(paid_in_full).amount_due is None
    assert to_target(partly_paid).amount_due == "19.00"
