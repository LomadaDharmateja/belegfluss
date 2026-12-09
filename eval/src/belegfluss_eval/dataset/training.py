"""Fine-tuning data (M7, ADR-0033): new documents in the known looks, never from the test split.

- **Official:** the KoSIT files of the dev split, each rendered in all four looks. Test files never.
- **Synthetic:** new invoices from their own seed in the four templates, none equal to a labelled
  one.
- **Variants:** a phone photo or an image-only scan of page 1 for a share of the documents.
- **What the model sees:** the inputs come from `belegfluss.extraction.prepare` and `prompt`,
  exactly as in production. The model sees at most `ai_max_pages` pages, so a longer document
  keeps only the lines printed on those pages, and is left out if its total is not on them (a
  model must not learn to produce what it cannot see).
- **Validation:** a share of whole groups (an official file with all its renderings, or a synthetic
  invoice with its variant), never split by page.

Output in `testdata/external/finetune-v1/`: `train.jsonl`, `validation.jsonl`, `images/`, plus the
exact `instructions.txt` and `schema.json` the API sends. Each line: the prompt text, the image
files in order, and the target answer.
"""

import hashlib
import json
import random
import shutil
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from belegfluss.checks import amounts_in_text, normalise_text
from belegfluss.extraction import open_model, prompt
from belegfluss.extraction.prepare import Prepared, prepare
from belegfluss.reading import InvoiceModel
from belegfluss.reading.classify import pdf_text

from belegfluss_eval import manifest
from belegfluss_eval.dataset import official, synthetic, variants
from belegfluss_eval.paths import EXTERNAL, MANIFEST
from belegfluss_eval.target import to_target

NAME = "finetune-v1"
FILES = EXTERNAL / NAME
SYNTHETIC_SEED = 20271207  # the labelled set's invoices use 20261125 + index (0..79)
SYNTHETIC_COUNT = 800
VARIANT_SHARE = 0.25
VALIDATION_SHARE = 0.15
SPLIT_SEED = 20261207
MAX_PAGES = 3  # the API's `ai_max_pages`


def official_origins(data: manifest.Manifest) -> tuple[set[str], set[str]]:
    """Suite file names of the dev and the test split."""
    dev = {d.origin for d in data.documents if d.source == "official" and d.split == "dev"}
    test = {d.origin for d in data.documents if d.source == "official" and d.split == "test"}
    return dev, test


def _identity(labels: InvoiceModel) -> tuple[object, ...]:
    return (labels.number, labels.issue_date, labels.totals.gross, labels.seller.name)


def repeats(
    generated_labels: Sequence[InvoiceModel], labelled: Sequence[manifest.Document]
) -> list[int]:
    """Generated invoices equal to a labelled one (number, date, total and seller)."""
    known = {_identity(d.labels) for d in labelled}
    return [i for i, labels in enumerate(generated_labels) if _identity(labels) in known]


def validation_groups(groups: Sequence[str], share: float = VALIDATION_SHARE) -> set[str]:
    unique = sorted(set(groups))
    rng = random.Random(SPLIT_SEED)  # noqa: S311 (data split, not security)
    return set(rng.sample(unique, round(len(unique) * share)))


def visible_lines(labels: InvoiceModel, visible_text: str) -> InvoiceModel:
    """Only the lines whose name is printed in the visible text (each occurrence once)."""
    text = normalise_text(visible_text)
    left = Counter[str]()
    kept = []
    for line in labels.lines:
        name = normalise_text(line.name or "")
        if name and text.count(name) > left[name]:
            left[name] += 1
            kept.append(line)
    return labels.model_copy(update={"lines": kept})


def total_visible(labels: InvoiceModel, visible_text: str) -> bool:
    gross = labels.totals.gross
    return gross is not None and gross in amounts_in_text(visible_text)


def _image_name(doc_id: str, index: int, media_type: str) -> str:
    return f"images/{doc_id}-{index + 1}.{'png' if media_type == 'image/png' else 'jpg'}"


def record(
    doc_id: str,
    group: str,
    source: str,
    layout: str,
    variant: str,
    prepared: Prepared,
    labels: InvoiceModel,
) -> dict[str, Any]:
    """One training example: what the model gets (as in production) and what it should answer."""
    return {
        "id": doc_id,
        "group": group,
        "source": source,
        "layout": layout,
        "variant": variant,
        "images": [_image_name(doc_id, i, mt) for i, (mt, _) in enumerate(prepared.images)],
        "text": prompt.text_part(prepared),
        "target": to_target(labels).model_dump(mode="json"),
    }


