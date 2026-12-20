# MNT-RH Assistant (team reLU)

An HR assistant that answers from the HR database and the policies, shows its source, and refuses what the person may not see.

**Report:** [docs/REPORT.pdf](docs/REPORT.pdf) (same text in [docs/REPORT.md](docs/REPORT.md))

## Start

You need Docker and an internet connection. The first build downloads the models and takes 15 to 20 minutes, more on a slow connection.

```
cd solution
cp .env.example .env        # then write ANTHROPIC_API_KEY (or LLM_API_KEY for Gemini) in .env
docker compose up --build
```

If a download fails, run the last command again: Docker keeps the steps that are finished.

Everything is on http://127.0.0.1:8000. Without a key the bot still starts, but it only shows the closest passages.

- **Web app:** choose Employé, Manager or Admin RH on the login page. The dashboard is for Admin RH.
- **API:** `POST /chat` and `POST /feedback`, in the format of the challenge README.
- `DEMO_LOGIN=0` in `.env` turns off the one-click profiles.

## Where things are

| Folder | Content |
|---|---|
| `bot.py`, `llm.py` | The path of one question, and the calls to the language model |
| `api/` | `/chat`, `/feedback`, logins, dashboard figures |
| `nl2sql/` | Planner, HR rules and example queries |
| `rag/`, `ingestion/` | Document search and citations; PDF, HTML and OCR reading |
| `guardrails/`, `db/` | SQL validator, output check; database views and rights |
| `memory/` | Conversation, preferences, terms learned from feedback |
| `web/` | Web app and dashboard |
| `benchmarks/`, `tests/` | Every measurement quoted in the report; automatic tests |
