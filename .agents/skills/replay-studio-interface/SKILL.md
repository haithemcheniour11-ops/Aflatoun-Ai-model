---
name: replay-studio-interface
description: Build a safe external interface for the local REPLAY Studio API.
---

# REPLAY Studio interface integration

Use this skill when building a separate UI or client for this repository.

## Discover the contract

- Read `docs/API.md` and `docs/FEATURES.md` before implementing a client.
- Treat `docs/api/openapi.json` as the checked-in API contract. Regenerate it with
  `python scripts/export_openapi.py` after changing routes or schemas.
- At runtime, the FastAPI app also serves `/openapi.json` and `/docs`.
- Do not invent endpoints, request fields, job states, or integration capabilities.

## Keep the connection local

- The supported API address is `http://127.0.0.1:8000`; launch Uvicorn bound to
  `127.0.0.1`, never `0.0.0.0` or a public interface.
- The app checks the peer IP, Host, and browser Origin on every request. Remote peers,
  non-loopback hosts, and unconfigured browser origins are rejected.
- A separately served local UI may be allowlisted through `APP_ALLOWED_ORIGINS`.
  Every allowed origin must use HTTP(S) and `localhost` or a loopback IP. Never use
  `*`, a public origin, credentials, or a reverse proxy that obscures the peer IP.
- Keep requests same-origin when practical. Native local clients do not need CORS.
- Do not put credentials in frontend code, query strings, logs, or source control.

## Preserve workflow and safety states

- Start with read-only `GET /api/diagnostics`.
- Treat research and model output as drafts; show sources and clarification requests
  for human review.
- Keep asset provenance and rights approval visible. A suggested caption is not a
  license or a factual label.
- Do not submit `/api/render` until the user approves the storyboard and any required
  fact sources. Show job status from `/api/jobs/{job_id}` and report failures/fallbacks
  exactly as returned.
- Do not add upload, account, public publishing, or automatic analytics access. These
  are not implemented.
- Never send prompts, source material, images, or audio to a hosted model. Generation
  stays on the configured local Ollama service.

## Validate a client change

- Exercise error responses, invalid IDs, denied approvals, and offline diagnostics.
- Confirm that only explicit local origins work and that remote callers are denied.
- Run `python -m pytest -q` and `npm.cmd run typecheck` before sharing the UI.
- Do not claim AniCraft or EffectCraft rendered a shot unless the app confirms a real,
  non-empty renderer output.