@dataclass(frozen=True)
class _Rendered:
    doc_id: str
    group: str
    source: str
    layout: str
    labels: InvoiceModel
    pdf: Path


def _rendered() -> list[_Rendered]:
    data = manifest.load(MANIFEST)
    dev, test = official_origins(data)
    if dev & test:
        raise RuntimeError("an official file is in both splits")
    work = EXTERNAL / "finetune-build"
    items = official.prepare_every_look(dev)
    pdfs = official.render(items, work / "official")
    result = [
        _Rendered(o.doc_id, o.origin, "official", o.layout, o.labels, pdfs[o.doc_id]) for o in items
    ]
    generated = synthetic.generate(SYNTHETIC_COUNT, seed=SYNTHETIC_SEED, prefix="train-synthetic")
    if repeats([d.labels for d in generated], data.documents):
        raise RuntimeError("a generated invoice repeats a labelled one")
    rendered = synthetic.render(generated, work / "synthetic")
    result += [
        _Rendered(d.doc_id, d.doc_id, "synthetic", d.template, d.labels, rendered[d.doc_id])
        for d in generated
    ]
    return result


def _examples(rendered: list[_Rendered]) -> Iterator[tuple[dict[str, Any], Prepared]]:
    """Originals within the page limit, plus a photo or scan of page 1 for a share of them."""
    rng = random.Random(SPLIT_SEED)  # noqa: S311 (data choice, not security)
    for item in rendered:
        pdf = item.pdf.read_bytes()
        prepared = prepare(pdf, "application/pdf", MAX_PAGES)
        labels = item.labels
        if prepared.pages > MAX_PAGES:
            if not total_visible(labels, prepared.text):
                continue
            labels = visible_lines(labels, prepared.text)
        yield (
            record(item.doc_id, item.group, item.source, item.layout, "original", prepared, labels),
            prepared,
        )
        if rng.random() >= VARIANT_SHARE:
            continue
        page_one = visible_lines(labels, pdf_text(pdf, 1))
        if not total_visible(page_one, pdf_text(pdf, 1)):
            continue  # the photo shows page 1 only
        seed = SPLIT_SEED + int(hashlib.sha256(item.doc_id.encode()).hexdigest()[:8], 16)
        if rng.random() < 0.5:
            variant, media_type, data = "photo", "image/jpeg", variants.photo(pdf, seed)
        else:
            variant, media_type, data = "scan", "application/pdf", variants.scan(pdf, seed)
        shown = prepare(data, media_type, MAX_PAGES)
        doc_id = f"{item.doc_id}-{variant}"
        yield record(doc_id, item.group, item.source, item.layout, variant, shown, page_one), shown


def build() -> dict[str, int]:
    """Render, prepare and write the fine-tuning data. Returns the counts per file."""
    if FILES.exists():
        shutil.rmtree(FILES)
    (FILES / "images").mkdir(parents=True)
    rendered = _rendered()
    held_out = validation_groups([item.group for item in rendered])
    counts = Counter[str]()
    with (
        (FILES / "train.jsonl").open("w", encoding="utf-8", newline="\n") as train,
        (FILES / "validation.jsonl").open("w", encoding="utf-8", newline="\n") as validation,
    ):
        for example, prepared in _examples(rendered):
            for name, (_, data) in zip(example["images"], prepared.images, strict=True):
                (FILES / name).write_bytes(data)
            split = "validation" if example["group"] in held_out else "train"
            (validation if split == "validation" else train).write(json.dumps(example) + "\n")
            counts[split] += 1
            counts[f"{split}/{example['source']}/{example['variant']}"] += 1
    write_prompt_files()
    return dict(sorted(counts.items()))


def write_prompt_files() -> None:
    """The system prompt and the strict JSON schema, exactly as the API sends them."""
    (FILES / "instructions.txt").write_text(prompt.INSTRUCTIONS, encoding="utf-8", newline="\n")
    schema = json.dumps(open_model.SCHEMA, indent=1)
    (FILES / "schema.json").write_text(schema + "\n", encoding="utf-8", newline="\n")
