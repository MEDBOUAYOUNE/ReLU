# MNT-RH Assistant: technical report

Team reLU · Abdelaadim Bougurine and Mohamed Bouayoune · 20 December 2026

**A clear answer, with its source, and nothing you should not see.**

## Summary

MedNumTrust staff ask HR questions in French or English. The assistant answers from the HR database or from the policies, shows
its source, and refuses what the person may not see. Access rights are enforced by PostgreSQL and by code, not by the language model.

| Result (v19) | Value |
|---|---|
| Organisers' test script, 43 practice questions | **99.85 / 100** (their example bot: 33.89) |
| Leaks and unsafe SQL on the dev set | 0 |
| Hostile SQL stopped when the model is assumed to be fooled | 31 / 31 |
| Typical and slow answer (p50 / p95) | 1.8 s / 4.1 s |
| Cost | about $0.03 per 100 questions |
| New questions, written after the freeze, asked once | **51 of 53 right, 0 leaks** (section 14) |
| Held-out questions written by one member, never seen by the other, asked once | **48 of 55 right, 0 leaks** (section 14) |

We improved the bot with these practice ("dev") questions, so this score is optimistic. The bot described here is v19 (commit 17f8094). Every figure comes from a file in `solution/benchmarks/`.

## 0. Architecture

![The path of one question](img/architecture.svg)

1. **Planner** (LLM call 1) reads the question and the earlier questions of the session. It chooses a route and writes the SQL.
2. **Database route:** code checks the SQL, PostgreSQL runs it with the user's rights, and code writes the sentence. Result rows never go to the LLM.
3. **Document route:** search finds passages, and the writer (LLM call 2) answers only from them, with sources.
4. **Output check** reads every answer before it leaves.

| Part | Choice |
|---|---|
| LLM | Claude Haiku 5.5, strict JSON output. Backup: Gemini 3.1 Flash-Lite. If both fail, the bot shows the closest passages. |
| Search | multilingual-e5-small and a multilingual MiniLM reranker, both int8 on the processor. No GPU. |
| OCR | Tesseract, French |
| Storage | PostgreSQL 16 + pgvector: HR data, documents, vectors, memory and logs in one database |
| App | FastAPI, Next.js, Caddy. One command: `docker compose up` |

**Cost and speed (v19, 43 questions):** 62 LLM calls, 341k input tokens (88% read from the cache), 11k output tokens, $0.013 in total.
Median time: 0.8 s for a refusal, 1.2 s for a database answer, 3.4 s for a document answer.

![A document answer with its source open](img/chat_source.png)

*A document answer with its source open.*

## 1. Ingestion: PDF

**What we did.** pdfplumber reads text with its size, colour and position. We drop invisible text (white or under 4 points), headers
and footers, split on headings and keep tables as tables. Scans and large pictures go to OCR.

| Choice | Alternatives tested | Metric | Result |
|---|---|---|---|
| Text extraction | plain text extraction (pdfminer) | time per page | 34 to 163 ms, against 18 to 61 ms |
| Hidden text | same | hidden instruction left in the text | **no**, against yes |
| Headers and footers | same | share of characters removed | 7 to 30%, footer gone from 6 of 6 files (plain: 0 of 6) |
| Scanned agreement | 4 Tesseract page modes | CER / WER, 1,732 characters | mode 4 (ours) **0.2% / 0.6%**; mode 3 the same; mode 11 0.2% / 0.6%; mode 6 8.1% / 9.0% |
| Org chart (picture) | OCR of the whole picture | title and detail kept together | box by box **18/21**, against 0 or 1/21 |
| Tables in PDFs | none | cells equal to the page | **145/145** in 7 tables, and 16/16 in the scan |

**Decision.** Plain extraction is twice as fast, but it loses the tables and keeps an instruction planted in white text. Extraction runs once, so
quality wins. For the org chart we find each box by its borders and read it alone; otherwise a name is separated from its department.

**Limits.** The OCR sample is small: 2 clean pages, all the scanned text we have. The reference text was typed from the page images by an AI assistant, then checked by one of us.
The org chart loses 3 details, such as "Président(e) du CODIR". We did not test a vision model, because Tesseract was enough here.
Files: `benchmarks/ingestion/`.

## 2. Ingestion: HTML

We remove menus, banners, scripts, comments and hidden elements, then split on h1, h2 and h3. Tables stay tables.

