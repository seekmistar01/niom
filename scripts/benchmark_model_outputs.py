import argparse
import csv
from pathlib import Path
from typing import List

from niome_subnet.genomics.model import GroundTruth, MinerSubmission
from niome_subnet.genomics.scoring import create_mapping_file, score


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Benchmark model-generated VCF files with validator scoring logic."
    )
    parser.add_argument("--vcf-dir", required=True, help="Directory containing *.vcf model outputs.")
    parser.add_argument("--truth-vcf", required=True, help="Path to ground-truth VCF file.")
    parser.add_argument("--reference-fa", required=True, help="Path to reference fasta file.")
    parser.add_argument("--read1", required=True, help="Path to task read1 fastq file.")
    parser.add_argument("--read2", required=True, help="Path to task read2 fastq file.")
    parser.add_argument("--csv-out", default="benchmark_results.csv", help="Output CSV path.")
    return parser.parse_args()


def score_vcf_files(vcf_paths: List[Path], gt: GroundTruth, bam_path: str) -> List[dict]:
    rows = []
    for uid, vcf_path in enumerate(sorted(vcf_paths), start=1):
        vcf_content = vcf_path.read_text(encoding="utf-8")
        submission = MinerSubmission(
            uid=uid,
            vcf_content=vcf_content,
            response_time=1.0,  # local benchmark uses fixed response time for fair comparison
        )
        result = score(submission, gt, bam_path)
        rows.append(
            {
                "model_name": vcf_path.stem,
                "final_score": result.final_score,
                "f1_score": result.f1_score,
                "precision": result.precision,
                "recall": result.recall,
                "response_time": result.response_time,
                "log": result.log,
            }
        )
    rows.sort(key=lambda row: row["final_score"], reverse=True)
    return rows


def write_csv(rows: List[dict], csv_path: Path) -> None:
    fields = ["model_name", "final_score", "f1_score", "precision", "recall", "response_time", "log"]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> None:
    args = parse_args()
    vcf_dir = Path(args.vcf_dir)
    vcf_paths = list(vcf_dir.glob("*.vcf"))
    if not vcf_paths:
        raise FileNotFoundError(f"No VCF files found in {vcf_dir}")

    gt = GroundTruth(truth_vcf=args.truth_vcf, ref=args.reference_fa)
    bam_path = create_mapping_file(args.reference_fa, args.read1, args.read2)
    rows = score_vcf_files(vcf_paths, gt, bam_path)

    csv_path = Path(args.csv_out)
    write_csv(rows, csv_path)

    print("Ranking (best to worst):")
    for index, row in enumerate(rows, start=1):
        print(f"{index}. {row['model_name']}: final={row['final_score']:.6f}, f1={row['f1_score']:.6f}")
    print(f"Detailed results written to {csv_path.resolve()}")


if __name__ == "__main__":
    main()
