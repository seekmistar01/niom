import argparse
import shlex
import subprocess
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run model output generation and validator-style benchmark in one command."
    )
    parser.add_argument("--task-json", default="scripts/task_template.json", help="Path to task JSON.")
    parser.add_argument("--output-dir", default="model_outputs", help="Directory for generated VCF files.")
    parser.add_argument("--truth-vcf", required=True, help="Path to ground truth VCF.")
    parser.add_argument("--reference-fa", required=True, help="Path to reference fasta.")
    parser.add_argument("--read1", required=True, help="Path to read1 FASTQ.")
    parser.add_argument("--read2", required=True, help="Path to read2 FASTQ.")
    parser.add_argument("--csv-out", default="benchmark_results.csv", help="Path to benchmark CSV output.")
    return parser.parse_args()


def run_command(command: list[str]) -> None:
    print(f"[RUN] {' '.join(shlex.quote(part) for part in command)}")
    completed = subprocess.run(command, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"Command failed with exit code {completed.returncode}")


def main() -> None:
    args = parse_args()
    root = Path(__file__).resolve().parent.parent

    generate_cmd = [
        sys.executable,
        str(root / "scripts" / "run_multi_model_outputs.py"),
        "--task-json",
        args.task_json,
        "--output-dir",
        args.output_dir,
    ]

    benchmark_cmd = [
        sys.executable,
        str(root / "scripts" / "benchmark_model_outputs.py"),
        "--vcf-dir",
        args.output_dir,
        "--truth-vcf",
        args.truth_vcf,
        "--reference-fa",
        args.reference_fa,
        "--read1",
        args.read1,
        "--read2",
        args.read2,
        "--csv-out",
        args.csv_out,
    ]

    run_command(generate_cmd)
    run_command(benchmark_cmd)
    print("Pipeline completed successfully.")


if __name__ == "__main__":
    main()
