from decimal import Decimal

from belegfluss.extraction import prompt
from belegfluss.extraction.prepare import Prepared
from belegfluss.reading import InvoiceModel
from belegfluss.reading.model import Line, Party, Totals

from belegfluss_eval import manifest
from belegfluss_eval.dataset import synthetic, training
from belegfluss_eval.paths import MANIFEST


def test_training_uses_only_official_files_of_the_dev_split() -> None:
    data = manifest.load(MANIFEST)
    dev, test = training.official_origins(data)
    assert len(dev) == 38 and len(test) == 48
    assert not dev & test


def test_new_synthetic_invoices_never_repeat_a_labelled_one() -> None:
    labelled = manifest.load(MANIFEST).documents
    generated = synthetic.generate(200, seed=training.SYNTHETIC_SEED, prefix="train-synthetic")
    assert training.repeats(generated_labels=[d.labels for d in generated], labelled=labelled) == []


def test_a_repeated_invoice_is_found() -> None:
    labelled = manifest.load(MANIFEST).documents
    assert training.repeats(generated_labels=[labelled[0].labels], labelled=labelled) == [0]


def test_validation_takes_whole_groups_and_is_repeatable() -> None:
    groups = [f"g{n}" for n in range(100)] * 3  # e.g. one official file in three renderings
    first = training.validation_groups(groups, share=0.15)
    assert first == training.validation_groups(groups, share=0.15)
    assert len(first) == 15


def test_only_lines_on_the_visible_pages_stay_in_the_target() -> None:
    labels = InvoiceModel(
        lines=[Line(name="Anfahrt"), Line(name="Material"), Line(name="Material"), Line(name="X9")],
    )
    visible = "Pos 1 Anfahrt 30,00\nPos 2 Material 12,00"
    kept = training.visible_lines(labels, visible)
    assert [line.name for line in kept.lines] == ["Anfahrt", "Material"]


def test_a_document_whose_total_is_not_visible_is_left_out() -> None:
    labels = InvoiceModel(seller=Party(name="A"), totals=Totals(gross=Decimal("1234.56")))
    assert training.total_visible(labels, "Gesamt 1.234,56 EUR")
    assert training.total_visible(labels, "Total 1,234.56")
    assert not training.total_visible(labels, "Seite 1 von 9")


def test_a_record_holds_exactly_the_production_prompt() -> None:
    prepared = Prepared(images=[("image/png", b"png")], text="Rechnung 42", pages=1)
    labels = InvoiceModel(number="42", totals=Totals(gross=Decimal("10.00")))
    record = training.record(
        "train-x", "g1", "synthetic", "letter-de", "original", prepared, labels
    )
    assert record["text"] == prompt.text_part(prepared)
    assert record["images"] == ["images/train-x-1.png"]
    assert record["target"]["number"] == "42"
