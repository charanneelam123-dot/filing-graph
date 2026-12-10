"""Replay the bundled benchmark or regenerate the corpus from EDGAR."""

import argparse
import gzip
import hashlib
import subprocess
import sys
from acquire import DATA, ROOT


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--refresh-sec", action="store_true")
    p.add_argument("--compare-models", action="store_true")
    p.add_argument("--per-type", type=int, default=100)
    args = p.parse_args()
    if not 1 <= args.per_type <= 100:
        p.error("--per-type must be 1..100")

    def run(*cmd):
        subprocess.run([sys.executable, *cmd], cwd=ROOT, check=True)

    if args.refresh_sec:
        run("acquire.py")
        run("corpus.py")
    else:
        h = hashlib.sha256()
        with gzip.open(DATA / "evidence.jsonl.gz", "rb") as f:
            while block := f.read(1024 * 1024):
                h.update(block)
        if h.hexdigest() != (DATA / "evidence.sha256").read_text().strip():
            raise SystemExit("Corpus hash mismatch")
    for provider in (
        ["extractive", "vllm", "api"] if args.compare_models else ["extractive"]
    ):
        run("benchmark.py", "--provider", provider, "--per-type", str(args.per_type))
    run("report.py")


if __name__ == "__main__":
    main()
