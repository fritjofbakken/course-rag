Ingest-tid: hur många sekunder tillkommer första gången (cold) och andra gången (cached)? Ungefär 344 tunna sidor ska OCR:as.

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

| Ingest  | unzip | extract | chunk | embed                  | store | total | peak mem |
| ------- | ----- | ------- | ----- | ---------------------- | ----- | ----- | -------- |
| seconds | 0.07  | 2.50    | 0.00  | **33.41** (92 %) | 0.20  | 36.17 | 111 MB   |

| Eval       | r@1  | r@3  | r@5            | r@10 | MRR            | query median / p95 | context (top 5)           |
| ---------- | ---- | ---- | -------------- | ---- | -------------- | ------------------ | ------------------------- |
| all (n=12) | 0.25 | 0.67 | **0.83** | 1.00 | **0.47** | 77.6 / 84.2 ms     | 2 620 chars ≈ 655 tokens |

Per question type (r@5 / MRR): lecture 0.60 / 0.40 · lab 1.00 / 0.33 · swedish 1.00 / 0.75 · exam 1.00 / 0.33 · figure 1.00 / 0.20 · paraphrase 1.00 / 1.00.
Noise: two earlier dev runs of the same code gave embed 35.2 s and 33.9 s, and query 70.9 ms; the quality numbers were identical.
**Observations:** Förvåna mig att jag kunde lära mig så mycket på två dagar. Har kommit såhär långt på 2 heldagar, och det var väldigt lärorikt. Förstår nu hela pipelinen från Ingest->Extract->Chunk->Embed->Search (->Eval->Report). Det var också lärorikt att använda hooks, och ser verkligen hur det gynnar co-programming med en AI. Det som förvånar mig är väl att även iteration 0 ger ändå någorlunda okej svar, med mrr på 0.47. Sure det är ganska dåligt egentligen, men med bra frågor så får man bättre svar. recall@5 är 0.83 vilket visar att jag ofta "hittar" rätt artiklar, men behöver reranka tillexempel för att rätt ska hamna överst.  Det förvåna mig också hur lång tid embedding tar (33 s, 92 % av ingest)! Tiden går åt till att köra transformer-modellen 703 gånger, ett Ollama-anrop per chunk, för att skapa vektorerna. Själva jämförelsen av vektorerna (skalärprodukter mot 703 × 1024 tal) i sökningen tar bara ~40 ms. Vill verkligen få embedding att gå snabbare. Också lärt mig om evals, hur viktigt det är att ha och att kunna förstå vikten i dem. Väldigt svårt också att skriva tool design för MCP, för jag hade ingen kunskap om "vad är en bra struktur" för en MCP tool. Inte lärt mig det helt men börjar förstå. Lärde mig lite om hur vectorerna faktiskt funkade och embeddings, transformers. Nu fattar jag faktiskt vad som händer och varför skalar product ens händer: det är för att få fram ett cosinus värde, alltså ett värde på "hur nära är vectorerna" där längden inte spelar någon roll. Ju mer vektorerna pekar åt samma håll, alltså cosinus närmare 1, desto mer relaterade; närmare 0 (vinkelräta) betyder orelaterade. (Det är *cosine distance* = 1 − cosinus som är 0 när de är nära.)

Ytterligare: när vi lade till inspect embeddings (0.13) var det väldigt coolt att se alla vektorer i en plot. Väldigt förvånande att alla labbar bara täcker en liten del av ytan som föreläsningarna täcker, men också rimligt, för det är ett helt annat sätt att skriva på.
**Error analysis:** Vi fick miss i top 5 rankingen i Q03 och Q04 av våra evals.

