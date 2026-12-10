"""Generate a public GitHub report directly from saved runs."""

import gzip
import json
from acquire import ROOT

OUT = ROOT / "results"


def load(provider):
    return json.loads((OUT / (provider + ".json")).read_text())


def pct(x):
    return f"{100*x:.0f}%"


def main():
    s = load("extractive")
    table = {(r["method"], r["kind"]): r for r in s["rows"]}
    g = table["graph", "multi-hop"]
    v = table["vector", "multi-hop"]
    ch = table["graph", "change"]
    report = [
        "# Filing Graph",
        "## When does a graph help on SEC 10-Ks?",
        f"Across {g['n']} shared-risk questions, graph traversal returned the correct companies with supporting citations on **{pct(g['grounded'])}**, compared with **{pct(v['grounded'])}** for vector retrieval. That is a **{100*(g['grounded']-v['grounded']):.0f}-point advantage** on this test. The graph and the answer key share a risk vocabulary, which favors the graph. On change-over-time questions its fully supported accuracy was only **{pct(ch['grounded'])}**.",
        f"Median shared-risk query latency was **{g['p50']:.2f} ms** with the graph and **{v['p50']:.2f} ms** with vectors. At the illustrative compute rate below, the graph used **{g['estimated_cpu_usd']/v['estimated_cpu_usd']:.2f}×** the estimated warm query cost. This comparison covers retrieval and extractive answering. A hosted-model cost advantage remains unmeasured.",
        f"The source set contains {s['filings']} primary 10-Ks from {s['companies']} issuers, fiscal 2020–2024. There are {s['records']:,} evidence records. A fiscal year can end in the following calendar year.",
        "## Results",
    ]
    for provider in ("extractive", "vllm", "api"):
        if not (OUT / (provider + ".json")).exists():
            report.append(f"**{provider}** · No measured run.")
            continue
        run = load(provider)
        report.extend(
            [
                f"### {provider}"
                + (
                    f" · {run['model']}"
                    if run.get("model")
                    else " · CPU, no generation calls"
                ),
                "| Question type | Method | N | Answer accuracy | Fully supported | Citation precision | p50 ms | p95 ms | Compute estimate per 1M queries | Model cost/query |",
                "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for r in sorted(
            run["rows"],
            key=lambda x: (
                ["lookup", "multi-hop", "change"].index(x["kind"]),
                ["vector", "graph", "router"].index(x["method"]),
            ),
        ):
            cost = (
                f"${r['usd']:.7f}"
                if r["usd"] is not None
                else ("$0 API fees" if provider == "extractive" else "unpriced")
            )
            report.append(
                f"| {r['kind']} | {r['method']} | {r['n']} | {pct(r['accuracy'])} | {pct(r['grounded'])} | {pct(r['citation'])} | {r['p50']:.2f} | {r['p95']:.2f} | ${r['estimated_cpu_usd']*1e6:.2f} | {cost} |"
            )
        report.append("")
    report.extend(
        [
            "## What the scores mean",
            "Answer accuracy is exact match on the normalized USD value, issuer set, or year. Fully supported accuracy additionally requires a qualifying excerpt from every required filing and the correct number of citations. Citation precision is the share of emitted citations matching an accepted evidence record. These are deterministic, template-based tests with automatically generated reference answers. They do not measure the quality of unrestricted financial analysis.",
            "Lookup uses consolidated, full-fiscal-year inline XBRL facts. Multi-hop asks which two of three named issuers mention a risk theme. Change questions ask which of two years mentions a specific phrase within that theme and require excerpts from both years. An absent phrase means it was absent from the extracted, tagged sentences. It does not establish that the issuer faced no such risk.",
            "The vector baseline uses 64-dimensional latent semantic embeddings fitted on the corpus, fiscal-year and issuer filters, and a TF-IDF reranker over the top 24 candidates per filing. Both methods use the same evidence, including a fact-only filter for financial measures. The graph traverses issuer → filing → normalized topic or metric → source evidence. Entity extraction also records segments, named executives and subsidiaries when the primary document supports them. Exhibit 21 is outside this corpus.",
            "LangGraph routes lookups to vectors and shared-risk or two-year comparisons to the graph. The router uses explicit question patterns. The extractive answerer returns source spans. Model backends select and quote evidence under the same output contract. A verifier rejects citations outside the retrieved context and edits to quoted numbers or text. This checks the quotation; a genuine quote can still answer the wrong question.",
            f"All methods ran sequentially on the same machine with a warm in-memory index and two numerical-library threads. Method order rotates per question. Vector index construction took {s['vector_build_seconds']:.2f} s and graph construction took {s['graph_build_seconds']:.2f} s. The compute estimate scales elapsed query time at an assumed ${s['cpu_hourly_usd']:.2f} per machine-hour. It excludes downloads, indexing, idle capacity, and storage. It is not a bill. The API adapter uses reported token counts and supplied rates; the vLLM adapter uses supplied hourly hosting cost and occupied request time.",
            "## Inspect a result",
        ]
    )
    with gzip.open(OUT / "extractive-predictions.jsonl.gz", "rt", encoding="utf8") as f:
        pred = [json.loads(l) for l in f]
    for kind, method, success in [
        ("multi-hop", "graph", True),
        ("change", "graph", False),
    ]:
        item = next(
            (
                x
                for x in pred
                if x["kind"] == kind
                and x["method"] == method
                and x["grounded"] == success
            ),
            None,
        )
        if not item:
            continue
        report.extend(
            [
                f"**{item['question']}**",
                f"Expected: {item['expected']}. Returned: {item['answer']}. Fully supported: {item['grounded']}.",
            ]
        )
        for c in item["citations"]:
            report.append(
                f"> {c['quote']} [Read {c['ticker']} FY{c['year']}]({c['url']})"
            )
    report.extend(
        [
            "## Reproduce and audit",
            "[Run instructions](README.md) · [200 source filings and hashes](data/manifest.json) · [Question bank and evidence keys](results/questions.json) · [All extractive predictions, timings and citations](results/extractive-predictions.jsonl.gz) · [Machine-readable results](results/extractive.json)",
        ]
    )
    (ROOT / "REPORT.md").write_text(
        "\n\n".join(report).replace("|\n\n|", "|\n|") + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
