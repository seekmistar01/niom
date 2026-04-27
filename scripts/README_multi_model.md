# Multi-Model Miner Workflow

This workflow runs three selected miner strategies on the same task input and benchmarks their VCF outputs using validator-style scoring.

## Selected strategies

- `hyenadna_classifier`
- `dnabert2_xgboost`
- `nucleotide_transformer_mlp`

## 1) Generate per-model outputs

```bash
python scripts/run_multi_model_outputs.py --task-json scripts/task_template.json --output-dir model_outputs
```

Outputs:

- `model_outputs/hyenadna_classifier.vcf`
- `model_outputs/dnabert2_xgboost.vcf`
- `model_outputs/nucleotide_transformer_mlp.vcf`
- `model_outputs/summary.json`

## 2) Benchmark outputs (validator-style)

```bash
python scripts/benchmark_model_outputs.py \
  --vcf-dir model_outputs \
  --truth-vcf data/truth.vcf \
  --reference-fa data/ref.fa \
  --read1 data/read_1.fq \
  --read2 data/read_2.fq \
  --csv-out benchmark_results.csv
```

## 3) Run both steps in one command

```bash
python scripts/run_pipeline.py \
  --task-json scripts/task_template.json \
  --output-dir model_outputs \
  --truth-vcf data/truth.vcf \
  --reference-fa data/ref.fa \
  --read1 data/read_1.fq \
  --read2 data/read_2.fq \
  --csv-out benchmark_results.csv
```

## 4) Monitor live validator task reception from miner logs

```bash
python scripts/monitor_validator_tasks.py --log-file path/to/miner.log --follow
```

The monitor prints:

- task metadata when a validator request reaches `forward()`
- per-model confidence, latency, and variant count for each task