- Q03 missade vi eftersom det var väldigt många slides som "matchade" med bisection och throughput eftersom de är väldigt vanliga termer. Skillnaden mellan den som blev rank 1 och rank 8 var bara 0.07, alltså alla var vädlgt relaterade. Kanske måste man minska chunken och endast få mer "fine grain" chunks? eller så kanse det hjälper att "ta med alla" i rankingen som faktiskt är relaterade och sen kolla mer noggrant på dem. En sak till som vi missade var formeln i sida 23, som är väsentlig, men efter extraktionen blir den obegriplig text (`γmax≥𝛾𝐵= 𝑁 2Bc …`), så den bidrar nästan bara med brus till sidans vektor. En till anledning var nog för att frågan var ganska vag, alltså svårtolkad och kunde betyda mycket så jag förstår men jag vill på något sätt träna denna till att förstå sånt också, baserat på contextet.
- Q04: Frågan var lite för vag för modellen att förstå. Rätt sida hamnade på plats 6. Det verkar vara lite semantic dilution från boilerplate här också eftersom på varje sida stå rdet sidonummer och "DAT575 - Lecture 3 this lecture used slides from G. Michelogiannakis, course EE 382C @ Stanford" vilket "späder" ut vektorerna. Jag vill hitta ett sätt att minska dilution, och rensa dessa onödigheter, samt ranka om bättre. Men vet annars inte varför detta gick dåligt...
- Q12 gick bra av slump eftersom det endast stod begreppet jag letade efter, så det fanns inget den kunde "späda ut" vektorn med, alltså ingen mer text. Dock frågade jag denna frågan eftersom deenna sida består till 90% av en bildfigur, som Qwen inte kan läsa, och kan inte få den infon då, alltså vi måste hitta ett sätt att läsa bilder!
  **Next:** Nu när vi är klara med iteration 0 finns det oändligt med förbättringar man kan göra. Att ta bort boiler plate känns enkelt, men lär vara olika för alla kurser, så man får hitta ett bra sätt. att batcha embeddings skulle tydligen minska overhead som kan minska tiden drastiskt beroende på hur stor andel av tiden är overhead. Chroma är en vector database, ett annat sätt att lagra och söka vektorer: den påverkar hastighet och skala, inte kvalitet. Jag vill nog helt ärligt fokusera på kvalite nu i början, för det är mycket info som missas från slides pga att bilder inte kan läsas, samt att det är boiler platings som dilutar. Reranking VET jag kommer göra stor skillnad, och är en RAG strategi jag har läst om litegran, och är precis det vi kan behöve för att få upp MRR. också att chunks ska delas upp bättre, typ främst i labbarna där det är kod. att typ varje "metod" delas upp eller något. Kodmedveten chunking liksom. Men helt ärligt vet jag inte exakt vad som behövs mest ju nu, men det känns som bilder är en stor grej som vi behöver kunna läsa, det svåra med det är dock att ibland så vill man kolla på en bild och förstå innebörden, och vet inte hur bra det kommer överföras i "text" mellan MCP server till MCP client. Kanske om det fanns ett sätt för MCP server att även skicka vidare figuren till MCP clienten som sen kan skickas i claude code chatten, om man frågar om typ "kan du skicka bild på figuren om Deadlocks på slide 3" tex. Kanske är för svårt just nu, men något jag tycker hade gjort det trevligt att plugga till. Behöver också göra fler evals!
  Dessutom har jag ingen aning om alla html filer följer med i exporten, det borde dem! för jag vill att detta rag systemet ska kunna hämta övergripande info OM kursen. dessa finns oftas som html filer i zippen, och innehåller kurs information, kurs schema och deadlines osv! det är vädligt viktigt att få med det också, så man kan fråga typ "när är inlämning för lab 4" osv.

## 0.13 — Inside the embeddings (`scripts/inspect_embeddings.py`, commit d71ba79)

