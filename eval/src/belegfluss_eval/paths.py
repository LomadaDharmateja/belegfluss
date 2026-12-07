"""Where things are. Rendered files live in git-ignored testdata/external/ (ADR-0008, ADR-0018)."""

from pathlib import Path

EVAL = Path(__file__).resolve().parents[2]  # eval/
REPO = EVAL.parent
EXTERNAL = REPO / "testdata" / "external"

MANIFEST = EVAL / "dataset" / "manifest.json"
RECORDINGS = EVAL / "recordings"
REPORTS = EVAL / "reports"
TEMPLATES = EVAL / "templates"

DATASET_NAME = "eval-dataset-v1"
DATASET_FILES = EXTERNAL / DATASET_NAME  # files referenced by the manifest, relative to this folder
SUITE = EXTERNAL / "xrechnung-testsuite-2026-08-31"
VISUALISATION = EXTERNAL / "visualization-2026-10-13"

# Unseen layouts (M7): two templates that are in neither the labelled set nor the training data.
UNSEEN_NAME = "eval-unseen-v1"
UNSEEN_MANIFEST = EVAL / "dataset" / "unseen.json"
UNSEEN_FILES = EXTERNAL / UNSEEN_NAME


def dataset_for(split: str) -> tuple[Path, Path]:
    """The manifest and the files folder of a split."""
    return (UNSEEN_MANIFEST, UNSEEN_FILES) if split == "unseen" else (MANIFEST, DATASET_FILES)
