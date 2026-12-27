# Why I scored citations separately from answers

I asked three systems the same 300 questions about 200 SEC filings. A question might ask which two of three companies mentioned a particular risk. Returning two correct tickers was enough for answer accuracy. To earn full credit, the system also had to supply a qualifying excerpt from each required filing.

That second check changed the comparison.

| Shared-risk questions, out of 100 | Correct companies | Correct companies with supporting quotes |
| --- | ---: | ---: |
| Vector retrieval | 80 | 68 |
| Graph traversal | 100 | 100 |

Twelve vector answers would have looked correct in a scoreboard that ignored the evidence. For a reader checking a filing, those twelve are exactly the answers worth opening.

## Where the graph had an advantage

The graph connects an issuer and fiscal year to a risk topic and the sentences tagged with that topic. It can follow those links for each company separately. The answer key uses the same risk vocabulary, so the 32-point difference includes an advantage built into the test.

The picture changed on the 100 questions comparing years. The graph earned full credit on 55 and vector search on 32. One [example involving Dell](REPORT.md#inspect-a-result) asks which year mentioned Ukraine in the discussion of supply chains. The expected year was 2023. The system returned no year. I would inspect the extracted sentences for each year before changing the prompt. A missing tag can prevent the right sentence from reaching the answerer at all.

## What I would test next

I would have a second reader write questions directly from filings without seeing the topic list, then score issuer selection and quotation support separately. That would test how much of the shared-risk result survives different wording.

These measurements cover CPU retrieval and extractive answers. I did not measure hosted-model costs. [Full results and timing](REPORT.md) · [Reproduction steps](README.md#reproduce)
