import argparse
import ast
import time
from pathlib import Path
from typing import Optional


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Watch miner logs and report received validator tasks with per-model output summaries."
    )
    parser.add_argument("--log-file", required=True, help="Path to miner log file.")
    parser.add_argument("--follow", action="store_true", help="Continuously follow the log for new entries.")
    parser.add_argument(
        "--sleep-seconds",
        type=float,
        default=1.0,
        help="Polling interval used with --follow.",
    )
    return parser.parse_args()


def _extract_payload(line: str, marker: str) -> Optional[dict]:
    if marker not in line:
        return None
    payload_str = line.split(marker, 1)[1].strip()
    try:
        return ast.literal_eval(payload_str)
    except (ValueError, SyntaxError):
        return None


def _print_task(task_payload: dict) -> None:
    task_id = task_payload.get("task_id", "unknown")
    expected = task_payload.get("expected_variant_count", "unknown")
    gene = task_payload.get("genome_context", {}).get("gene", "unknown")
    chromosome = task_payload.get("genome_context", {}).get("chromosome", "unknown")
    print(
        f"[TASK RECEIVED] task_id={task_id} expected_variants={expected} gene={gene} chromosome={chromosome}"
    )


def _print_model_outputs(outputs_payload: dict) -> None:
    print("[MODEL OUTPUTS]")
    for model_name, values in outputs_payload.items():
        confidence = values.get("confidence")
        elapsed_time = values.get("elapsed_time")
        variant_count = values.get("variant_count")
        print(
            f"  - {model_name}: confidence={confidence:.6f} elapsed={elapsed_time:.4f}s variants={variant_count}"
        )


def process_lines(lines: list[str]) -> None:
    for line in lines:
        task_payload = _extract_payload(line, "Processing genomics task:")
        if task_payload:
            _print_task(task_payload)
            continue

        model_payload = _extract_payload(line, "Per-model outputs:")
        if model_payload:
            _print_model_outputs(model_payload)


def tail_log(log_path: Path, follow: bool, sleep_seconds: float) -> None:
    with log_path.open("r", encoding="utf-8", errors="ignore") as handle:
        if not follow:
            process_lines(handle.readlines())
            return

        handle.seek(0, 2)
        while True:
            where = handle.tell()
            line = handle.readline()
            if not line:
                time.sleep(sleep_seconds)
                handle.seek(where)
                continue
            process_lines([line])


def main() -> None:
    args = parse_args()
    log_path = Path(args.log_file)
    if not log_path.exists():
        raise FileNotFoundError(f"Log file not found: {log_path}")
    tail_log(log_path, follow=args.follow, sleep_seconds=args.sleep_seconds)


if __name__ == "__main__":
    main()