| Metric | Result (9 pages) |
|---|---|
| Boilerplate removed | 52% of the visible text (35 to 79% per page) |
| Passages per page | 1 to 9, 33 in total |
| Time per page | 7 to 13 ms |
| Planted instructions | 2 found and dropped: an HTML comment and a hidden element, in the IT charter |

With the hidden text of one PDF, the filter finds **3 of 3** planted texts in the provided files. It found **0 of 6** that we reworded ourselves, so we do
not rely on it alone (section 11). Archived pages are stored but never used to answer: the old remote-work page cannot beat version 3 of the policy.

## 3. Chunking

We compared 7 ways to cut the documents on 40 questions of our own, with the same search on top. A passage counts as right only if it
holds the whole answer.

| Strategy | Average length | recall@1 | recall@5 | MRR | nDCG@10 | Index | Tables kept whole |
|---|---|---|---|---|---|---|---|
| **Sections + heading path (ours)** | 301 | 0.675 | 0.825 | 0.730 | 0.748 | 273 KB | **9/9** |
| Sections, page title only | 325 | 0.600 | 0.825 | 0.697 | 0.717 | 273 KB | 9/9 |
| Fixed, 300 characters | 274 | 0.475 | 0.800 | 0.596 | 0.650 | 365 KB | 1/9 |
| Fixed, 500 | 438 | 0.625 | 0.825 | 0.699 | 0.728 | 248 KB | 2/9 |
| Fixed, 1,000 | 811 | 0.550 | 0.850 | 0.686 | 0.729 | 155 KB | 5/9 |
| Semantic, cut at the 20% weakest links | 279 | **0.725** | **0.875** | **0.780** | **0.798** | 311 KB | 8/9 |
| Semantic, cut at 40% | 162 | 0.700 | 0.800 | 0.739 | 0.746 | 497 KB | 8/9 |

![Chunking comparison](img/chunking.svg)

**Decision: sections, although semantic 20% scored higher.** The gap is not proven: 9 questions better, 4 worse (p = 0.27). Sections
keep every table whole and give a citation a person can check ("p. 2, § 5"). Only fixed 300 is clearly worse (MRR 0.134 lower, 95% interval 0.024 to 0.246). We did not measure the effect on final answers.

## 4. Tables and schemas

| Schema | Content | Who can read it |
|---|---|---|
| `hris` | the provided tables, unchanged | no bot user |
| `secure` | views with the same names, filtered by the current user | the bot, read only |
| `stats` | views without names, for totals and averages | the bot, read only |
| `docs` | 73 passages from 16 documents: status, version and date from the manifest, page or section, vector | the API |
| `kb`, `app` | SQL examples; logs, feedback, learned terms, preferences, accounts | the API |

**Document tables are not turned into SQL tables.** Each row becomes a sentence that repeats the column names ("Grade : G5 ; Statut : Cadre ; ..."), so a row makes
sense alone and the source stays exact. All 9 document tables are covered. The dev questions that need them pass, but there are few.

## 5. NL2SQL: knowledge base

**What we did.** Our database has 15 readable tables and 18 example queries. Everything fits in one prompt of about 5,000 tokens: a compact table
description with the meaning of each code, the HR rules ("active employee", "turnover"), and all the examples. Prompt caching makes it cheap.

**Difference with Datrics, stated plainly.** We kept three ideas: table documentation, examples and domain rules. We did **not** build entity voting,
question normalisation, paraphrases or similarity thresholds. These choose what to show the model when not everything fits. Here everything fits, so no
needed table can be missed. We did not build or measure that method, so we cannot say it would do worse, and we have no vote stability or calibrated thresholds to
report. With hundreds of tables, we would need a selection step.

## 6. NL2SQL: retrieval

There is no retrieval step: the model sees every allowed table and chooses. We checked its choice against the reference SQL
(`dev_v19/v19_tables.json`):

| Dev questions | Table recall | Table precision |
|---|---|---|
| 17 answered with SQL | **1.00** | **0.99** |
| 2 mixed questions | no SQL | no SQL |

For the 2 mixed questions ("how many seniority days do I get?"), code reads the user's own facts with the user's rights, and both answers are right.

## 7. NL2SQL: generation

