"""The answer a model should give for a labelled document: the labels in the extraction schema.

Used as the training target for the fine-tuned model (M7, ADR-0033). It follows the instructions
the model gets (`belegfluss.extraction.prompt`): amounts with a dot and no thousands separators,
dates as YYYY-MM-DD, rates in percent, and nothing calculated. So the amount due is only given when
it differs from the total; without it, `to_invoice_model` derives it, as for every answer.
"""

from datetime import date
from decimal import Decimal

from belegfluss.extraction.schema import (
    ExtractedInvoice,
    ExtractedLine,
    ExtractedParty,
    ExtractedVat,
)
from belegfluss.reading import InvoiceModel
from belegfluss.reading.model import Party

CENT = Decimal("0.01")


def _amount(value: Decimal | None) -> str | None:
    """Money as printed: two decimals, more only if the document has more (unit prices)."""
    if value is None:
        return None
    return f"{value.quantize(CENT) if value == value.quantize(CENT) else value.normalize():f}"


def _number(value: Decimal | None) -> str | None:
    """Rates and quantities without trailing zeros: 19, 7.5, 2."""
    return None if value is None else f"{value.normalize():f}"


def _date(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


def _party(party: Party) -> ExtractedParty:
    return ExtractedParty(
        name=party.name,
        street=party.address.line1,
        post_code=party.address.post_code,
        city=party.address.city,
        country_code=party.address.country_code,
        vat_id=party.vat_id,
        tax_number=party.tax_number,
    )


def to_target(labels: InvoiceModel) -> ExtractedInvoice:
    totals = labels.totals
    return ExtractedInvoice(
        is_invoice=True,
        number=labels.number,
        issue_date=_date(labels.issue_date),
        due_date=_date(labels.due_date),
        delivery_date=_date(labels.delivery_date),
        currency=labels.currency,
        seller=_party(labels.seller),
        buyer=_party(labels.buyer),
        iban=labels.ibans[0] if labels.ibans else None,
        lines=[
            ExtractedLine(
                description=line.name,
                quantity=_number(line.quantity),
                unit_price=_amount(line.unit_price),
                net_amount=_amount(line.net_amount),
                vat_rate=_number(line.vat_rate),
            )
            for line in labels.lines
        ],
        vat_breakdown=[
            ExtractedVat(
                rate=_number(vat.rate),
                taxable_amount=_amount(vat.taxable_amount),
                tax_amount=_amount(vat.tax_amount),
            )
            for vat in labels.vat_breakdown
        ],
        net_total=_amount(totals.net),
        vat_total=_amount(totals.vat),
        gross_total=_amount(totals.gross),
        amount_due=None if totals.due == totals.gross else _amount(totals.due),
    )
