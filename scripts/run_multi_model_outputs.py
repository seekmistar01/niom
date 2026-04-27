import argparse
import json
from pathlib import Path

from niome_subnet.genomics.model import Task
from niome_subnet.genomics.multi_model_miner import model_results_to_json, run_selected_models


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run selected miner models on one task and emit separate VCF outputs."
    )
    parser.add_argument(
        "--task-json",
        required=True,
        help="Path to task JSON file in niome Task schema.",
    )
    parser.add_argument(
        "--output-dir",
        default="model_outputs",
        help="Directory where per-model VCF files will be written.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    task_path = Path(args.task_json)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    task_data = json.loads(task_path.read_text(encoding="utf-8"))
    task = Task(**task_data)

    results = run_selected_models(task)
    for model_name, result in results.items():
        target_file = out_dir / f"{model_name}.vcf"
        target_file.write_text(result.vcf_content, encoding="utf-8")

    summary_path = out_dir / "summary.json"
    summary_path.write_text(model_results_to_json(results), encoding="utf-8")
    print(f"Wrote {len(results)} model VCF outputs to {out_dir.resolve()}")
    print(f"Summary written to {summary_path.resolve()}")


if __name__ == "__main__":
    main()
