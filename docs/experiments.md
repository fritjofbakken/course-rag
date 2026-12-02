# Experiments

## Iteration 0 — baseline (v0.0.1-baseline, commit fe0e0bd)
**Setup:**
- Data: DAT575 Canvas export, 34 files → 703 chunks (687 PDF pages, 0 empty; 2 chunks cut at 6 000 chars).
- Embedding: `qwen3-embedding:0.6b` via Ollama, 1024 dims, one call per chunk (batch size 1), no query instruction.
- Chunking: 1 PDF page = 1 chunk; a text/code file = 1 chunk; max 6 000 chars.
- Store: one `index.json` (10.1 MB), loaded on every search.
- Search: exact (brute-force) cosine similarity in a pure Python loop, full sort.
- Eval set: 12 questions (sha256 `7434d9`): lecture 5, lab 2, swedish 2, exam 1, figure 1, paraphrase 1.
- Machine: MacBook Pro, Apple silicon (Darwin-arm64), Python 3.12.9.

**Numbers:**

| Ingest | unzip | extract | chunk | embed | store | total | peak mem |
|---|---|---|---|---|---|---|---|
| seconds | 0.07 | 2.50 | 0.00 | **33.41** (92 %) | 0.20 | 36.17 | 111 MB |

| Eval | r@1 | r@3 | r@5 | r@10 | MRR | query median / p95 | context (top 5) |
|---|---|---|---|---|---|---|---|
| all (n=12) | 0.25 | 0.67 | **0.83** | 1.00 | **0.47** | 77.6 / 84.2 ms | 2 620 chars ≈ 655 tokens |

Per question type (r@5 / MRR): lecture 0.60 / 0.40 · lab 1.00 / 0.33 · swedish 1.00 / 0.75 · exam 1.00 / 0.33 · figure 1.00 / 0.20 · paraphrase 1.00 / 1.00.
Noise: two earlier dev runs of the same code gave embed 35.2 s and 33.9 s, and query 70.9 ms; the quality numbers were identical.
**Observations:** Förvåna mig att jag kunde lära mig så mycket på två dagar. Har kommit såhär långt på 2 heldagar, och det var väldigt lärorikt. Förstår nu hela pipelinen från Ingest->Extract->Chunk->Embed->Search (->Eval->Report). Det var också lärorikt att använda hooks, och ser verkligen hur det gynnar co-programming med en AI. Det som förvånar mig är väl att även iteration 0 ger ändå någorlunda okej svar, med mrr på 0.47. Sure det är ganska dåligt egentligen, men med bra frågor så får man bättre svar. recall@5 är 0.83 vilket visar att jag ofta "hittar" rätt artiklar, men behöver reranka tillexempel för att rätt ska hamna överst.  Det förvåna mig också hur lång tid embedding tar (33 s, 92 % av ingest)! Tiden går åt till att köra transformer-modellen 703 gånger, ett Ollama-anrop per chunk, för att skapa vektorerna. Själva jämförelsen av vektorerna (skalärprodukter mot 703 × 1024 tal) i sökningen tar bara ~40 ms. Vill verkligen få embedding att gå snabbare. Också lärt mig om evals, hur viktigt det är att ha och att kunna förstå vikten i dem. Väldigt svårt också att skriva tool design för MCP, för jag hade ingen kunskap om "vad är en bra struktur" för en MCP tool. Inte lärt mig det helt men börjar förstå. Lärde mig lite om hur vectorerna faktiskt funkade och embeddings, transformers. Nu fattar jag faktiskt vad som händer och varför skalar product ens händer: det är för att få fram ett cosinus värde, alltså ett värde på "hur nära är vectorerna" där längden inte spelar någon roll. Ju mer vektorerna pekar åt samma håll, alltså cosinus närmare 1, desto mer relaterade; närmare 0 (vinkelräta) betyder orelaterade. (Det är *cosine distance* = 1 − cosinus som är 0 när de är nära.)
**Error analysis:** Vi fick miss i top 5 rankingen i Q03 och Q04 av våra evals. 
- Q03 missade vi eftersom det var väldigt många slides som "matchade" med bisection och throughput eftersom de är väldigt vanliga termer. Skillnaden mellan den som blev rank 1 och rank 8 var bara 0.07, alltså alla var vädlgt relaterade. Kanske måste man minska chunken och endast få mer "fine grain" chunks? eller så kanse det hjälper att "ta med alla" i rankingen som faktiskt är relaterade och sen kolla mer noggrant på dem. En sak till som vi missade var formeln i sida 23, som är väsentlig, men efter extraktionen blir den obegriplig text (`γmax≥𝛾𝐵= 𝑁 2Bc …`), så den bidrar nästan bara med brus till sidans vektor. En till anledning var nog för att frågan var ganska vag, alltså svårtolkad och kunde betyda mycket så jag förstår men jag vill på något sätt träna denna till att förstå sånt också, baserat på contextet.
- Q04: Frågan var lite för vag för modellen att förstå. Rätt sida hamnade på plats 6. Det verkar vara lite semantic dilution från boilerplate här också eftersom på varje sida stå rdet sidonummer och "DAT575 - Lecture 3 this lecture used slides from G. Michelogiannakis, course EE 382C @ Stanford" vilket "späder" ut vektorerna. Jag vill hitta ett sätt att minska dilution, och rensa dessa onödigheter, samt ranka om bättre. Men vet annars inte varför detta gick dåligt...
- Q12 gick bra av slump eftersom det endast stod begreppet jag letade efter, så det fanns inget den kunde "späda ut" vektorn med, alltså ingen mer text. Dock frågade jag denna frågan eftersom deenna sida består till 90% av en bildfigur, som Qwen inte kan läsa, och kan inte få den infon då, alltså vi måste hitta ett sätt att läsa bilder!
**Next:** Nu när vi är klara med iteration 0 finns det oändligt med förbättringar man kan göra. Att ta bort boiler plate känns enkelt, men lär vara olika för alla kurser, så man får hitta ett bra sätt. att batcha embeddings skulle tydligen minska overhead som kan minska tiden drastiskt beroende på hur stor andel av tiden är overhead. Chroma är en vector database, ett annat sätt att lagra och söka vektorer: den påverkar hastighet och skala, inte kvalitet. Jag vill nog helt ärligt fokusera på kvalite nu i början, för det är mycket info som missas från slides pga att bilder inte kan läsas, samt att det är boiler platings som dilutar. Reranking VET jag kommer göra stor skillnad, och är en RAG strategi jag har läst om litegran, och är precis det vi kan behöve för att få upp MRR. också att chunks ska delas upp bättre, typ främst i labbarna där det är kod. att typ varje "metod" delas upp eller något. Kodmedveten chunking liksom. Men helt ärligt vet jag inte exakt vad som behövs mest ju nu, men det känns som bilder är en stor grej som vi behöver kunna läsa, det svåra med det är dock att ibland så vill man kolla på en bild och förstå innebörden, och vet inte hur bra det kommer överföras i "text" mellan MCP server till MCP client. Kanske om det fanns ett sätt för MCP server att även skicka vidare figuren till MCP clienten som sen kan skickas i claude code chatten, om man frågar om typ "kan du skicka bild på figuren om Deadlocks på slide 3" tex. Kanske är för svårt just nu, men något jag tycker hade gjort det trevligt att plugga till. Behöver också göra fler evals!
Dessutom har jag ingen aning om alla html filer följer med i exporten, det borde dem! för jag vill att detta rag systemet ska kunna hämta övergripande info OM kursen. dessa finns oftas som html filer i zippen, och innehåller kurs information, kurs schema och deadlines osv! det är vädligt viktigt att få med det också, så man kan fråga typ "när är inlämning för lab 4" osv.

