"""Normalize filing evidence; every record retains an accession and a literal source excerpt."""

import gzip
import json
import re
from datetime import date
from lxml import html
from acquire import DATA

TOPICS = {
    "supply chain": r"supply[ -]chain|single[ -]source supplier",
    "cybersecurity": r"cybersecurity|cyber.attack|cyber.security",
    "intellectual property": r"intellectual property|patent infringement",
    "exchange rates": r"exchange rate|currency fluctuation",
    "climate change": r"climate change|greenhouse gas",
    "artificial intelligence": r"artificial intelligence|generative AI",
    "inflation": r"\binflation(?:ary)?\b",
    "competition": r"competitive pressure|intense competition|highly competitive",
}
METRICS = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ],
    "net income": ["NetIncomeLoss"],
    "total assets": ["Assets"],
    "operating income": ["OperatingIncomeLoss"],
}
TAGS = {tag: m for m, tags in METRICS.items() for tag in tags}


def clean(t):
    return " ".join(t.split())


def words(el):
    return clean("".join(el.itertext()))


def themes(t):
    return [k for k, v in TOPICS.items() if re.search(v, t, re.I)]


def parse(meta):
    path = DATA / meta["ticker"] / (meta["accession"] + ".htm.gz")
    doc = html.fromstring(gzip.decompress(path.read_bytes()))
    ctx = {}
    for x in doc.iter("xbrli:context", "context"):
        values = {
            e.tag.split(":")[-1]: clean(e.text or "")
            for e in x.iter()
            if isinstance(e.tag, str)
        }
        end = values.get("instant") or values.get("enddate")
        if end != meta["end"] or "explicitmember" in values or "typedmember" in values:
            continue
        start = values.get("startdate")
        if (
            start
            and not 340
            <= (date.fromisoformat(end) - date.fromisoformat(start)).days
            <= 385
        ):
            continue
        ctx[x.get("id")] = True
    rows = []
    seen = set()

    def add(kind, quote, **extra):
        key = (kind, quote, str(extra))
        if key in seen:
            return
        seen.add(key)
        rows.append(
            dict(id=f"{meta['accession']}:{len(rows)}", kind=kind, quote=quote, **extra)
        )

    for el in doc.iter("ix:nonfraction"):
        tag = el.get("name", "").split(":")[-1]
        if tag not in TAGS or el.get("contextref") not in ctx:
            continue
        val = words(el)
        if (
            not re.fullmatch(r"[\d,]+(?:\.\d+)?", val)
            or "usd" not in el.get("unitref", "").lower()
        ):
            continue
        add(
            "fact",
            val,
            metric=TAGS[tag],
            tag=tag,
            scale=int(el.get("scale", "0")),
            sign=el.get("sign", "+"),
            anchor=el.get("id", ""),
        )
    for el in doc.iter("ix:nonnumeric", "xbrldi:explicitmember"):
        tag = el.get("name", "").split(":")[-1]
        val = words(el)
        if (
            tag
            in (
                "EntityRegistrantName",
                "IndividualName",
                "ExecutiveOfficerName",
                "SubsidiaryName",
            )
            and 2 < len(val) < 150
        ):
            add(
                "entity",
                val,
                relation={
                    "IndividualName": "executive",
                    "ExecutiveOfficerName": "executive",
                    "SubsidiaryName": "subsidiary",
                }.get(tag, "registrant"),
            )
        if "segment" in el.get("dimension", "").lower() and val:
            add("entity", val, relation="segment")
    section = "other"
    for el in doc.xpath("//p[not(.//p)] | //div[not(.//div or .//p)]"):
        t = words(el)
        if not t or len(t) > 9000:
            continue
        heading = re.match(r"^item\s+(1a|1b|1c|2)\b", t, re.I)
        if heading and len(t) < 150:
            section = "risk" if heading[1].lower() == "1a" else "other"
        if len(t) < 75 or el.xpath("ancestor::table"):
            continue
        if section != "risk" and not re.search(
            r"subsidiar|executive officer|chief executive officer", t, re.I
        ):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", t):
            if not 45 <= len(sentence) <= 1600:
                continue
            if section == "risk":
                add("risk", sentence, topics=themes(sentence))
            else:
                add("narrative", sentence)
                for match in re.finditer(
                    r"([A-Z][\w&.-]*(?: [A-Z][\w&.-]*){0,4},? (?:Inc\.|LLC|Ltd\.)),? (?:our |a |an )?(?:wholly.owned )?subsidiary",
                    sentence,
                ):
                    add("entity", sentence, relation="subsidiary", entity=match[1])
                for match in re.finditer(
                    r"([A-Z][a-z]+(?: [A-Z]\.)? [A-Z][a-z]+),? (?:our |the )?(?:Chief Executive Officer|Chief Financial Officer)",
                    sentence,
                ):
                    add("entity", sentence, relation="executive", entity=match[1])
    return rows


def build():
    from concurrent.futures import ProcessPoolExecutor

    manifest = json.loads((DATA / "manifest.json").read_text())
    with ProcessPoolExecutor(max_workers=4) as pool, gzip.open(
        DATA / "evidence.jsonl.gz", "wt", encoding="utf8"
    ) as out:
        for meta, rows in zip(manifest, pool.map(parse, manifest)):
            for row in rows:
                out.write(
                    json.dumps({**row, "ticker": meta["ticker"], "year": meta["year"]})
                    + "\n"
                )


if __name__ == "__main__":
    build()
