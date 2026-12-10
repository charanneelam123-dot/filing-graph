# Filing Graph

## When does a graph help on SEC 10-Ks?

Across 100 shared-risk questions, graph traversal returned the correct companies with supporting citations on **100%**, compared with **68%** for vector retrieval. That is a **32-point advantage** on this test. The graph and the answer key share a risk vocabulary, which favors the graph. On change-over-time questions its fully supported accuracy was only **55%**.

Median shared-risk query latency was **2.51 ms** with the graph and **4.74 ms** with vectors. At the illustrative compute rate below, the graph used **0.54×** the estimated warm query cost. This comparison covers retrieval and extractive answering. A hosted-model cost advantage remains unmeasured.

The source set contains 200 primary 10-Ks from 40 issuers, fiscal 2020–2024. There are 84,332 evidence records. A fiscal year can end in the following calendar year.

## Results

### extractive · CPU, no generation calls

| Question type | Method | N | Answer accuracy | Fully supported | Citation precision | p50 ms | p95 ms | Compute estimate per 1M queries | Model cost/query |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| lookup | vector | 100 | 100% | 100% | 100% | 3.96 | 5.09 | $1.14 | $0 API fees |
| lookup | graph | 100 | 100% | 100% | 100% | 2.17 | 3.04 | $0.63 | $0 API fees |
| lookup | router | 100 | 100% | 100% | 100% | 4.00 | 5.16 | $1.14 | $0 API fees |
| multi-hop | vector | 100 | 80% | 68% | 78% | 4.74 | 6.55 | $1.35 | $0 API fees |
| multi-hop | graph | 100 | 100% | 100% | 100% | 2.51 | 3.74 | $0.73 | $0 API fees |
| multi-hop | router | 100 | 100% | 100% | 100% | 2.54 | 3.99 | $0.73 | $0 API fees |
| change | vector | 100 | 46% | 32% | 52% | 4.35 | 5.74 | $1.23 | $0 API fees |
| change | graph | 100 | 55% | 55% | 78% | 2.68 | 3.90 | $0.77 | $0 API fees |
| change | router | 100 | 55% | 55% | 78% | 2.60 | 3.72 | $0.78 | $0 API fees |



**vllm** · No measured run.

**api** · No measured run.

## What the scores mean

Answer accuracy is exact match on the normalized USD value, issuer set, or year. Fully supported accuracy additionally requires a qualifying excerpt from every required filing and the correct number of citations. Citation precision is the share of emitted citations matching an accepted evidence record. These are deterministic, template-based tests with automatically generated reference answers. They do not measure the quality of unrestricted financial analysis.

Lookup uses consolidated, full-fiscal-year inline XBRL facts. Multi-hop asks which two of three named issuers mention a risk theme. Change questions ask which of two years mentions a specific phrase within that theme and require excerpts from both years. An absent phrase means it was absent from the extracted, tagged sentences. It does not establish that the issuer faced no such risk.

The vector baseline uses 64-dimensional latent semantic embeddings fitted on the corpus, fiscal-year and issuer filters, and a TF-IDF reranker over the top 24 candidates per filing. Both methods use the same evidence, including a fact-only filter for financial measures. The graph traverses issuer → filing → normalized topic or metric → source evidence. Entity extraction also records segments, named executives and subsidiaries when the primary document supports them. Exhibit 21 is outside this corpus.

LangGraph routes lookups to vectors and shared-risk or two-year comparisons to the graph. The router uses explicit question patterns. The extractive answerer returns source spans. Model backends select and quote evidence under the same output contract. A verifier rejects citations outside the retrieved context and edits to quoted numbers or text. This checks the quotation; a genuine quote can still answer the wrong question.

All methods ran sequentially on the same machine with a warm in-memory index and two numerical-library threads. Method order rotates per question. Vector index construction took 2.63 s and graph construction took 0.06 s. The compute estimate scales elapsed query time at an assumed $1.00 per machine-hour. It excludes downloads, indexing, idle capacity, and storage. It is not a bill. The API adapter uses reported token counts and supplied rates; the vLLM adapter uses supplied hourly hosting cost and occupied request time.

## Inspect a result

**Which two of HD, CDNS, ADI explicitly discuss intellectual property in their fiscal 2024 risk factors? Quote each.**

Expected: ['ADI', 'HD']. Returned: ['ADI', 'HD']. Fully supported: True.

> Our future success depends, in part, on our ability to protect our intellectual property. [Read ADI FY2024](https://www.sec.gov/Archives/edgar/data/6281/000000628124000204/adi-20241102.htm)

> Our proprietary products subject us to certain increased risks, including regulatory, product liability, intellectual property, supplier relations, and reputational risks. [Read HD FY2024](https://www.sec.gov/Archives/edgar/data/354950/000035495025000085/hd-20250202.htm)

**Compare DELL's supply chain risk language in fiscal 2021 and 2023. Which year's discussion mentions “Ukraine”? Give one excerpt from each year.**

Expected: [2023]. Returned: []. Fully supported: False.

> We could incur additional operating costs, or sustain supply chain disruptions, due to any such changes. [Read DELL FY2021](https://www.sec.gov/Archives/edgar/data/1571996/000157199621000007/dell-20210129.htm)

> We could incur additional operating costs, or sustain supply chain disruptions, due to any such changes. [Read DELL FY2023](https://www.sec.gov/Archives/edgar/data/1571996/000157199623000007/dell-20230203.htm)

## Reproduce and audit

[Run instructions](README.md) · [200 source filings and hashes](data/manifest.json) · [Question bank and evidence keys](results/questions.json) · [All extractive predictions, timings and citations](results/extractive-predictions.jsonl.gz) · [Machine-readable results](results/extractive.json)