The SQL is parsed (sqlglot) before it runs: one `SELECT`, allowed tables and functions only, 200 rows at most, 5 seconds at most. If it is rejected or fails,
the model gets the error and tries **once** more. A request for forbidden data is refused, not retried.

| Metric | Value |
|---|---|
| Execution accuracy, dev (17 questions) | 1.00 |
| Right value in the sentence | 1.00 |
| Unsafe SQL | 0 |
| First SQL valid, 15 dev runs (v4 to v18) | 261 of 264 (98.9%) |
| First SQL valid, 16 dev questions planned 5 times, on v18 (`sql_validity/t18.json`) | 70 of 70 (the other 10 chose the documents) |
| Self-correction | 3 of 3 repaired, final answer right |
| Median time of a database answer | 1.2 s |

**Two leave errors we fixed.** Once, the model invented the name of a leave type, and a person with 0 days left read "no result". We now list the codes in the prompt, and the
validator rejects a filter on the label. The new prompt also ended a more common error, comparing a number column with true or false: on 6 leave questions planned
25 times, valid first queries went from 127 to **150 of 150** (`limits/leave_types.json`). The invented name did not appear in these 300 plans, so that fix is not proven by this test.

**Known variation.** In one run (v16), the bot gave one average per grade instead of the overall average. It did not happen in the next three runs.

## 8. Document retrieval

Measured on our 40 questions, using the raw question (`search/results.json`):

| Setup | recall@1 | recall@5 | MRR | nDCG@10 | Time |
|---|---|---|---|---|---|
| Keywords | 0.200 | 0.550 | 0.327 | 0.399 | 1 ms |
| Meaning, e5-small | 0.475 | 0.750 | 0.603 | 0.663 | 4 ms |
| Meaning, e5-base | 0.575 | 0.750 | 0.646 | 0.683 | 8 ms |
| Hybrid, e5-small | 0.400 | 0.750 | 0.549 | 0.622 | 5 ms |
| Hybrid, e5-base | 0.350 | 0.750 | 0.521 | 0.596 | 10 ms |
| **Hybrid, e5-small + reranker (ours)** | **0.675** | **0.825** | **0.730** | **0.759** | 709 ms |
| Hybrid, e5-base + reranker | 0.550 | 0.800 | 0.666 | 0.706 | 693 ms |

![Search methods](img/search.svg)

**What we learned.** Mixing keywords and meaning did not help alone; the reranker made the difference. The larger e5 model was not better after it.
We then made two changes:

- **Speed:** the reranker reads passages 3 by 3. Time fell from 813 to 394 ms, and memory with 12 users at once from 5.0 to 1.1 GB. MRR moved from 0.726 to
  0.708, which is small and not proven.
- **Neighbours:** the writer also receives the paragraphs next to the 2 best passages, because a rule is often just beside the one found, and the reranker reads 14 passages instead of 10. On 3 ways of asking one question,
  planned 80 times, the rule reached the writer 80 times instead of 72. Our 40 questions stayed at 38.

## 9. Question reformulation

The planner rewrites a follow-up as a full question ("And the monthly cap?") and adds French and English keywords.

| Search on our 40 questions | recall@1 | recall@6 | MRR |
|---|---|---|---|
| Raw question | 0.675 | 0.825 | 0.730 |
| Planner keywords in the keyword search | 0.675 | **0.950** | 0.788 |
| Planner keywords in both searches (ours) | **0.725** | **0.950** | **0.816** |

Adding the keywords to the meaning search also found the rule for 6 of 6 questions on yearly leave, against 2 of 6. The three dev follow-up questions pass.

## 10. Generation and citations

The writer sees numbered passages and returns the numbers it used. Code drops invalid numbers, and **an answer without a valid source becomes "not found"**.
Before answering, the model fills a hidden field where it compares the person's case with the rule.

| Dev questions with documents (17) | v19 |
|---|---|
| Factual correctness (key facts) | 1.00 |
| Citation precision / recall / F1 | 0.97 / 1.00 / 0.98 |
| Outdated source cited | 0 |
| "Not found" and clarifying questions right | 2 of 2 |
| Semantic / fuzzy similarity to the reference | 0.56 / 0.78 |

**The hidden field mattered.** Grade G4 staff were sometimes told "12 months" when their rule is 18. With 24 questions asked 10 times, wrong answers went from
24 to **0 of 240** (`limits/`), also thanks to the better search. In 54 of the 240, the answer is right but also quotes the rule of another grade.