## 0.13 — Inside the embeddings (`scripts/inspect_embeddings.py`, commit d71ba79)

| What | My prediction | Measured |
|---|---|---|
| "deadlock" vs "dödläge" | 0.97 | 0.615 |
| "deadlock" vs "livelock" | 0.6 | 0.790 |
| "deadlock" vs "banana" | 0.1 | 0.591 |
| "wormhole flow control" vs "chocolate cake recipe" | 0.0001 | 0.419 |
| myL3 p.5 vs p.32 (q04's winner vs the expected page) | 0.4 | 0.827 |
| farthest chunk from myL5 p.15 | 0.3 | 0.164 |
| PCA: variance kept in 2D | 20 % | 18.7 % |
| PCA: dims needed for 50 % | 64 ("avtagande, inte linjär") | 20 (90 %: 149) |

**What I learned (my answers):**
- Golvet för cosinus är inte 0 utan mycket högre, typ 0.4, så det är inte samma skala som 0–1 i princip (anisotropy).
- "deadlock" vs "banana": de är orelaterade, men eftersom det bara är två ord så är det svårt att få ett bra svar.
- PCA: nyttan av fler dimensioner är inte linjär utan avtagande.
- q04: p.5 och p.32 är nästan dubbletter för modellen (0.827), så det var naturligt att p.5 vann.
- In the plot, labs, code and the exam cluster together; lectures spread over the whole plot.

## Predictions for v1 (Claude's estimate, 2026-12-02; check at release)
- MRR 0.47 → ~0.70–0.80 (biggest single gain: Q10 reranking, +15–25 pp); recall@5 0.83 → ~0.90–0.95.
- The baseline overstates quality: with 25–40 eval questions (figures, Canvas pages, code) the baseline numbers will drop.
- Ingest 36 s → ~10–20 s (S1 batching), partly offset by more chunks from Q2.
- Query ~78 ms → ~40 ms without a reranker, but ~200–500 ms with one: v1 will likely be *slower* per query.
