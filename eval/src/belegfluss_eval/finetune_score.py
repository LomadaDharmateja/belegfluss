"""Score the Kaggle predictions (M7) with the production mapping, checks and metrics.

`finetune/predict.py` writes one answer per validation document; the labels are the targets in
`validation.jsonl` (the same labels, `target.py`). A failed, cut-off or invalid answer counts like
a failed extraction in the evaluation: flagged, and every labelled field wrong.
"""

import json
from datetime import date
from pathlib import Path
from typing import Any

from belegfluss.extraction.schema import ExtractedInvoice, to_invoice_model
from belegfluss.reading import InvoiceModel
from pydantic import ValidationError

from belegfluss_eval.metrics import Scored, compare, differences
from belegfluss_eval.scoring import _flagged

TODAY = date(2026, 12, 7)  # fixed, so the plausibility checks give the same result every time
TEXT_PREFIX = "Text layer of the document (empty for photos and scans):\n"


def _read(prediction: dict[str, Any]) -> InvoiceModel | None:
    if prediction.get("finish_reason") != "stop" or not prediction.get("answer"):
        return None
    try:
        extracted = ExtractedInvoice.model_validate_json(prediction["answer"])
    except ValidationError:
        return None
    return to_invoice_model(extracted) if extracted.is_invoice else None


def score_predictions(predictions: Path, records: Path) -> list[Scored]:
    by_id = {r["id"]: r for r in map(json.loads, records.open(encoding="utf-8"))}
    result = []
    for prediction in map(json.loads, predictions.open(encoding="utf-8")):
        record = by_id[prediction["id"]]
        labels = to_invoice_model(ExtractedInvoice.model_validate(record["target"]))
        model = _read(prediction)
        text = record["text"].removeprefix(TEXT_PREFIX)
        read = model or InvoiceModel()
        result.append(
            Scored(
                doc_id=record["id"],
                group=f"{record['source']}/{record['variant']}",
                fields=compare(labels, read),
                flagged=True if model is None else _flagged(model, text, TODAY),
                cost_usd=0.0,
                seconds=float(prediction.get("seconds", 0.0)),
                differences=differences(labels, read),
            )
        )
    return result
