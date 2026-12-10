"""Answer a scoped question and display the filing evidence used."""

import argparse
import gzip
import json
from acquire import DATA
from benchmark import lookup
from engine import Index, workflow
from threadpoolctl import threadpool_limits


def main():
    p = argparse.ArgumentParser()
    p.add_argument("question")
    p.add_argument("--method", choices=["graph", "vector", "router"], default="router")
    p.add_argument(
        "--provider", choices=["extractive", "api", "vllm"], default="extractive"
    )
    a = p.parse_args()
    with gzip.open(DATA / "evidence.jsonl.gz", "rt", encoding="utf8") as f:
        rows = [json.loads(x) for x in f]
    manifest = json.loads((DATA / "manifest.json").read_text())
    with threadpool_limits(limits=2):
        app = workflow(Index(rows, manifest))
        s = app.invoke(dict(question=a.question, mode=a.method, provider=a.provider))
    print("Retrieval:", s["route"])
    if not s["valid"]:
        print("Insufficient verified evidence.")
    for i in s["hits"]:
        r = rows[i]
        if r["id"] not in s["valid"]:
            continue
        m = next(x for x in manifest if x["accession"] == r["id"].split(":")[0])
        print(m["company"], "FY", m["year"])
        if r["kind"] == "fact":
            print(
                r["metric"],
                f"USD {lookup(r):,f}",
                "(converted with filing scale and sign)",
            )
        print(r["quote"])
        print(m["url"] + ("#" + r["anchor"] if r.get("anchor") else ""))


if __name__ == "__main__":
    main()
