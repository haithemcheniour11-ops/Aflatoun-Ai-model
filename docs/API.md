# Local API for external interfaces

The app exposes a versioned FastAPI/OpenAPI contract for building another local UI.
Use `docs/api/openapi.json` as the checked-in contract; the running service also serves
`/openapi.json` and interactive `/docs`.

## Local connection and browser origins

The supported API base URL is `http://127.0.0.1:8000`. Start the service with:

```powershell
python -m uvicorn app:app --app-dir src --host 127.0.0.1 --port 8000
```

Every request must come from a loopback peer and use a loopback `Host`. Browser requests
must also use one exact, configured loopback `Origin`; requests without an `Origin` are
accepted only from local peers. Remote peers and public origins receive HTTP 403. CORS
credentials are disabled.

The default allowed UI origins are:

```text
http://127.0.0.1:8000
http://localhost:8000
```

For a separate local development UI, add its exact origin to `.env`, separated by
commas, then restart the API:

```text
APP_ALLOWED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000,http://localhost:5173
```

Only HTTP(S) `localhost` or loopback IP origins are accepted. Wildcards, remote hosts,
paths, credentials, and public origins are invalid. Do not expose the server through a
reverse proxy, tunnel, or public network interface.

## Endpoint guide

The OpenAPI document is authoritative for request and response schemas.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/diagnostics` | Read-only local dependencies, model capabilities, disk, speech, and MCP discovery |
| `POST` | `/api/research` | Search the configured public research provider; returns sources for human review |
| `POST` | `/api/plan` | Create a validated storyboard plan using local Ollama |
| `POST` | `/api/assets/search` | Search Commons when web assets are explicitly enabled |
| `POST` | `/api/assets/download` | Download a user-selected allowlisted Commons asset |
| `POST` | `/api/assets/import` | Import local image bytes with rights confirmation and provenance |
| `GET` | `/api/assets` | List local asset records |
| `GET` | `/api/assets/{asset_id}/file` | Read a validated local asset |
| `POST` | `/api/assets/{asset_id}/analyze` | Request local vision suggestions; suggestions remain editable |
| `POST` | `/api/assets/{asset_id}/review` | Save human caption and usage approval |
| `POST` | `/api/analytics/import` | Analyze a user-provided analytics CSV; no account access or scraping |
| `POST` | `/api/render` | Queue a render only after explicit storyboard approval |
| `GET` | `/api/jobs/{job_id}` | Poll render progress and final status |
| `GET` | `/api/jobs/{job_id}/files/{filename}` | Download an allowlisted job artifact |
| `POST` | `/api/jobs/{job_id}/cancel` | Request cancellation of an active job |
| `POST` | `/api/jobs/{job_id}/approval` | Approve or deny the exact pending MCP operation |
| `GET` | `/api/outputs` | List completed local output videos |

Factual plans require source approval before rendering. Renderer mutations pause for
per-operation approval. Completed videos still require a team member's review; this
API has no YouTube upload or public-publishing endpoint.

## Minimal client example

```javascript
const base = "http://127.0.0.1:8000";

async function api(path, init = {}) {
  const response = await fetch(new URL(path, base), {
    ...init,
    headers: { "Content-Type": "application/json", ...init.headers },
  });
  const body = await response.json();
  if (!response.ok) {
    throw new Error(body.detail || `Studio API returned ${response.status}`);
  }
  return body;
}

const diagnostics = await api("/api/diagnostics");
```

Do not send a render request until the UI has shown the storyboard and obtained
explicit approval. Poll the returned job ID and display its actual status instead of
assuming success.

## Regenerate the API file

After changing a route or Pydantic schema:

```powershell
python scripts/export_openapi.py
python -m pytest -q
```

The exporter imports the app locally and writes only the checked-in JSON contract.
