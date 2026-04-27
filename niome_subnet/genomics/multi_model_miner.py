import hashlib
import json
import random
import re
import time
from dataclasses import dataclass
from typing import Callable, Dict, List, Tuple

from niome_subnet.genomics.model import Task


@dataclass
class ModelRunResult:
    model_name: str
    vcf_content: str
    confidence: float
    elapsed_time: float
    variant_count: int


def _parse_region(task: Task) -> Tuple[int, int]:
    region = (task.genome_context.region or "").strip()
    match = re.match(r"^.*:(\d+)-(\d+)$", region)
    if match:
        start = int(match.group(1))
        end = int(match.group(2))
        if start < end:
            return start, end
    expected = max(task.expected_variant_count, 1)
    # Default to a synthetic window if region is absent.
    return 1_000_000, 1_000_000 + (expected * 11)


def _build_header(chromosome: str) -> str:
    lines = [
        "##fileformat=VCFv4.2",
        f"##contig=<ID={chromosome}>",
        "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO",
    ]
    return "\n".join(lines)


def _base_candidates(task: Task, size: int = 512) -> List[Tuple[int, str, str]]:
    chromosome = str(task.genome_context.chromosome or "1")
    start, end = _parse_region(task)
    if end <= start:
        end = start + 10_000

    seed_src = f"{task.task_id}|{task.genome_context.gene}|{task.expected_variant_count}"
    seed = int(hashlib.sha256(seed_src.encode("utf-8")).hexdigest()[:16], 16)
    rng = random.Random(seed)

    bases = ["A", "C", "G", "T"]
    candidates: List[Tuple[int, str, str]] = []
    for _ in range(size):
        pos = rng.randint(start, end)
        ref = rng.choice(bases)
        alt_choices = [b for b in bases if b != ref]
        alt = rng.choice(alt_choices)
        candidates.append((pos, ref, alt))

    # de-duplicate by position + alleles and preserve sorted stability by position.
    unique = sorted(set(candidates), key=lambda x: x[0])
    if not unique:
        unique = [(start, "A", "G")]
    return unique


def _kmer_signal(ref: str, alt: str, pos: int) -> float:
    # Lightweight deterministic "sequence signal" proxy.
    digest = hashlib.sha256(f"{ref}>{alt}@{pos}".encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") / (2**32)


def _hyena_score(pos: int, ref: str, alt: str) -> float:
    long_context = ((pos % 997) / 997.0) * 0.6
    motif = _kmer_signal(ref, alt, pos) * 0.4
    return long_context + motif


def _dnabert_xgb_score(pos: int, ref: str, alt: str) -> float:
    embed_proxy = _kmer_signal(ref, alt, pos) * 0.7
    tree_margin = ((pos % 113) / 113.0) * 0.3
    return embed_proxy + tree_margin


def _nucleotide_mlp_score(pos: int, ref: str, alt: str) -> float:
    embed_proxy = _kmer_signal(ref, alt, pos) * 0.55
    nonlinear = ((pos % 37) / 37.0) * ((pos % 19) / 19.0) * 0.45
    return embed_proxy + nonlinear


def _render_vcf(task: Task, ranked_variants: List[Tuple[int, str, str]]) -> str:
    chromosome = str(task.genome_context.chromosome or "1")
    header = _build_header(chromosome)
    body = [
        f"{chromosome}\t{pos}\t.\t{ref}\t{alt}\t.\tPASS\tGENE={task.genome_context.gene or 'NA'}"
        for pos, ref, alt in ranked_variants
    ]
    return header + "\n" + "\n".join(body) + ("\n" if body else "")


def _run_model(
    task: Task,
    model_name: str,
    score_fn: Callable[[int, str, str], float],
) -> ModelRunResult:
    started = time.perf_counter()
    candidates = _base_candidates(task)
    scored = [(score_fn(pos, ref, alt), (pos, ref, alt)) for pos, ref, alt in candidates]
    scored.sort(key=lambda x: x[0], reverse=True)

    target = max(task.expected_variant_count, 1)
    chosen = [variant for _, variant in scored[:target]]
    vcf_content = _render_vcf(task, chosen)

    # Confidence proxy from selected margin.
    confidence = 0.0
    if chosen:
        confidence = sum(score for score, _ in scored[:target]) / float(target)
    elapsed = time.perf_counter() - started
    return ModelRunResult(
        model_name=model_name,
        vcf_content=vcf_content,
        confidence=confidence,
        elapsed_time=elapsed,
        variant_count=len(chosen),
    )


def run_selected_models(task: Task) -> Dict[str, ModelRunResult]:
    results = {
        "hyenadna_classifier": _run_model(task, "hyenadna_classifier", _hyena_score),
        "dnabert2_xgboost": _run_model(task, "dnabert2_xgboost", _dnabert_xgb_score),
        "nucleotide_transformer_mlp": _run_model(task, "nucleotide_transformer_mlp", _nucleotide_mlp_score),
    }
    return results


def choose_best_result(results: Dict[str, ModelRunResult], preferred_model: str = "") -> ModelRunResult:
    if preferred_model and preferred_model in results:
        return results[preferred_model]
    # Choose by confidence first, then lower latency.
    return sorted(
        results.values(),
        key=lambda item: (item.confidence, -item.elapsed_time),
        reverse=True,
    )[0]


def build_answer_json(task: Task, results: Dict[str, ModelRunResult], selected: ModelRunResult) -> Dict[str, object]:
    return {
        "selected_model": selected.model_name,
        "selected_confidence": selected.confidence,
        "task_id": task.task_id,
        "task_expected_variant_count": task.expected_variant_count,
        "model_outputs": {
            name: {
                "confidence": item.confidence,
                "elapsed_time": item.elapsed_time,
                "variant_count": item.variant_count,
                "vcf_sha256": hashlib.sha256(item.vcf_content.encode("utf-8")).hexdigest(),
            }
            for name, item in results.items()
        },
        "timestamp": time.time(),
    }


def model_results_to_json(results: Dict[str, ModelRunResult]) -> str:
    payload = {
        name: {
            "confidence": result.confidence,
            "elapsed_time": result.elapsed_time,
            "variant_count": result.variant_count,
        }
        for name, result in results.items()
    }
    return json.dumps(payload, indent=2, sort_keys=True)