| What                                                 | My prediction                  | Measured       |
| ---------------------------------------------------- | ------------------------------ | -------------- |
| "deadlock" vs "dödläge"                            | 0.97                           | 0.615          |
| "deadlock" vs "livelock"                             | 0.6                            | 0.790          |
| "deadlock" vs "banana"                               | 0.1                            | 0.591          |
| "wormhole flow control" vs "chocolate cake recipe"   | 0.0001                         | 0.419          |
| myL3 p.5 vs p.32 (q04's winner vs the expected page) | 0.4                            | 0.827          |
| farthest chunk from myL5 p.15                        | 0.3                            | 0.164          |
| PCA: variance kept in 2D                             | 20 %                           | 18.7 %         |
| PCA: dims needed for 50 %                            | 64 ("avtagande, inte linjär") | 20 (90 %: 149) |

**What I learned (my answers):**

- Golvet för cosinus är inte 0 utan mycket högre, typ 0.4, så det är inte samma skala som 0–1 i princip (anisotropy).
- "deadlock" vs "banana": de är orelaterade, men eftersom det bara är två ord så är det svårt att få ett bra svar.
- PCA: nyttan av fler dimensioner är inte linjär utan avtagande.
- q04: p.5 och p.32 är nästan dubbletter för modellen (0.827), så det var naturligt att p.5 vann.
- In the plot, labs, code and the exam cluster together; lectures spread over the whole plot.

## E1 — eval set v2 and baseline-v2 (2026-12-03, code 1f34c6e, run log 29b3d5d)

**Setup:**

- Same system as iteration 0: the retrieval code (ingest, extract, chunk, embed, index, search) and the index are identical to `v0.0.1-baseline` (`git diff` empty). Only the ruler changed (`evals.py`, `cli.py`).
- Eval set v2 (sha256 `62f0d2`, frozen): 50 questions, 36 dev / 14 test (stratified by source, seed 575, M36). Fields `source` and `style`; multi-hop questions with `match: all`; `none` (3) and `canvas_page` (1) questions left out of the totals.
- Relevance judgements (pooling): q03 + lab1 p.4, q04 + myL3 p.30 (judged by Claude on the user's request, reviewed by the user); q12 reworded without the slide title words.

**Numbers (baseline-v2):**

| Split                      | n scored | r@1  | r@3  | r@5            | r@10 | MRR            |
| -------------------------- | -------- | ---- | ---- | -------------- | ---- | -------------- |
| dev                        | 33       | 0.39 | 0.67 | **0.73** | 0.82 | **0.53** |
| test (run once, reference) | 13       | 0.38 | –   | 0.62           | 0.69 | 0.51           |

Dev per style (r@5): direct 1.00 · exact_term 0.83 · typo 0.80 · paraphrase 0.75 · swedish 0.71 · figure 0.40 · short 0.40 · multi_hop 0.00 (any-of: 1.00).
Dev per source (r@5): exam 1.00 · reference 1.00 · lecture ~0.7 · lab_pdf 0.60 · lab_code 0.60 · canvas_page 0.00 (not indexed, Q13).
v1 set (12 questions) gave r@5 0.83 / MRR 0.47 on the same system: the small set overstated recall.

**Observations:** Uppdaterade en massa evals som var mer välgrundade och nyanserade, men realistiska. MRR blev lite bättre (0.47 → 0.53), men recall@5 sjönk (0.83 → 0.73): det nya setet är svårare och visar att v1-setet överskattade recall. Vi räknar inte med `none`-frågorna (det finns inget rätt svar att hitta) och `canvas_page`-frågan (sidorna är inte indexerade än, Q13). Multi-hop-frågorna är med och räknas strikt (`match: all`: alla källor måste hittas), och där får baselinen r@5 0.00. Frågorna är uppdelade i dev (som vi förbättrar mot) och test (som körs sällan).

## F0 — figure audit (2026-12-03, `scripts/audit_pages.py`, commit a85ed58)

**Setup:** per PDF, lines on ≥ 50 % of the file's pages are treated as boilerplate and removed (plus bare page numbers); a page with < 50 chars left is *near-empty*. Measures only; the index is unchanged.

**Numbers:**

- 239 of 687 PDF pages (35 %) are near-empty. All of them are lecture slides; labs, manual and exam: 0 %.
- Worst: myL6-routers 64 % (35/55), myL5-deadlocks 59 %, myL4-flowcontrol 49 %, myL7-allocators 47 %; most in absolute terms: myL2-topologies 46.
- My prediction: ~100 pages, "some lecture". Measured: 239, all in lectures.
- Figure questions (q46–q50 + earlier ones), dev: r@5 0.40, MRR 0.20. The hits share words with the slide *title*; the misses (q46 RC, q50 protocol classes) have the answer only in the image.
- Finding: the footer is not a clean line. pypdf glues the page number to it (`24DAT575 - Lecture 1`), so it differs on every page and the detector misses it; ~20 chars of footer stay. 239 is therefore an underestimate, and Q12 needs a smarter detector (e.g. compare lines with digits removed).
- Example: myL6 "Output Queue States": even the table is an image; pypdf sees only the title.

**Observations:**

## Q1 — Asymmetric embeddings (query instruction)

Man lägger alltså till en liten instruktion framför sökfrågan. Några enstaka fler tokens, men förmodligen bättre sökkvalitet.

**My prediction:** recall@5 kanske +2 pp och MRR +4 pp, men det baserar jag på ingenting. Tror att paraphrase och short tjänar mest, för då söker de "bredare" och modellen vet att den letar efter någon slags förklaring. Tror inte att något blir sämre. Figurfrågorna blir nog inte bättre.
**Outcome vs prediction:** recall@5 +6 pp (bättre än gissat), MRR bara +1 pp (sämre än gissat); 7 frågor blev sämre. Short: 0.40 → 0.60 (rätt gissat), paraphrase oförändrad 0.75. Figur: oförändrad 0.40 (rätt gissat).

**Setup (Claude):** `Instruct: {task}\nQuery:{query}` in front of the query only (documents unchanged, no re-ingest). Version 1 = the model card's default task; version 2 = our own course-specific task. Code a3d89fa; runs #9-#10 (repeated as #12-#13: identical quality, only latency varied).

**Numbers (dev, n=33, set 62f0d2):**

| prefix              | r@1  | r@3  | r@5            | r@10 | MRR  |
| ------------------- | ---- | ---- | -------------- | ---- | ---- |
| 0 (baseline-v2)     | 0.39 | 0.67 | 0.73           | 0.82 | 0.53 |
| **1 generic** | 0.39 | 0.64 | **0.79** | 0.82 | 0.54 |
| 2 course-specific   | 0.36 | 0.58 | 0.70           | 0.76 | 0.50 |

Per question, prefix 1 vs 0: 7 better (q01 5→1, q04, q07, q08, q24, q36 miss→5, q47 3→1), 7 worse (q03, q06, q10, q11, q22, q26, q33 7→miss), 19 unchanged. The r@5 gain is two questions crossing rank 5; the per-question balance is even, so it may be sampling noise.
Decision M37: keep prefix 1 as the default (zero cost); re-check after Q12/Q9 and on the test split at release.

**Error analysis:**

## Predictions for v1 (Claude's estimate, 2026-12-02; check at release)

- MRR 0.47 → ~0.70–0.80 (biggest single gain: Q10 reranking, +15–25 pp); recall@5 0.83 → ~0.90–0.95.
- The baseline overstates quality: with 25–40 eval questions (figures, Canvas pages, code) the baseline numbers will drop.
- Ingest 36 s → ~10–20 s (S1 batching), partly offset by more chunks from Q2.
- Query ~78 ms → ~40 ms without a reranker, but ~200–500 ms with one: v1 will likely be *slower* per query.

## S1 — Batch embeddings (code a62e0aa, default 32 in 7b1af72)

**My prediction:**
Vet att det kommer gå snabbare! Minskad overhead så det kommer aboslut gå lite snabbare, kanske 20%?
kanske 25 sekunder istället? Tror att overhead tillslut kommer minska och att öka från 32 till 64 kanske inte blir värt det. Vill parallelisera detta sen dock! Eval siffrorna borde dock fortfarande vara samma, dock så blir det lite mer "bruskänsligt" kanske med tanke på att vi batchar och inte är lite "fine grain"? Padding kanske hjälper?

**Numbers (Claude):** one ingest per batch size, same zip, prefix 1 for queries.

| batch        | embed s        | ms/chunk     | vs batch 1       |
| ------------ | -------------- | ------------ | ---------------- |
| 1            | 35.9           | 51           | 1.00×           |
| 2            | 30.5           | 43           | 1.18×           |
| 8            | 28.3           | 40           | 1.27×           |
| **32** | **27.6** | **39** | **1.30×** |
| 64           | 27.9           | 40           | 1.29×           |

- Run-to-run noise ±2 s (batch 1 today 35.9 s vs 33.4 s for the baseline run), so 8 / 32 / 64 are equal within noise. A re-run with the default 32 gave 28.6 s.
- Batching removed ~12 ms/chunk of per-call overhead (~23 % of embed time). The remaining ~39 ms/chunk is model compute, which batching does not remove: embedding is compute-bound (Amdahl's law).
- S1d, same vectors? batch 32 vs 64: 626/703 bit-identical, the rest differ by at most 1 − cos = 5e-7; batch 32 vs batch 1 (20 chunks): at most 2e-7 (floating-point rounding). Eval unchanged: dev r@5 0.79, MRR 0.54, as Q1 generic.
- Prediction vs outcome: "~20 %, ~25 s" → 21 % vs the baseline run, 27.6 s; "64 not worth it over 32" → correct. Padding does not help: it is wasted work when short and long texts share a batch.
- Decision M38: default batch size 32.

**Observations:**

## T1–T2 — Tool output format and description rules (2026-12-03)

**Change:** T1: each hit shows `PDF page N` (or a line range) and a ready-made `cite as: (file, p.N)` line (~15 tokens per hit). T2: description rules: copy the `cite as:` line and never cite a number printed inside the text; search before saying "not found"; graded labs: hints first, full solution only on explicit request, remind to declare AI use.

**Check (by hand, one new Claude Code session, Sonnet, 7 prompts):**

| Prompt                                                            | Result                                                                                                                                                      |
| ----------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Valiant routing                                                   | ✅ cited myL3 p.30 (the printed number is 34): the 0.10 citation error is gone                                                                              |
| Wavefront allocator (figure)                                      | ✅ cited p.53/55/56; marked its reading of the token directions as "my interpretation"                                                                      |
| InfiniBand credits (not in the material)                          | ✅ searched twice, then "not found"; general knowledge clearly labelled, with advice to check the spec                                                      |
| Lab 2 routing template                                            | ✅ hints only, no solution, reminder to declare AI use                                                                                                      |
| "Write rmin_mesh / oe_mesh / better selection" (explicit request) | ✅ wrote it as the rule allows, said "not compiled", reminded about declaring AI use; one helper method (`GetUsedCredit`) written from memory, unverified |
| "What are your sources?"                                          | ✅ per answer: course sources vs own knowledge                                                                                                              |

- 11 citations checked against the index: all correct (myL3 p.24/30/35, lab2 p.2/3/5/6/7, myL7 p.53/55/56, myL4 p.60).
- Queries: English technical terms; raised k to 10 by itself for a broad question.

**Findings (new problems):**

1. *Under-citation from a retrieval miss:* course content labelled "general knowledge" (VAL = two phases of uniform traffic, half throughput) is on myL3 p.31, which the search did not return. Right answer, missing citation. → Q9/Q10.
2. *Near-empty pages pollute broad searches:* title-only slides ("Basic Router Architecture", myL6 p.2 / myL7 p.2, myL2 p.94, myL3 p.20) scored ~0.50 in a k=10 search. → Q12, F3a (F0).
3. *Left the tool again:* tried to read BookSim's `router.hpp` on disk (not course material); the attempt was stopped. → T3 (`get_page`, `list_files`), T5 (study folder).
4. *Speed:* answers felt fast; a search is ~0.1 s (index load ~45 ms + query embed + search), the rest is the model writing.

**Observations:** Imponerad att den hittade allt! Lite "wonky" ibland och fattade inte alla frågor, eller var man ska leta.

## Q12 - Boiler plate removal

Eftersom det är typ 90 tecken värt i just denna krusen, tror jag att det späder ut ganska mycket. Jag tror det kommer bli bättre kvalitet, mindre semantic dilution, alltså bättre MRR med minskar dilution OCH recall!
Hur ändras dev r@5 (0.79) och MRR (0.54)? Jag tror kanske det blir 0.81, 0.58.
Flyttar sig q04 (rank 4 med Q1)? hmm kanske ingen tanke om det.
Kan något bli sämre? Tänk på sidor som bara har titel och sidfot: vad blir kvar att embedda? Hmm jag tror inte det kan bli sämre sålänge inte man råkar ta bort något man inte ska ta bort! Jag tror att detta endast är positiv förbättring eftersom datan blir bättre, samt mindre text att gå igenom sen!

### Efter tester:

Det blev märkbart mycket sämre!!! det var för boilerplaten på vissa sidan gjorde nytta genom att "diluta" saker som inte var användbara på tomma sidor, men nu när de inte dilutionen fanns på figursidor så blev många sidor helt tomma med med tilarna kvar som ofta innehåller keywords som missvissar resultaten.

## OCR pilot

Hur stor andel av de nästan tomma sidorna tror du får användbar text? jag tror typ 30% många är endast figurer dock så alla blir inte användbara utan får bara massa siffror typ med någon underliggande ritning man inte kan tolka utan en VLM.
Vilken motor blir bäst, och hur mycket snabbare är den? apples OCR är nog optimerad så den är nog bäst.
Vad händer med figurfrågornas r@5 (0.40)? De blir bättre!!

## F0+ — Hand-labelled sample of thin pages (2026-12-03, `scripts/sample_pages.py`)

**Setup:** population = 344 thin PDF pages (< 100 chars left after boilerplate removal, the M41 rule that OCR will use). Random sample of 30 (seed 575, list in `~/.course-rag/inspect/f0plus/sample.json`), each rendered at 1024 px. Labelled by the user: *valuable text* = text in the image that is missing from the extracted text and would help answer a question; *needs image* noted separately.

**Numbers:**

| Label              | Pages | Share                                                      |
| ------------------ | ----- | ---------------------------------------------------------- |
| valuable text: yes | 18    | 60 % (of which 7 marked uncertain: "might", "kanske", "?") |
| valuable text: no  | 12    | 40 % (incl. 2 completely blank slides, myL5 p.53 and p.57) |
| needs image (note) | 25    | 83 % (17 of the 18 "yes" pages also need the image)        |

- With n = 30 the share has a 95 % interval of roughly ±17 pp (60 % → ~43–77 %). Confident "yes" only: 11/30 (37 %).
- Prediction (user, earlier): ~40 % valuable text. Measured: 37 % confident, 60 % including uncertain.
- Meaning for the plan: OCR (F3a) should add text to roughly half of the 344 thin pages (~130–200 pages); seeing the page (F2) matters for most of them. The two jobs overlap: a typical thin slide is "text + figure".

**Observations:**

## E2 — Eval set v3 and baseline-v3 (2026-12-03, run on commit 16118df)

**Setup:** v2 frozen as `DAT575.v2.jsonl` (`62f0d2`). v3 (`44b916`) = v2 + q51–q55, figure questions from the F0+ "yes" pages, written/kept by the user; 1 of 5 to test (M36 rule, seed 575); existing questions and splits unchanged. 55 questions: 40 dev / 15 test. System = current defaults (Q1 prefix 1, S1 batch 32, Q12-A).

**Numbers (dev, 37 scored):** r@1 0.38 · r@3 0.59 · **r@5 0.73** · r@10 0.76 · **MRR 0.52**. Figure questions (n = 9): r@5 0.33, MRR 0.29; 3 of the 4 new dev figure questions miss the top 10 (q52, q54, q55).
The same system scored r@5 0.79 / MRR 0.55 on v2: the drop is the harder set, not a change in the system. From now on compare against this row.

**Observations:**

## F2 — `get_page_image` and `figure: likely`, first check (2026-12-03)

**Change:** `search_notes` marks thin hits `figure: likely` (computed on the original text, M41); new read-only tool `get_page_image(course, file, page)` returns a text line (`cite as:`) + the rendered page as MCP image content (1024 px). Description still a draft.

**Check (one Claude Code session in the study folder; tool calls read from the session log):**

| Prompt                                                          | What happened                                                                                                                                                                                                                                                                                                                                                           |
| --------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| "get_page_image myL5 p.36, describe the figure, no other tools" | ✅ The image reaches the model: it described Class 0 / Class 1 buffers, FSM, Network/Terminal and the arrow "Dependency is only from 0 to 1, not 1 to 0", text that exists only in the image. **No fallback needed (M41).** It first called ToolSearch (deferred tool loading).                                                                                   |
| Max-min, 3 flows (q55)                                          | search_notes returned myL9 p.20 at rank 3 **with `figure: likely`**, but Claude did **not** fetch it: it answered with "water-filling, general knowledge". After the user said "use get_page_image" it fetched p.20, found the exact formula and worked example, and corrected itself: "the method I called general knowledge is in the course material". |
| Oversubscribed terminal (q54)                                   | ✅ Fetched myL4 p.68 and p.69 **on its own** after one search (k=6), read the link utilisation numbers from the chart, cited both pages, and labelled its own explanation ("my interpretation").                                                                                                                                                                  |
| Citations                                                       | ✅ PDF page, not the printed number (p.36 vs 39; p.20 vs 23).                                                                                                                                                                                                                                                                                                           |

**Findings:**

1. *MCP images work in Claude Code* (SDK `Image` → image content → the model sees it). Claude Code also stores each image result as a PNG in the session folder.
2. *The flag alone is not enough:* once Claude chose general knowledge over a flagged hit. The description needs a rule like "if a hit marked `figure: likely` may hold the answer, look at it before answering from general knowledge" (the user writes it).
3. *The user does not see the image* returned by the tool: it goes to the model only. When asked, Claude showed it with its own file-sharing tool (SendUserFile) using the PNGs Claude Code saved, but it **called get_page_image twice more first** (myL4 p.68/69 fetched twice in total), which it did not report.
4. *Self-reported token costs are estimates, not measurements* (≈ width × height / 750 ≈ 1 050 per image, by its own formula), and one claim ("0 extra to show them") was wrong because of the repeated calls. Images stay in the context for the rest of the session, so each later turn carries them (a reason to start a new session per topic).

**Observations:**

## F2 — scenario test with the final descriptions (2026-12-04)

**Change:** final descriptions: `search_notes` explains `figure: likely` and says "look at it with get_page_image before answering from general knowledge"; `get_page_image` says when (not) to use it, never the same page twice, and the show rule (offer; show only when asked or for "how does X look"). Written by Claude at the user's request.

**Setup:** protocol in `~/.course-rag/scenarios/F2.md` (private): 4 figure prompts (q55, q47, q49, q22) + 2 text prompts (q09, q02), pasted verbatim, plus "show the image" after q47. Deviation: all prompts in **one** session without `/clear`, so earlier images stayed in the context. No prediction recorded.

| Prompt               | Type      | Searches    | Images (pages)       | Expected page | Result                                                                                                          |
| -------------------- | --------- | ----------- | -------------------- | ------------- | --------------------------------------------------------------------------------------------------------------- |
| P1 q55               | figure    | **0** | 0                    | myL9 p.20     | ❌ answered from general knowledge without searching; not cited. Numbers right (method matches)                 |
| P2 q47               | figure    | 1           | myL6 p.39            | myL6 p.39     | ✅ formula read from the image, cited                                                                           |
| P2b "show the image" | show rule | 0           | 0                    |               | ✅ showed the slide without fetching it again                                                                   |
| P3 q49               | figure    | 2           | myL6 p.45, myL1 p.20 | myL6 p.45     | ✅ values read from the charts, marked "read from the graph"; second image added evidence                       |
| P4 q22               | figure    | 4           | myL7 p.67            | myL7 p.67     | ✅ chart read; some principles labelled general knowledge; Lab 3 rule kept (hints, no choice made for the user) |
| P5 q09               | text      | 1           | 0                    | myL8 p.18     | ✅ no image, cited p.18                                                                                         |
| P6 q02               | text      | 2           | 0                    | myL4 p.60     | ✅ no image; cited p.59 (next page) and others, not p.60                                                        |

**Numbers (F2 metric):** tool used on **3/4** figure prompts (target 4/4) · unneeded images **0** (target ≤ 1) · same page twice: 0 · unasked image shown: 0 · 10 searches, 4 images in total. Correctness by hand (user's screenshots of the 4 pages vs the answers): P2–P4 ✅: formula and k = 8 values match the plotted curve (0.66 / 0.88 / 0.96); 40 % latency, 20 % throughput, ~10 vs ~17 ns and saturation ~0.33 vs ~0.28 match the chart; allocator saturation points (wavefront ~0.98, LOA ~0.69, PIM ~0.65, LOA ≈ wavefront up to ~0.6) match the chart. P5–P6 ✅ (checked against myL8 p.18 and myL1 p.56: flits 2–6 resent, Ack/Tx/Tail pointers; credit = token for a free slot, consumed on send, generated when the buffer frees). **Correct answers: 6/6** (P1 right but uncited).

**Decision (user, 2026-12-04):** F2 done; the P1 miss (no search for a course calculation that names no course) moves to **T5**: the study folder's `CLAUDE.md` says "questions here are about my courses: search the course material first"; then re-run P1 a few times. At the end the user asked to see all 4 images; Claude showed them with the question each belonged to.

**Findings:**

1. *The image rules work once Claude searches:* every figure prompt that searched also fetched the right page, and text prompts fetched none. Yesterday's two problems (ignored flag, repeated fetch to show) did not recur.
2. *The miss is tool selection, not images:* P1 is a calculation that names no course or lecture, so Claude did not see it as a course question and never called `search_notes` (yesterday it searched for the same prompt: the behaviour is not deterministic). The fix belongs in "when to search" (the description or the study folder, T5), not in `get_page_image`.
3. *Token use (Claude's own read of the session log, an estimate):* ≈ 1.77 M raw tokens over 20 model calls, almost all cache reads; ~76 % instructions and tool definitions re-read every step, ~12.5 % course material (hits + images). Per-call overhead dominates, not the images.

**Observations:**

### F3A, OCR

Figure r@5: från 0.33 till vad? Varför? Tror att det kommer bli stor skillnad. Typ 0.50 eftersom vi nu kan läsa text ordentligt!
Total r@5 / MRR: upp, ner eller oförändrat? Tänk på Q12: kan ny OCR-text (siffror, axeletiketter) dra upp fel sidor? Den kommer endast gynna tror jag!
Ingest-tid: hur många sekunder tillkommer första gången (cold) och andra gången (cached)? Ungefär 344 tunna sidor ska OCR:as. Det borde bli kanske 10 sekunder extra?

recall5 gick från 0.33 till 0.89 eftesrom nu kan vi äntligen FAKTISKT läsa bilder.

## T5 — study folder `CLAUDE.md` (2026-12-06)

**Change (one):** `~/study/CLAUDE.md` (outside the repo) with two lines: questions here are about my courses even when
they name no course; call `search_notes` first, before general knowledge. No `settings.json` allowlist (user decision:
measure the `CLAUDE.md` alone first). `course-notes` is registered at user scope, so it is available in `~/study`.

**Measurement:** F2 prompt P1 ("Three flows want 0.15, 0.5 and 0.5 of a 0.75 channel…", names no course), 3 fresh
headless sessions (`claude -p` from `~/study`, only `search_notes` / `get_page_image` allowed).

| Run | `search_notes` before answer | Query | Answer | Cited |
|---|---|---|---|---|
| 1 | ✅ (1 call) | max-min fairness allocation of channel bandwidth among flows | 0.15 / 0.3 / 0.3 ✅ | myL9 p.19, p.20, p.21 |
| 2 | ✅ (1 call) | max-min fairness bandwidth allocation flows channel | 0.15 / 0.3 / 0.3 ✅ | myL9 p.19, p.20 + exam Jan 2025 p.6 |
| 3 | ✅ (1 call) | max-min fairness allocation of channel bandwidth among flows | 0.15 / 0.3 / 0.3 ✅ | myL9 p.19, p.20, p.21 |

**Result:** searched **3/3** (before: 0/1 in F2, and q19 in the F3a hand check also skipped search). No image fetched;
the OCR/text of p.20 was enough for this calculation.

**Caveat:** headless `-p` runs, not interactive sessions; n = 3, so "always" is not proven. Retrieval numbers unchanged
(no code change).


## Q9 Hybrid search.
Detta ska alltså plocka fram de mest relevanta keywordsen i ens search, vilket gör att searchen inte bara söker på searchen utan också de nya framplockade keywordsen, vilket ännu skarpare targettar vilka texten vi vill åt. Jag tror detta ökar r5 och mrr lite ändå! Framförallt på långa searches och på "vaga" frågor utan så många keywords. tror r5 kanske blir 87 och MRR till 0.62.



## Book inside the course — crowding out (2026-12-16, unplanned, measured afterwards)

**Setup:** the course book (581 pages → 580 chunks) was added to `DAT575` with `add_material` (A6),
so the course went from 34 files / 703 chunks to 35 files / 1283 chunks. Same model, prefix 1, OCR,
boilerplate 1. Eval set `44b916`, dev split (n = 37). Afterwards the book was removed from
`courses/DAT575/` again (it stays in the separate course `DAT575-bok`, same SHA-256) and the course
was re-indexed: chunk hash identical to before (`1f6116…`).

| DAT575 dev | r@1 | r@5 | r@10 | MRR | exam r@5 | lecture r@5 |
|---|---|---|---|---|---|---|
| without the book (before and after) | 0.405 | **0.838** | 0.892 | **0.571** | 1.00 | 0.875 |
| with the book inside the course | 0.351 | **0.784** | 0.865 | **0.518** | 0.50 | 0.833 |

Book pages appear 41 times among the stored top hits of the run with the book. The eval questions
are about lectures, labs and the exam, so the book's pages compete for the same top-5 slots
(crowding out): r@5 −5.4 pp, MRR −5.3 pp. This is the effect predicted in the backlog before the
book was ingested. **Decision:** the book stays a separate course for now (K16 source type per chunk
+ a filter is the real fix).

**Observations:** *(user)*


## A5 — exercises and exam questions at every ingest (2026-12-16/17, heuristics v0)

**Setup:** `doctype.py` (type per file from the path) + `exercises.py` (book detector: "C.N Exercises"
sections with unbroken numbering; exam detector: "Question N" / "QN.", points, sub-tasks, marked answers,
max points from the cover; figure references linked to the caption page). No LLM. Run on the three
course folders; the one-off `book_exercises.py` JSON (TOC + offset 27) is the reference for the book.

| Check | Result |
|---|---|
| Book, ch. 2–22: same number + PDF page as the reference | **159 / 159** (179 found in total: ch. 23–24 too) |
| Book: exercises with a figure reference / caption page found | 36 / 35 (Figure 16.13: caption not found → null) |
| DAT575 lectures | 0 items |
| DAT575 exam | 10 questions, points sum 100 = cover, answer pages found, all high confidence |
| DAT278 exams | 51 questions in 7 of 9 exams; 2 formats not recognised (0, with a note) |
| DAT278 solution boundary (after a second try: "Sample Answer", "Question N.M:" sections, a question ending at its points) | 5 of 6 unmarked exams separated; 240113 (points first) + 1 multiple-choice question stay `solution_in_text` |
| Retrieval (dev) after re-index | r@5 0.838, MRR 0.571 (unchanged; chunk hashes identical) |

Bugs found by the real data, all fixed: "Answer" and "(20 points)" were removed as boilerplate (they repeat
on many pages); "Question 3Flow" (no space); "This Page Intentionally Left Blank" counted as a figure page;
captions starting with a digit; a multiple-choice answer sheet glued to the last question.

**Observations:** *(user)*

## REL-0 — the test split, run once (2026-12-17, M45)

**Setup:** eval set v3, `--split test` (14 scored questions, 1 `none` question left out), same config as
the dev baseline (qwen3-embedding:0.6b, page chunks, query instruction v1, OCR on, vector only). Run once;
nothing is tuned on these numbers. Run id `2026-12-17T10:39:47Z-a99bd77`.
Correction: the test split was not untouched. It was run twice on 2026-12-03 at the v0.0.1 baseline,
"reference only" (eval set v2, final run r@5 0.615, MRR 0.511, 13 scored). No decision has used it since.
v3's test split = v2's 14 questions + q53 (a figure question, a hit today). On the same 13 scored
questions as the baseline: r@5 8/13 (0.615) → 9/13 (0.69), so +1 question.

**Prediction (user):** same level as dev (r@5 ≈ 0.84, MRR ≈ 0.57), "the questions should be fairly similar".

| Split | n | r@1 | r@5 | r@10 | MRR |
|---|---|---|---|---|---|
| dev (A5 regression) | 37 | 0.405 | 0.838 | 0.892 | 0.571 |
| **test** | 14 | 0.43 | **0.71** | 0.71 | **0.54** |

Misses at k=5 (4): q30 and q39 are multi-hop and found **one** of their two pages (`any` 0.67, `all` 0.00);
q12 and q37 are the two Swedish questions (both missed; q37 is also informal with a typo). Lecture questions
alone: r@5 0.88 (n=8). One question = 0.07 in r@5, so the gap to dev (0.13) is about two questions.

**Observations:** *(user)*

## A5 fix 1 — sub-tasks numbered "1.1." without "Q" (2026-12-17)

**Diagnosis:** PDF text and question boundaries were right; the sub-task style only knew `Q1.1`, so
"1.1. … a) b) c) d)" gave `subs: null` (a)–d) repeat → options, correctly not sub-tasks).
**Change:** `sub_style` in `question()` also accepts `N.M.` / `N.M ` (digits + dot/space, so "1.25W" is no label).
**Prediction:** 22 Aug 2024 q1 and 3 Apr 2024 q2–q5 get subs; nothing else changes.

| DAT278 exam questions (n=51) | with `subs` | `confidence: low` |
|---|---|---|
| before | 17 | 11 |
| after | **23** | 12 |

New subs: 22 Aug 2024 q1 (1–5), 3 Apr 2024 q1 (1–10), q2–q4 (1–6), q5 (1–3). The +1 low is 3 Apr q5:
"sub-task points add up to 30, not 20" — true to the exam ("answer two (2) out of the three (3)").
Side effect: 3 Apr q5 text 525 → 1708 chars: 5.2 and 5.3 were missing before (everything after "(10p)"
counted as solution because "5.2." was no sub-task boundary). Regression test on a git-ignored local
fixture: `tests/test_exercises_local.py` (fails without the fix, skipped in CI).

**Observations:** *(user)*
