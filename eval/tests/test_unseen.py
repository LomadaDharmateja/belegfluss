from belegfluss_eval import manifest
from belegfluss_eval.dataset import synthetic, training, unseen
from belegfluss_eval.paths import MANIFEST


def test_the_unseen_set_uses_only_the_two_new_looks() -> None:
    invoices = unseen.invoices()
    assert {d.template for d in invoices} == set(unseen.LOOKS.values())
    labelled_layouts = {d.layout for d in manifest.load(MANIFEST).documents}
    assert not labelled_layouts & set(unseen.LOOKS.values())


def test_the_unseen_set_has_no_receipts_and_nothing_over_the_page_limit() -> None:
    cases = {d.case for d in unseen.invoices()}
    assert "long" not in cases
    assert all(not d.receipt for d in unseen.invoices())


def test_no_unseen_invoice_repeats_a_labelled_or_a_training_invoice() -> None:
    labels = [d.labels for d in unseen.invoices()]
    assert training.repeats(labels, manifest.load(MANIFEST).documents) == []
    trained = synthetic.generate(
        training.SYNTHETIC_COUNT, seed=training.SYNTHETIC_SEED, prefix="train-synthetic"
    )
    known = {(d.labels.number, d.labels.totals.gross) for d in trained}
    assert not [x for x in labels if (x.number, x.totals.gross) in known]
