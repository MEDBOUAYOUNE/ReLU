# Web app

The pages of the HR assistant: login, chat, and a dashboard for HR only. Next.js, Tailwind CSS and a few
shadcn/ui components (Radix), restyled with our own tokens.

Why a server and not a static page: it keeps the login cookie and the internal token away from the browser. The browser never sends
the employee id or the role. `lib/server.ts` reads them from the session and adds them to each call to the API.

| File | Role |
|---|---|
| `app/Chat.tsx` | Conversation: history, sending, feedback |
| `components/chat/` | Bubbles, source chip, refusal card, badges, composer, feedback |
| `components/ui/` | shadcn/ui components, only those we use |
| `lib/i18n.ts` | Every French text of the chat |
| `app/design/` | Every component in light and dark, with invented content: http://127.0.0.1:8000/design |
| `app/dashboard/page.tsx` | Benchmark quality, activity, contradictions, fairness |
| `app/api/` | Server routes between the browser and the API |
| `app/styles/tokens.css` | Brand colours, fonts and sizes, light and dark. The only file with hex colours |
| `app/globals.css` | Tailwind and shadcn/ui names for the tokens, page layout |
| `data/quality.json` | Written by `benchmarks/dashboard_data.py` from the saved runs. Do not edit by hand |

Login: the page shows three demo profiles (employee 35, manager 25, HR 13). One click sends only the profile number; the server adds
`DEMO_PASSWORD` and runs the normal password check. With `DEMO_LOGIN=0` the cards disappear and the server refuses them. Use demo mode
only with fictional data: anyone who can open the page can enter as HR.

It starts with the rest of the project: `docker compose up --build` from `solution/`, then open http://127.0.0.1:8000.
The theme follows the OS until the user clicks the theme button. The fonts come from Google during the build, then the app serves them itself.

Checks: `npm ci`, `npm run lint` (also refuses a hex colour in `components/` and a text outside `lib/i18n.ts`), `npx tsc --noEmit`.
