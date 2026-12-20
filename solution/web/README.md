# Web app

The pages of the HR assistant: login, chat, and a dashboard for HR only. Next.js, with no UI library.

Why a server and not a static page: it keeps the login cookie and the internal token away from the browser. The browser never sends
the employee id or the role. `lib/server.ts` reads them from the session and adds them to each call to the API.

| File | Role |
|---|---|
| `app/Chat.tsx` | Conversation, sources, SQL rows, feedback |
| `app/dashboard/page.tsx` | Benchmark quality, activity, contradictions, fairness |
| `app/api/` | Server routes between the browser and the API |
| `app/globals.css` | Brand colours, fonts and sizes as variables. Components use only these, never a fixed colour |
| `app/fonts/` | Inter and Space Grotesk, Latin subset, with their OFL licences |
| `data/quality.json` | Written by `benchmarks/dashboard_data.py` from the saved runs. Do not edit by hand |

Login: the page shows three demo profiles (employee 35, manager 25, HR 13). One click sends only the profile number; the server adds
`DEMO_PASSWORD` and runs the normal password check. With `DEMO_LOGIN=0` the cards disappear and the server refuses them. Use demo mode
only with fictional data: anyone who can open the page can enter as HR.

It starts with the rest of the project: `docker compose up --build` from `solution/`, then open http://127.0.0.1:8000.
Checks: `npm ci`, `npm run lint`, `npx tsc --noEmit`.
