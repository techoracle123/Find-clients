# Troubleshooting

- **Dashboard cannot reach API:** confirm API window is running on port 8000, then open `http://localhost:8000/api/health`.
- **Dashboard host blocked in preview:** use the Vite config's `.e2b.app` allowed-host rule; restart Vite after configuration changes.
- **Ollama unavailable:** core CRM remains usable. Install/start Ollama and select an installed lightweight model in Settings to enable local inference.
- **Port in use:** stop the other process using 8000 or 5173 before restarting.
- **Database location:** `data/clienthunter.db`; stop the backend before manually copying/replacing it.
- **Restore:** create a backup first. Restore replaces the database; restart the backend afterward.
- **Gmail not connected:** keep drafts/manual sending enabled; see `GMAIL_SETUP.md`. OAuth callback alone is not valid token proof.
- **Research blocked/timeouts:** only public URLs are supported; access restrictions, robots rules, outages and timeouts must be respected.
