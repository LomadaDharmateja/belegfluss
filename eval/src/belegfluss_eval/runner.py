"""A live evaluation run: read every document of a split, record the answers (ADR-0018).

Costs money (Azure OpenAI, or the open model's GPU time) or free quota (Document Intelligence F0).
The run stops once the estimated spend reaches `max_usd`; it may go over by one document's cost.

The open model (M7) needs `BELEGFLUSS_OPEN_MODEL_ENDPOINT` and `BELEGFLUSS_OPEN_MODEL_API_KEY`, and
`weights` ("<repo>@<revision>"), which goes into the fingerprint. Wake the server first: a cold
start takes minutes (docs/runbooks/open-model.md).
"""

import os
from datetime import UTC, date, datetime
from pathlib import Path

from belegfluss.extraction import azure_openai, open_model
from belegfluss.extraction.prepare import prepare
from belegfluss.settings import Settings

from belegfluss_eval import manifest, recording
from belegfluss_eval.extractors import AzureOpenAI, DocumentIntelligence, OpenModel
from belegfluss_eval.manifest import Split
from belegfluss_eval.paths import RECORDINGS, dataset_for
from belegfluss_eval.scoring import cost_usd


def _default(name: str) -> str:
    return str(Settings.model_fields[name].default)


def run_name(
    day: date, extractor: str, split: str, options: dict[str, str], fingerprint: str | None
) -> str:
    """The run's folder name. The weights stay in the header only: their "/" would nest folders,
    and the fingerprint already covers them."""
    shown = [value for key, value in options.items() if key != "weights"]
    parts = [day.isoformat(), extractor, split, *shown]
    return "-".join(parts + ([f"p{fingerprint[:8]}"] if fingerprint else []))


def run(
    split: Split,
    extractor: str,
    max_usd: float,
    reasoning_effort: str | None = None,
    image_only: bool = False,
    model: str | None = None,
    weights: str | None = None,
) -> Path:
    manifest_path, files = dataset_for(split)
    data = manifest.load(manifest_path)
    documents = data.split(split)
    deployment = _default("openai_deployment")
    effort = reasoning_effort or _default("ai_reasoning_effort")
    max_pages = int(_default("ai_max_pages"))

    options: dict[str, str] = {}
    if effort != _default("ai_reasoning_effort"):
        options["reasoning_effort"] = effort
    if image_only:
        options["input"] = "image-only"
    fingerprint = None
    if extractor == "azure":
        fingerprint = azure_openai.prompt_fingerprint(deployment, effort, max_pages)
    if extractor == "open":
        if not (model and weights):
            raise ValueError("the open model needs --model and --weights")
        deployment, options["weights"] = model, weights
        fingerprint = open_model.prompt_fingerprint(weights, max_pages)
    run_id = recording.free_run_id(
        RECORDINGS, run_name(date.today(), extractor, split, options, fingerprint)
    )

    header = recording.RunHeader(
        run_id=run_id,
        extractor="di" if extractor == "di" else "open" if extractor == "open" else "azure",
        model="",
        deployment=None if extractor == "di" else deployment,
        reasoning_effort=effort if extractor == "azure" else None,
        prompt_fingerprint=fingerprint,
        options=options,
        dataset_version=manifest.version(manifest_path),
        split=split,
        started=datetime.now(UTC),
        today=date.today(),
    )
    ai: AzureOpenAI
    if extractor == "di":
        di = DocumentIntelligence(os.environ["BELEGFLUSS_DI_ENDPOINT"])
    elif extractor == "open":
        ai = OpenModel(
            os.environ["BELEGFLUSS_OPEN_MODEL_ENDPOINT"],
            deployment,
            os.environ["BELEGFLUSS_OPEN_MODEL_API_KEY"],
        )
    else:
        ai = AzureOpenAI(os.environ["BELEGFLUSS_OPENAI_ENDPOINT"], deployment, effort, image_only)

    recordings = []
    spent = 0.0
    for number, doc in enumerate(documents, start=1):
        content = (files / doc.file).read_bytes()
        prepared = prepare(content, doc.media_type, max_pages)
        if extractor == "di":
            result = di.read(doc.id, content, prepared.text)
        else:
            result = ai.read(doc.id, prepared)
        recordings.append(result)
        spent += cost_usd(header, result, doc.pages)
        status = result.error or "ok"
        progress = f"{number:>4}/{len(documents)} {doc.id:<28} {status:<12}"
        print(f"{progress} {result.seconds:>5.1f}s ${spent:.3f}")
        if spent >= max_usd:
            print(f"cost cap of ${max_usd:.2f} reached: stopped after {number} documents")
            break

    header.model = di.model if extractor == "di" else ai.model
    folder = RECORDINGS / run_id
    recording.write(folder, header, recordings)
    return folder
