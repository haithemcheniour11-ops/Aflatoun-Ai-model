# Feature status

This page separates working features from conditional integrations and items that
are not implemented. “Available” does not mean every feature was used in the sample
video or is installed on every user's computer.

| Capability | Status | Details |
|---|---|---|
| Local script and storyboard planning | Available | Ollama loopback only; validated structured plans; default Granite 4.2 3B |
| Research | Available | Public Wikipedia search results with source links; people review facts before rendering |
| Procedural visuals | Available | Remotion compositions and reusable shot plans; no AI image generation |
| Licensed image intake | Available, opt-in | Local import with provenance/rights confirmation; Commons search/download is disabled by default and license-allowlisted |
| Adobe Stock | Browser handoff only | Opens Adobe's site; no API, account access, purchase check, scraping, or preview download |
| Local image caption suggestions | Optional | Moondream 1.8B via local Ollama; suggestions do not establish provenance or reuse rights |
| Narration | Available on Windows | Offline Windows SAPI voices; this is OS speech synthesis, not an AI voice model |
| Rendering and normalization | Available | Remotion plus FFmpeg; failures and fallbacks are reported rather than marked successful |
| AniCraft | Conditional/experimental | MCP tool discovery and per-operation approval are implemented; a successful real-world export/render is not guaranteed |
| EffectCraft | Conditional/experimental | MCP tool discovery and per-operation approval are implemented; a completed sample render is not verified |
| External UI | Available, local-only | FastAPI routes, `/openapi.json`, generated contract at `docs/api/openapi.json`, exact loopback-origin allowlist |
| YouTube upload/account connection | Not implemented | The app creates a review package and checklist; it never uploads or publishes |
| YouTube analytics API | Not implemented | Only user-provided CSV exports are analyzed; no scraping or account credentials |
| Automatic publishing or optimization | Not implemented | Human review remains required; analytics suggestions do not auto-edit or publish |
| Resume a render after app restart | Not implemented | Completed intermediates remain available; queued job state is in memory |

## Skills

- `.agents/skills/replay-content-studio/SKILL.md` provides generation, rights, and
  review guidance and is injected into Granite's local system prompt.
- `.agents/skills/anicraft-whiteboard/SKILL.md` is injected only into the Anicraft
  renderer prompt; it does not provide product access.
- `.agents/skills/replay-studio-interface/SKILL.md` guides contributors building
  external local interfaces. It is not injected into Granite.
- `docs/skills-manifest.json` records project skills and reviewed external candidates.
