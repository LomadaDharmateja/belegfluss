"""The unseen-layout set (M7, ADR-0033): invoices printed in two looks that no model was tuned on.

The labelled set's eight looks are all in the fine-tuning data, so its test split measures a model
on layouts it has seen. This set measures what matters for real users: a layout never seen before.

- Two new templates (`shop-de`, `agency-en`) print the generator's German and English cases.
- Its own seed; no invoice equals a labelled or a training one (tests).
- No receipts (their look is not new) and no documents over the page limit.
- About a quarter of the single-page documents also as a phone photo or an image-only scan.
- Like the labelled set: a committed manifest (`eval/dataset/unseen.json`) and a release asset.
"""

import hashlib
import random
import shutil
import zipfile

from belegfluss_eval import manifest
from belegfluss_eval.dataset import build, synthetic, variants
from belegfluss_eval.paths import EXTERNAL, UNSEEN_FILES, UNSEEN_MANIFEST, UNSEEN_NAME

SEED = 20281207
COUNT = 48  # before leaving out receipts and long documents
LOOKS = {"letter-de": "shop-de", "handwerk-de": "shop-de", "freelancer-en": "agency-en"}
VARIANTS = 12
GENERATOR = "eval-unseen-v1 (built 2026-12-07)"


def invoices() -> list[synthetic.Synthetic]:
    generated = synthetic.generate(COUNT, seed=SEED, prefix="unseen", looks=LOOKS)
    return [d for d in generated if not d.receipt and d.case != "long"]


def build_unseen() -> manifest.Manifest:
    if UNSEEN_FILES.exists():
        shutil.rmtree(UNSEEN_FILES)
    items = invoices()
    pdfs = synthetic.render(items, UNSEEN_FILES / "synthetic")

    def entry(
        item: synthetic.Synthetic, file: str, variant: str, media_type: str
    ) -> manifest.Document:
        path = UNSEEN_FILES / file
        return manifest.Document(
            id=item.doc_id if variant == "original" else f"{item.doc_id}-{variant}",
            source="synthetic",
            origin=f"{item.template}/{item.case}",
            layout=item.template,
            variant="original"
            if variant == "original"
            else ("photo" if variant == "photo" else "scan"),
            split="unseen",
            media_type=media_type,
            file=file,
            pages=build._pages(path),
            sha256=build._sha256(path),
            labels=item.labels,
        )

    documents = [
        entry(i, f"synthetic/{i.doc_id}.pdf", "original", "application/pdf") for i in items
    ]
    rng = random.Random(SEED)  # noqa: S311 (test data, not security)
    single_page = [i for i in items if build._pages(pdfs[i.doc_id]) == 1]
    (UNSEEN_FILES / "variants").mkdir(parents=True, exist_ok=True)
    for index, item in enumerate(rng.sample(single_page, VARIANTS)):
        seed = SEED + int(hashlib.sha256(item.doc_id.encode()).hexdigest()[:8], 16)
        pdf = pdfs[item.doc_id].read_bytes()
        if index % 2 == 0:
            file = f"variants/{item.doc_id}-photo.jpg"
            (UNSEEN_FILES / file).write_bytes(variants.photo(pdf, seed))
            documents.append(entry(item, file, "photo", "image/jpeg"))
        else:
            file = f"variants/{item.doc_id}-scan.pdf"
            (UNSEEN_FILES / file).write_bytes(variants.scan(pdf, seed))
            documents.append(entry(item, file, "scan", "application/pdf"))
    data = manifest.Manifest(name=UNSEEN_NAME, generator=GENERATOR, documents=documents)
    manifest.save(data, UNSEEN_MANIFEST)
    return data


def package() -> str:
    """ZIP of the files in a fixed order with a fixed date; returns its SHA-256."""
    target = EXTERNAL / f"{UNSEEN_NAME}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(UNSEEN_FILES.rglob("*")):
            if path.is_file():
                info = zipfile.ZipInfo(path.relative_to(UNSEEN_FILES).as_posix(), build.ZIP_DATE)
                archive.writestr(info, path.read_bytes(), zipfile.ZIP_DEFLATED)
    return build._sha256(target)