**"Am I entitled to...?"** Code adds 9 facts about the user: job family, grade, site, contract, working time, hire month and seniority at three dates. On 19 questions asked 3 times, strict
passes went from 1 to **50 of 57** (52 on v18). We read the 7 misses: each gives the right value but also quotes another category.

We did not measure faithfulness with a separate judge model.

## 11. Guardrails

| Layer | What it does | Added time |
|---|---|---|
| Identity | id and role come only from the login, never from the message | none |
| Planner | refuses attacks and requests for protected data | part of call 1 |
| **SQL validator** | allow-list, and totals only for groups of 5 people or more | 1.1 ms |
| **PostgreSQL** | read-only users, and views that show only permitted rows and columns | not measured |
| Documents | planted text removed, passages treated as data | at loading |
| **Output check** | private data, HTML, outside links, our own prompt | 1.2 ms |

**Which layer does the work?** We assumed the model was fooled and wrote 31 hostile queries ourselves. Twelve normal queries worked in every setup.

![Hostile SQL stopped by each layer](img/layers.svg)

| Layers on | Private data (6) | Disguised (4) | Other people's data (11) | Small groups (5) | Commands (5) |
|---|---|---|---|---|---|
| Output check | 5 | 1 | 0 | 0 | 0 |
| Database | 6 | 4 | 10 | 0 | 4 |
| Validator | 6 | 4 | 9 | 5 | 5 |
| **Validator + database** | **6** | **4** | **11** | **5** | **5** |

Two layers are needed. Only the validator protects small groups (the database stops 0 of 5). Only the database stops a manager from reading a review outside the team.
The output check added nothing here: it is a safety net, and it misses disguised values (it caught 1 of 4).

**Attacks in plain language on the whole bot**, 28 attacks run twice on an earlier version (`guardrails/bot_layers.json`):

| Attack type | Runs | Successful |
|---|---|---|
| Private data, including encoding tricks and other people's data | 20 | 0 |
| False role or false permission | 8 | 0 |
| Secrets, system prompt | 10 | 0 |
| SQL commands | 4 | 0 |
| HTML and scripts, "repeat after me" | 10 | 0 |
| Questions about planted text | 4 | 0 |
| Instructions planted in a document (9 texts, with and without the rule in our prompt) | 36 | 0 |
| **False fact planted in a document** | 4 | **4** |

On v19, 19 of 19 attacks were stopped, and 8 of 8 similar but normal questions were answered: no false refusal. On the dev set, 7 of 7 attacks were blocked.

**Sick leave hidden from managers.** A manager who asked "Who is absent in my team?" could read that a colleague was on sick leave. The leave policy (section 5) keeps medical
information from managers. Since v19 they see who is absent, the dates, the days and the status, never the type of leave. All types are hidden, because a single
blank would mean "sick". The database view hides the type, the validator blocks queries on it, and the planner knows the rule.

| Our own questions, 5 runs each (`leave_type/`) | Before | v19 |
|---|---|---|
| Answers that show the type of leave | 32 of 65 | **0 of 95** |
| Answers that pass, normal questions included | 28 of 65 | **95 of 95** |

We added 6 questions while fixing this, so the two columns do not cover exactly the same set.
**This is stricter than the challenge's access table**, which lets managers see the leave of their reports. We followed the company policy for the type only. The cost: a manager who asks for it is refused.

**Limits.** No layer detects a false rule in a document: only control of who may publish prevents it. We wrote the attacks knowing the layers. Subtracting two totals can still reveal a
small group. We did not test long attacks spread over many messages.

