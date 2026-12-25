# Contributing

Contributions that improve local reliability, accessibility, provenance, or reuse are
welcome.

## Before opening a change

- Read `docs/FEATURES.md` and `SECURITY.md`; distinguish implemented behavior from
  conditional or planned integrations.
- Never add credentials, personal media, generated output, installed dependencies, or
  `.env` files. Keep secrets in the host's secure settings.
- Keep generation local to loopback Ollama. Do not add cloud model fallbacks.
- Preserve human approval for fact sources, asset rights, board mutations, and rendering.
- Do not add publishing or account-connection behavior without an explicit product
  decision and a separate safety review.
- Pin GitHub Actions and reusable workflows to reviewed full commit SHAs. Update pins
  through Dependabot and review permission changes before merging.

## Development checks

```powershell
python -m pip install -r requirements.txt
python -m pytest -q
Push-Location .\remotion
npm.cmd ci
npm.cmd run typecheck
Pop-Location
node --check .\src\static\app.js
```

When an API route or schema changes, regenerate `docs/api/openapi.json` with
`python scripts/export_openapi.py`. Keep project skills under
`.agents/skills/<skill-name>/SKILL.md` and update `docs/skills-manifest.json`.

## Pull requests

Describe observable behavior and tests. For new integrations, include the authoritative
product documentation and exact version/schema used. Label unverified capabilities
honestly; do not claim successful renders from tool discovery alone.
