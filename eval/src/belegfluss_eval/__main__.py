"""Command line: `python -m belegfluss_eval <command>` (run in `eval/`)."""

import argparse
import sys

from belegfluss_eval import gate, manifest
from belegfluss_eval.paths import EVAL as ROOT
from belegfluss_eval.paths import MANIFEST


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="belegfluss_eval")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("gate", help="replay the baseline with the current code (CI)")
    baseline = commands.add_parser("baseline", help="make a run the new baseline")
    baseline.add_argument("run", help="folder name in recordings/")
    commands.add_parser(
        "build-dataset", help="render the labelled set and package it (Docker, Chromium)"
    )
    commands.add_parser("fetch", help="download the released dataset and check every file")
    commands.add_parser(
        "build-training", help="render the fine-tuning data (M7; Docker, Chromium; no test files)"
    )
    commands.add_parser("build-unseen", help="render the unseen-layout set and package it (M7)")
    tuned = commands.add_parser("finetune-score", help="score Kaggle predictions (M7)")
    tuned.add_argument("predictions", nargs="+", help="predictions-<name>.jsonl files")
    tuned.add_argument("--records", required=True, help="validation.jsonl of finetune-v1")
    live = commands.add_parser("run", help="live evaluation (costs money): records the answers")
    live.add_argument("--split", choices=["dev", "test", "unseen"], required=True)
    live.add_argument("--extractor", choices=["azure", "di", "open"], default="azure")
    live.add_argument("--model", help="open: the served model name")
    live.add_argument("--weights", help="open: the weights as <repo>@<revision>")
    live.add_argument("--max-usd", type=float, default=2.0)
    live.add_argument("--reasoning-effort", choices=["low", "medium", "high"])
    live.add_argument("--image-only", action="store_true", help="ablation: no text layer sent")
    report = commands.add_parser("report", help="write a report for one or more runs")
    report.add_argument("name")
    report.add_argument("runs", nargs="+", help="run folders; the first is the main run")
    args = parser.parse_args(argv)

    if args.command == "gate":
        problems = gate.check(ROOT)
        for problem in problems:
            print(f"FAIL {problem}")
        print("gate passed" if not problems else f"gate failed ({len(problems)} problems)")
        return 1 if problems else 0
    if args.command == "baseline":
        result = gate.make_baseline(ROOT, args.run)
        (ROOT / "baseline.json").write_text(
            result.model_dump_json(indent=1) + "\n", encoding="utf-8", newline="\n"
        )
        print(f"baseline set to {args.run}")
        return 0
    if args.command == "build-dataset":
        from belegfluss_eval.dataset import build

        data = build.build()
        archive = build.package()
        counts: dict[str, int] = {}
        for doc in data.documents:
            key = f"{doc.split} {doc.source}/{doc.variant}"
            counts[key] = counts.get(key, 0) + 1
        for key, value in sorted(counts.items()):
            print(f"{key:<28}{value:>4}")
        print(f"documents {len(data.documents)}, dataset version {manifest.version(MANIFEST)[:12]}")
        print(f"{archive.name}: {build._sha256(archive)}")
        return 0
    if args.command == "build-training":
        from belegfluss_eval.dataset import training

        for key, value in training.build().items():
            print(f"{key:<32}{value:>5}")
        print(f"written to {training.FILES}")
        return 0
    if args.command == "finetune-score":
        from pathlib import Path

        from belegfluss_eval.finetune_score import score_predictions
        from belegfluss_eval.metrics import FIELDS, by_group, summarise

        for name in args.predictions:
            scored = score_predictions(Path(name), Path(args.records))
            total = summarise(scored)
            low, high = total.document_interval
            print(f"\n{Path(name).name}: {total.documents} documents")
            print(
                f"  document accuracy {total.document_accuracy:.1%} (95 % CI {low:.1%} to "
                f"{high:.1%}); seconds p50 {total.seconds_p50:.1f}, p95 {total.seconds_p95:.1f}"
            )
            print("  " + ", ".join(f"{f} {total.field_accuracy[f]:.0%}" for f in FIELDS))
            for group, summary in sorted(by_group(scored).items()):
                print(f"  {group:<24}{summary.documents:>4}  {summary.document_accuracy:.1%}")
        return 0
    if args.command == "build-unseen":
        from belegfluss_eval.dataset import unseen

        data = unseen.build_unseen()
        looks: dict[str, int] = {}
        for doc in data.documents:
            looks[f"{doc.layout}/{doc.variant}"] = looks.get(f"{doc.layout}/{doc.variant}", 0) + 1
        for key, value in sorted(looks.items()):
            print(f"{key:<28}{value:>4}")
        print(f"documents {len(data.documents)}, zip sha256 {unseen.package()}")
        return 0
    if args.command == "fetch":
        from belegfluss_eval.dataset import build

        problems = build.fetch()
        for problem in problems:
            print(f"FAIL {problem}")
        print("dataset ok" if not problems else f"{len(problems)} problems")
        return 1 if problems else 0
    if args.command == "run":
        from belegfluss_eval import runner

        folder = runner.run(
            args.split,
            args.extractor,
            args.max_usd,
            args.reasoning_effort,
            args.image_only,
            args.model,
            args.weights,
        )
        print(f"recorded: {folder.name}")
        return 0
    if args.command == "report":
        from belegfluss_eval import report as report_module

        print(f"written: {report_module.write(args.runs, args.name)}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
