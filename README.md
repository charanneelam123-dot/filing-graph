# Filing Graph

When does graph retrieval earn its keep on annual filings? A reproducible comparison on 200 SEC 10-Ks, 40 issuers, five fiscal years, and 300 source-linked questions.

[![Fully supported answers for graph vs vector retrieval. Lookup 100% vs 100%, shared risk 100% vs 68%, change over time 55% vs 32%.](supported.svg)](REPORT.md)

Graph retrieval helped most when a question connected companies through a shared risk. The graph and answer key use the same risk vocabulary, which favors the graph. Changes over time were harder for both methods. These figures measure retrieval and extractive answers.

**[Read the measured results and inspect the citations](REPORT.md)**

[Why I scored citations separately from answers](CITATIONS.md)

## Reproduce

With Python 3.12 installed, run:

```sh
python run.py
```

The launcher creates a local virtual environment, installs pinned direct dependencies and replays all 900 extractive answers against the bundled compressed evidence. No SEC request or model key is needed. Timings vary by machine. Answer keys, accession numbers, source URLs and document hashes are versioned.

For individual commands, install `requirements.txt` in a Python 3.12 environment.

```sh
python ask.py "What was Apple's 2023 revenue?"
python ask.py "Compare NVDA's artificial intelligence risk language in fiscal 2021 and 2024." --method graph
python -m unittest discover -s tests
```

The interactive command returns attributed figures or source excerpts. It can abstain when evidence is missing. The bounded benchmark evaluates explicitly named issuers, years, and risk themes. Open-ended narrative synthesis is outside the scoring contract.

## Regenerate from primary sources

Set `SEC_USER_AGENT` to your project name and contact email. Run `python reproduce.py --refresh-sec`. Requests to EDGAR are rate-limited, HTML is cached by accession, and the resulting corpus keeps displayed numbers, XBRL sign, scale, period and evidence anchors. Company inclusion and fiscal periods are fixed in `acquire.py`. Acquisition uses primary 10-Ks, excluding amendments, exhibits, and proxy statements.

## Compare an open model with a hosted API

On a Linux machine with NVIDIA Container Toolkit and Docker, start `docker compose up -d`. The example serves Qwen2.5-1.5B-Instruct on vLLM. Wait for the model to load. Use an OpenAI-compatible hosted chat endpoint for the other backend. Configure these environment variables in your shell:

| Variable | Value |
|---|---|
| VLLM_BASE_URL | http://localhost:8000/v1 |
| VLLM_MODEL | Qwen/Qwen2.5-1.5B-Instruct |
| VLLM_HOURLY_USD | Your actual hourly hosting rate |
| API_BASE_URL | Your provider's chat API base URL, including its API version path |
| API_MODEL | Model ID available to your account |
| API_KEY | Provider credential, kept outside Git |
| API_INPUT_PER_M / API_OUTPUT_PER_M | USD per million input/output tokens |
| CPU_HOURLY_USD | Illustrative CPU comparison rate, defaults to 1 USD/hour |

Run `python reproduce.py --compare-models --per-type 1` for a smoke test (nine requests per provider). Run `python reproduce.py --compare-models` for the full paired test (900 requests per provider). HTTP and parse errors count as failed answers. Raw token use, errors, selected evidence and wall time are recorded per question. Missing rates stay unpriced. Model selection and quotation use the same evidence sets and verifier as the baseline. Predictions are written to `results/<provider>-predictions.jsonl.gz`; rerunning a provider replaces its output.

## Files

| File | Purpose |
|---|---|
| acquire.py / corpus.py | Fetch filings, parse inline XBRL, extract risk sentences and entity mentions |
| engine.py | Vector embeddings, lexical reranking, graph traversal, LangGraph workflow and citation guard |
| questions.py | Seeded generation of 100 questions per category |
| benchmark.py / report.py | Score answers, measure costs and render the public report |
| data/manifest.json | All source documents with EDGAR URLs, fiscal periods and SHA-256 hashes |
| data/evidence.jsonl.gz | Reproducible normalized evidence |
| results/ | Question bank, evidence keys, predictions and aggregates |

The most important limitation is label construction. Risk tags and reference sets use the same small vocabulary. A graph win here supports explicit shared-risk retrieval, not broad superiority over a pretrained embedding system or human financial analysis.


## License

Original project code is available under the [MIT License](LICENSE). The license covers the project code. It does not grant rights to issuer-authored SEC filing text, including excerpts in the evidence, predictions and reports.
