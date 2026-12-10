import gzip
import json
import unittest
from collections import Counter
from decimal import Decimal
from acquire import DATA, ROOT
from benchmark import lookup
from engine import form, verified


class EvidenceTests(unittest.TestCase):
    def test_rejects_edited_numbers(self):
        row = {"quote": "Revenue was 23,500 in the reporting period."}
        self.assertFalse(verified({"quote": "Revenue was 23,501"}, row))
        self.assertFalse(verified({"quote": "23,50"}, row))
        self.assertTrue(verified({"quote": "23,500"}, row))

    def test_scale_and_loss(self):
        self.assertEqual(
            lookup(dict(kind="fact", quote="2,340", sign="-", scale=6)),
            Decimal("-2340000000"),
        )

    def test_scope(self):
        manifest = json.loads((DATA / "manifest.json").read_text())
        counts = Counter(r["ticker"] for r in manifest)
        self.assertEqual(len(counts), 40)
        self.assertEqual(set(counts.values()), {5})
        self.assertEqual(len({r["accession"] for r in manifest}), 200)

    def test_questions_and_citations(self):
        q = json.loads((ROOT / "results/questions.json").read_text(encoding="utf8"))
        self.assertEqual(
            Counter(x["kind"] for x in q),
            dict(lookup=100, change=100, **{"multi-hop": 100}),
        )
        self.assertEqual(len({x["question"] for x in q}), 300)
        with gzip.open(DATA / "evidence.jsonl.gz", "rt", encoding="utf8") as f:
            ids = {json.loads(line)["id"] for line in f}
        for x in q:
            self.assertEqual(form(x["question"]), x["kind"])
            self.assertTrue(all(g and set(g) <= ids for g in x["gold"]))
