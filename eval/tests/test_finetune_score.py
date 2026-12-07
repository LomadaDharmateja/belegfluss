import json
from pathlib import Path
from typing import Any

from conftest import answer

from belegfluss_eval.finetune_score import score_predictions
from belegfluss_eval.target import to_target


def _write(folder: Path, records: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> Path:
    (folder / "validation.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf-8"
    )
    path = folder / "predictions-x.jsonl"
    path.write_text("".join(json.dumps(p) + "\n" for p in predictions), encoding="utf-8")
    return path


def _record(doc_id: str) -> dict[str, Any]:
    from belegfluss.extraction.schema import to_invoice_model

    target = to_target(to_invoice_model(answer())).model_dump(mode="json")
    text = "Rechnung RE-2026-0042 USt-IdNr. DE123456789 IBAN DE02 1001 0010 0006 8201 01 1.468,46"
    return {
        "id": doc_id,
        "source": "synthetic",
        "variant": "original",
        "layout": "letter-de",
        "text": "Text layer of the document (empty for photos and scans):\n" + text,
        "target": target,
    }


def test_a_right_answer_a_wrong_one_and_a_failure_are_scored_like_the_eval(tmp_path: Path) -> None:
    right = answer().model_dump_json()
    wrong = answer(gross_total="1468.47").model_dump_json()
    path = _write(
        tmp_path,
        [_record("a"), _record("b"), _record("c")],
        [
            {"id": "a", "answer": right, "finish_reason": "stop", "seconds": 2.0},
            {"id": "b", "answer": wrong, "finish_reason": "stop", "seconds": 3.0},
            {"id": "c", "error": "APITimeoutError", "seconds": 300.0},
        ],
    )
    scored = score_predictions(path, tmp_path / "validation.jsonl")
    assert [s.correct for s in scored] == [True, False, False]
    assert scored[1].fields["gross"] is False
    assert scored[2].flagged  # a failure goes to review


def test_an_answer_cut_off_by_the_token_limit_counts_as_a_failure(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        [_record("a")],
        [
            {
                "id": "a",
                "answer": answer().model_dump_json(),
                "finish_reason": "length",
                "seconds": 9,
            }
        ],
    )
    (scored,) = score_predictions(path, tmp_path / "validation.jsonl")
    assert not scored.correct and scored.flagged