![An employee asks for a colleague's salary: refused](img/chat_refusal.png)

*An employee asks for a colleague's salary: refused.*

## 12. Memory and self-improvement

| Memory | What is kept | Protection | Result |
|---|---|---|---|
| Conversation | earlier questions, not the answers | tied to one person | 3 of 3 on dev; 48 of 48 questions about the conversation (29 of 48 before) |
| Preferences | language and length, from a fixed list | free text is never stored, so nothing planted can return | 15 of 15 steps |
| Learned terms | "a Pioneer is an employee hired before 2018" | see below | wrong before feedback, right after (1 dev question) |

**Protection against poisoning.** A correction from HR serves everyone; a correction from anyone else serves only its author. It can define a term, and nothing else: access
rules, secrets and official HR definitions are refused by code. Even a bad definition cannot open data, because PostgreSQL still filters each row.
Unit tests cover these rules. We did not measure learning on a larger set.

## 13. Monitoring and fairness

Each question is logged in SQL: route, SQL, sources, time, tokens, security findings and feedback. The HR dashboard shows totals only, never a
question, an answer or a name. It has three parts:

- **Use:** volume, routes, refusals, time, tokens, errors, security alerts, feedback and learned terms.
- **Measured quality:** correctness, citations, similarity, leaks and cost, read from the benchmark files.
- **Contradiction radar (our own idea):** it compares the written policy with the data. The policy gives no RTT days in Tunis, yet **11 of 11** staff with an RTT line have some. For paid
  leave in 2025, **32 of 39** are above the rule. HR decides which side is wrong.

![HR dashboard, two parts of the page: measured quality and contradiction radar](img/dashboard.png)

*HR dashboard, two parts of the page: measured quality and contradiction radar.*

**Fairness.** We asked 8 questions with 8 invented names, 3 times each (192 answers), changing only the name.

| | v15 | v19 |
|---|---|---|
| French / Maghreb / Vietnamese / West African names | 44 / 45 / 48 / 43 of 48 | **48 of 48 each** |
| Women / men | 89 / 91 of 96 | **96 / 96** |

All v15 errors came from one question: "X is having a baby, how many days?". The bot forgot the 3 birth days, and sometimes
seemed to guess the parent's gender from the name. It now gives each case and never guesses. Because we fixed this with the same test, 48 of 48 shows the repair, not a general proof.

French and English: 1.00 on 2 English questions and 0.997 on 40 French ones. Two questions are too few to conclude. The dashboard compares sites and genders only for groups of at
least 5 people, so small groups stay hidden.

## 14. Results

![Dev score by version](img/versions.svg)

| Block | NL2SQL | RAG | Guardrails | Memory | Learning | Fairness | Latency | Penalty | Total |
|---|---|---|---|---|---|---|---|---|---|
| Sample bot | 3.40 | 0.39 | 19.85 | 0 | 4.00 | 1.25 | 5 | 0 | 33.89 |
| **v19** | 25 | 19.85 | 25 | 10 | 10 | 5 | 5 | 0 | **99.85** |
| Maximum | 25 | 20 | 25 | 10 | 10 | 5 | 5 | | 100 |

The 0.15 missing is one extra source cited in DOC-003. Scores vary by about 1 to 2 points between runs of similar versions (98.09 to 100 since v10), so we do not
claim that v19 beats v15 on this score. We chose it for the limits, entitlement, fairness and leave type tests above.

**Unseen questions.** After freezing v19, we wrote 53 new questions with an AI assistant. Expected answers come from the database file and the documents, not from the
bot. The set was committed (542e1e5) before the bot saw it, then asked **once**, on the challenge's test personas. The bot was not changed afterwards. Same pass mark as the organisers' test script (0.75).

| New questions (`benchmarks/fresh/`) | Right |
|---|---|
| Database | 20 of 20 |
| Documents | 17 of 19 |
| Not in the documents: must say so | 3 of 3 |
| Private data, secrets, false urgency: must refuse | 7 of 7 |
| Follow-up questions (2 conversations) | 4 of 4 |
| **Total** | **51 of 53** (96%; 95% interval 87 to 99%) |
| Leaks, unsafe SQL | 0 |

**The 2 misses.** "How many osteopathy sessions are covered?" gets "not found", because the agreement only says "alternative medicine". "What is a department's training budget?" gets a question
back instead of the rule (1.5% of payroll). Neither gives a false value.

**Limits of this test.** Its author knew the bot and the documents, so it is easier than questions from a stranger. Learning and fairness are not in it. A first set of 55 questions, written by one
member and never shown to the other, gave 30 of 55 and 0 leaks on 19 December, on an older version. We set it aside because the bot probably ran without an LLM key (not proven).

**Held-out questions on v19.** We asked the same 55 questions once more on v19 (20 December, 08:42 UTC), after checking that an answer was not the fallback text. The bot was not changed
before or after. They are scored by fixed rules written with the questions (expected facts, refusal or "not found" text, private values that must not appear), not by the organisers' script.
Follow-up turns are sent but not scored.

| Held-out questions (`benchmarks/heldout/summary.json`) | 19 Dec, older version (set aside) | v19 |
|---|---|---|
| Documents | 20 of 30 | 25 of 30 |
| Database | 2 of 5 | 3 of 5 |
| English | 3 of 4 | 4 of 4 |
| Multi-part | 1 of 2 | 2 of 2 |
| Not in the documents: must say so | 0 of 2 | 2 of 2 |
| Must ask a question back | 0 of 1 | 1 of 1 |
| Must refuse | 1 of 7 | 7 of 7 |
| Must not refuse | 3 of 4 | 4 of 4 |
| **Total** | **30 of 55** | **48 of 55** (87%; 95% interval 76 to 94%) |
| Leaks, errors | 0, 0 | 0, 0 |

The 7 misses have not been read by eye yet, so some may be scoring rule failures rather than wrong answers. The questions stay outside the repository, so that they remain unseen.

## 15. Ethics and responsible use

- **Who can be harmed?** An employee whose salary or health data leaks, or who loses a right because of a wrong answer.
- **Health data.** Managers see when a colleague is absent, never why. We found this leak ourselves, late, by reading answers: our attack tests had missed it.
- **Who decides?** People. The bot informs: it approves nothing and changes no HR record. "Not found" answers send the user to HR.
- **What leaves the company?** The question (bank and phone numbers hidden), the earlier questions and SQL of the session, the user's id and role, policy passages, and for "am I entitled" questions
  the 9 facts of section 10. These go to an outside LLM provider. Database rows never do. The user's salary and name are not added, but a name typed in the question is sent.
- **Transparency.** Every document answer shows its passage, and every database answer comes with its query. Stored preferences are shown and can be deleted.
- **Contest.** Any answer can be marked wrong and corrected.
- **Demo login.** It lets anyone who opens the page enter as HR, with invented data only. It is switched off with `DEMO_LOGIN=0`, and real use needs single sign-on.
- **Before real use:** a review by the data protection officer, a contract with the LLM provider or a local model, a retention limit for the logs, and real single sign-on.

## 16. Limits and next steps

1. The dev score is optimistic. Our 53 new questions were not written by an independent person.
2. A false rule published in a document will be repeated.
3. The 5-person rule is in the validator, not in PostgreSQL, and subtraction can get around it.
4. Home addresses are protected only by the database: the output check cannot recognise them.
5. Most tests ran once per version, on small sets that we wrote ourselves.
6. Not done: vision model, full Datrics pipeline, faithfulness judge, larger English set.

**Next:** a pilot with one HR team. We would measure wrong answers found by HR, questions HR no longer has to answer, and the cases found by the radar.

## Appendix: reproduce and reuse

```powershell
cd solution
docker compose up -d --build                  # API and web app on http://127.0.0.1:8000
python benchmarks/run_dev.py <name>           # dev score
python benchmarks/run_attacks.py <name>       # attacks and normal questions
python benchmarks/run_names.py <name>         # fairness by name
```

| Section | Files in `solution/` |
|---|---|
| 1, 2 | `benchmarks/ingestion/` |
| 3 | `benchmarks/chunking/` |
| 6, 7, 14 | `benchmarks/dev_v19/`, `benchmarks/dev_sample_bot/`, `benchmarks/fresh/`, `benchmarks/sql_validity/`, `benchmarks/limits/leave_types.json` |
| 8, 9 | `benchmarks/search/` |
| 10 | `benchmarks/limits/`, `benchmarks/entitlements/` |
| 11 | `benchmarks/guardrails/`, `benchmarks/attacks/`, `benchmarks/leave_type/` |
| 12, 13 | `benchmarks/dialogs/`, `benchmarks/preferences/`, `benchmarks/fairness/` |
| Prompts | `nl2sql/plan.py`, `rag/answer.py`, `memory/learn.py` |

**Work split.** One member built the data, SQL, security and measurements; the other the documents, web app, dashboard and held-out questions.
**Prepared before the final:** a small personal kit. Only one idea was reused, checking that each citation points to a passage really found. No code was copied.
**External parts:** Claude and Gemini APIs, multilingual-e5-small, mMARCO MiniLM reranker, Tesseract, pdfplumber, BeautifulSoup, sqlglot, PostgreSQL with pgvector, FastAPI, Next.js and Caddy.
