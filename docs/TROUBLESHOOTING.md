# Troubleshooting

- **Dashboard cannot reach API:** confirm API window is running on port 8000, then open `http://localhost:8000/api/health`.
- **Dashboard host blocked in preview:** use the Vite config's `.e2b.app` allowed-host rule; restart Vite after configuration changes.
- **Ollama unavailable:** core CRM remains usable. Install/start Ollama and select an installed lightweight model in Settings to enable local inference.
- **Port in use:** stop the other process using 8000 or 5173 before restarting.
- **Database location:** `data/clienthunter.db`; stop the backend before manually copying/replacing it.
- **Restore:** create a backup first. Restore replaces the database; restart the backend afterward.
- **Gmail not connected:** keep drafts/manual sending enabled; see `GMAIL_SETUP.md`. OAuth callback alone is not valid token proof.
- **Research blocked/timeouts:** only public URLs are supported; access restrictions, robots rules, outages and timeouts must be respected.

## Discovery engine

- **`502 Bad Gateway` from Overpass:** this is the public Overpass service being overloaded, not a bug. CLIENTHUNTER tries `overpass-api.de`, then `overpass.kumi.systems`, `overpass.private.coffee` and `overpass.osm.jp`, then retries the job with backoff (1–60 min). Override the list with `CH_OVERPASS_ENDPOINTS="https://mirror1/api/interpreter,https://mirror2/api/interpreter"`. Old records stay; nothing is fabricated.
- **"No internet connection, or OpenStreetMap is unreachable":** the machine is offline, or a firewall/proxy blocks the request. Discovery pauses, marks the source degraded and resumes automatically.
- **Engine shows "cooling down":** three consecutive source failures trip a 5-minute cooldown so job attempts are not wasted. It resumes on its own.
- **Engine says "stopped":** the discovery thread is not alive — restart the backend. "disabled" means `discovery_enabled=false` in Settings.
- **Nothing found but the engine is running:** OSM coverage is thin in some areas. Add more markets/industries in Settings, increase `discovery_radius_m`, or use manual URLs/CSV import.
- **Two instances started:** the lease in `engine_state` means only one engine performs work; the second logs "lease held … waiting" and idles. A dead previous process is detected and taken over immediately.
- **Rate-limit courtesy:** keep `discovery_interval_seconds` at 30 or higher, and set `CH_RESEARCH_CONTACT` to your email so the OSM User-Agent identifies you.
