"""Run all methods on identical prompts and persist inspectable predictions."""

import argparse
import gzip
import json
import os
import statistics
import time
from collections import Counter, defaultdict
from decimal import Decimal
import numpy as np
from threadpoolctl import threadpool_limits
from acquire import ROOT, DATA
from engine import Index, workflow, cue_for
from questions import make


def lookup(r):
    if r["kind"] != "fact":
        return None
    return (
        Decimal(r["quote"].replace(",", ""))
        * Decimal(10) ** r["scale"]
        * (-1 if r["sign"] == "-" else 1)
    )


def value(kind, rows, q):
    if kind == "lookup":
        return (
            str(lookup(rows[0]))
            if len(rows) == 1 and lookup(rows[0]) is not None
            else None
        )
    if kind == "multi-hop":
        return sorted({r["ticker"] for r in rows})
    return sorted({r["year"] for r in rows if cue_for(q) in r["quote"].lower()})


def main():
    arg = argparse.ArgumentParser()
    arg.add_argument(
        "--provider", choices=["extractive", "vllm", "api"], default="extractive"
    )
    arg.add_argument("--per-type", type=int, default=100)
    args = arg.parse_args()
    if args.provider != "extractive":
        for s in ["MODEL", "BASE_URL"]:
            if not os.getenv(args.provider.upper() + "_" + s):
                arg.error(f"Set {args.provider.upper()}_{s}")
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    with gzip.open(DATA / "evidence.jsonl.gz", "rt", encoding="utf8") as f:
        rows = [json.loads(x) for x in f]
    byid = {r["id"]: r for r in rows}
    qs = make(rows)
    (out / "questions.json").write_text(
        json.dumps(qs, ensure_ascii=False), encoding="utf8"
    )
    manifest = json.loads((DATA / "manifest.json").read_text())
    urls = {m["accession"]: m["url"] for m in manifest}
    batch = [q for q in qs if int(q["id"].split("-")[-1]) <= args.per_type]
    output = []
    samples = defaultdict(list)
    with threadpool_limits(limits=2):
        index = Index(rows, manifest)
        app = workflow(index)
        for j, q in enumerate(batch):
            gold = [set(g) for g in q["gold"]]
            expected = value(q["kind"], [byid[g[0]] for g in q["gold"]], q["question"])
            modes = ["vector", "graph", "router"]
            shift = j % 3
            for mode in modes[shift:] + modes[:shift]:
                start = time.perf_counter()
                s = app.invoke(
                    dict(question=q["question"], mode=mode, provider=args.provider)
                )
                evid = [byid[i] for i in s["valid"]]
                answer = value(q["kind"], evid, q["question"])
                elapsed = time.perf_counter() - start
                claims = s["claims"]
                count = len(claims) if isinstance(claims, list) else 0
                correct = sum(any(i in group for group in gold) for i in s["valid"])
                covered = all(g.intersection(s["valid"]) for g in gold)
                usd = None
                usage = s["usage"]
                prefix = args.provider.upper()
                if (
                    args.provider == "api"
                    and all(
                        os.getenv(prefix + "_" + k)
                        for k in ["INPUT_PER_M", "OUTPUT_PER_M"]
                    )
                    and "prompt_tokens" in usage
                    and "completion_tokens" in usage
                ):
                    usd = (
                        usage["prompt_tokens"] * float(os.environ["API_INPUT_PER_M"])
                        + usage["completion_tokens"]
                        * float(os.environ["API_OUTPUT_PER_M"])
                    ) / 1e6
                if args.provider == "vllm" and os.getenv("VLLM_HOURLY_USD"):
                    usd = elapsed * float(os.environ["VLLM_HOURLY_USD"]) / 3600
                citations = [
                    dict(
                        id=r["id"],
                        url=urls[r["id"].split(":")[0]]
                        + ("#" + r["anchor"] if r.get("anchor") else ""),
                        quote=r["quote"],
                        ticker=r["ticker"],
                        year=r["year"],
                        **{k: r[k] for k in ("metric", "sign", "scale") if k in r},
                    )
                    for r in evid
                ]
                item = dict(
                    id=q["id"],
                    question=q["question"],
                    kind=q["kind"],
                    method=mode,
                    route=s["route"],
                    provider=args.provider,
                    answer=answer,
                    expected=expected,
                    exact=answer == expected,
                    grounded=answer == expected and covered and len(evid) == len(gold),
                    estimated_cpu_usd=elapsed
                    / 3600
                    * float(os.getenv("CPU_HOURLY_USD", "1")),
                    citation_correct=correct,
                    citation_count=count,
                    ms=elapsed * 1000,
                    usd=usd,
                    usage=usage,
                    error=s.get("error"),
                    citations=citations,
                )
                output.append(item)
                samples[mode, q["kind"]].append(item)
    table = []
    for (method, kind), items in sorted(samples.items()):
        costs = [i["usd"] for i in items]
        table.append(
            dict(
                method=method,
                kind=kind,
                n=len(items),
                accuracy=statistics.mean(i["exact"] for i in items),
                grounded=statistics.mean(i["grounded"] for i in items),
                citation=sum(i["citation_correct"] for i in items)
                / max(1, sum(i["citation_count"] for i in items)),
                p50=float(np.median([i["ms"] for i in items])),
                p95=float(np.percentile([i["ms"] for i in items], 95)),
                usd=statistics.mean(costs)
                if all(c is not None for c in costs)
                else None,
                estimated_cpu_usd=statistics.mean(
                    i["estimated_cpu_usd"] for i in items
                ),
                errors=sum(bool(i["error"]) for i in items),
            )
        )
    stats = dict(
        cpu_hourly_usd=float(os.getenv("CPU_HOURLY_USD", "1")),
        provider=args.provider,
        model=os.getenv(args.provider.upper() + "_MODEL"),
        filings=len(manifest),
        companies=len(set(m["ticker"] for m in manifest)),
        records=len(rows),
        nodes_with_edges=len(index.edges),
        edges=sum(map(len, index.edges.values())),
        graph_build_seconds=index.graph_seconds,
        vector_build_seconds=index.vector_seconds,
        entities=dict(Counter(r["relation"] for r in rows if r["kind"] == "entity")),
        rows=table,
    )
    (out / (args.provider + ".json")).write_text(json.dumps(stats, indent=2))
    with gzip.open(
        out / (args.provider + "-predictions.jsonl.gz"), "wt", encoding="utf8"
    ) as f:
        for item in output:
            f.write(json.dumps(item) + "\n")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
