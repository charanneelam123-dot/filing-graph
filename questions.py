"""Deterministic, source-derived test set. Gold labels are never passed to retrieval."""

import itertools
import random
from collections import defaultdict
from corpus import TOPICS

CUES = (
    "pandemic",
    "COVID-19",
    "generative",
    "Ukraine",
    "tariffs",
    "semiconductor",
    "geopolitical",
    "ransomware",
    "sanctions",
    "remote work",
    "interest rates",
    "machine learning",
    "extreme weather",
    "trade restrictions",
    "China",
)


def make(rows):
    rng = random.Random(1043)
    docs = defaultdict(list)
    for i, r in enumerate(rows):
        docs[r["ticker"], r["year"]].append(i)
    bytopic = defaultdict(lambda: defaultdict(list))
    facts = defaultdict(list)
    for doc, indices in docs.items():
        for i in indices:
            r = rows[i]
            if r["kind"] == "risk":
                for topic in r["topics"]:
                    bytopic[doc][topic].append(i)
            if r["kind"] == "fact":
                facts[doc, r["metric"]].append(i)
    pools = defaultdict(list)
    for ((t, y), m), ids in sorted(facts.items()):
        if (
            len({(rows[i]["quote"], rows[i]["sign"], rows[i]["scale"]) for i in ids})
            != 1
        ):
            continue
        pools["lookup"].append(
            (
                f"What was {t}'s consolidated {m} for fiscal {y}? Give the figure in the filing's displayed units.",
                [ids],
            )
        )
    for y in range(2020, 2025):
        cohort = [
            d
            for d in sorted(docs)
            if d[1] == y and sum(rows[i]["kind"] == "risk" for i in docs[d]) >= 35
        ]
        for topic in TOPICS:
            yes = [d for d in cohort if bytopic[d][topic]]
            no = [d for d in cohort if not bytopic[d][topic]]
            for a, b in itertools.combinations(yes, 2):
                if not no:
                    continue
                choices = [a[0], b[0], rng.choice(no)[0]]
                rng.shuffle(choices)
                pools["multi-hop"].append(
                    (
                        f"Which two of {', '.join(choices)} explicitly discuss {topic} in their fiscal {y} risk factors? Quote each.",
                        [bytopic[a][topic], bytopic[b][topic]],
                    )
                )
    for t in sorted({d[0] for d in docs}):
        for a, b in itertools.combinations(range(2020, 2025), 2):
            for topic in TOPICS:
                left, right = bytopic[t, a][topic], bytopic[t, b][topic]
                if not left or not right:
                    continue
                texts = [
                    " ".join(rows[i]["quote"] for i in side).casefold()
                    for side in [left, right]
                ]
                for cue in CUES:
                    hits = [cue.casefold() in s for s in texts]
                    if hits[0] == hits[1]:
                        continue
                    groups = [
                        [
                            i
                            for i in side
                            if not hit or cue.casefold() in rows[i]["quote"].casefold()
                        ]
                        for hit, side in zip(hits, [left, right])
                    ]
                    pools["change"].append(
                        (
                            f"Compare {t}'s {topic} risk language in fiscal {a} and {b}. Which year's discussion mentions “{cue}”? Give one excerpt from each year.",
                            groups,
                        )
                    )
    questions = []
    for kind in ("lookup", "multi-hop", "change"):
        rng.shuffle(pools[kind])
        for n, (prompt, groups) in enumerate(pools[kind][:100], 1):
            questions.append(
                dict(
                    id=f"{kind}-{n:03}",
                    kind=kind,
                    question=prompt,
                    gold=[[rows[i]["id"] for i in g] for g in groups],
                )
            )
        if len(pools[kind]) < 100:
            raise ValueError((kind, len(pools[kind])))
    return questions
