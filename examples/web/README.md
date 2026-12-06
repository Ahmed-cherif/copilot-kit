# Web client reference (no build step)

One file, `index.html`, that exercises the real API: intake → grouped question → live status → dossier →
approve/reject, in French, English and Arabic (RTL), with keyboard support and `aria-live` status.

```bash
# serve the API on :8000 and open this file on the same origin (no CORS):
cd examples/sentinel-app && uvicorn app.main:app --port 8000
# then, from the repository root:
python -m http.server 8080 --directory examples/web
# open http://localhost:8080  (point the API base at :8000 with a reverse proxy, or serve both behind one ingress)
```

Design rationale, screens, component tree, state rules and accessibility bar: `docs/system-design/03-FRONTEND.md`.
This file is the demonstration; the production client is the React + Vite PWA described there (same
endpoints, same error shape, same i18n contract).
