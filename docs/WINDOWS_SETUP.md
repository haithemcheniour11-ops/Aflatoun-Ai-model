# Windows 11 setup and run guide

The app was exercised in this Windows 10 development environment; the event PC's
Windows 11 build must be checked separately. Local generation uses Ollama only.

## Install prerequisites

Install Python 3.10+, [Ollama for Windows](https://ollama.com/download/windows),
Node.js, and FFmpeg with `ffmpeg.exe` and `ffprobe.exe` on `PATH`. The verified
development versions were Python 3.13.14, Ollama 0.40.25, Node 26.15.1, FFmpeg 9.1,
and Remotion 4.0.551. FFmpeg Windows binaries are third-party builds linked from
[FFmpeg's download page](https://ffmpeg.org/download.html); verify their publisher.

Open PowerShell at the project root:

```powershell
python --version
ollama --version
node --version
ffmpeg -version
ffprobe -version

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env

Push-Location .\remotion
npm.cmd ci
npm.cmd run typecheck
Pop-Location
```

PowerShell may block `npm.ps1`; use `npm.cmd`.

## Install small local models

The default text model is Granite 4.2 3B (`granite4.2:3b`, 3,659,737,600 parameters,
Q4_K_M, about 2.2 GB, Apache-2.0). The optional image-suggestion model is Moondream
1.8B (`moondream:1.8b`, 1,418,270,720 base parameters plus a 454.45M reported vision
projector, approximately 1.873B total, Q4_0, about 1.7 GB, Apache-2.0).

```powershell
ollama pull granite4.2:3b
ollama pull moondream:1.8b
ollama list
ollama show --verbose granite4.2:3b
ollama show --verbose moondream:1.8b
```

The CLI reports the projector count rounded to two decimal places in millions.
Diagnostics confirms local model size/capabilities and harmlessly probes Granite's
structured-output and tool-calling support. Models over 4B are refused. The installed
`gemma4:e4b` tag on the dev PC is 7.518B parameters and must not be selected.

## Run, research, render

Start the Ollama desktop app, then in a PowerShell window:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app:app --app-dir src --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. **Check setup** is read-only; it reports model
capabilities, local voices, disk space, FFmpeg, Remotion, and live MCP schemas without
editing user content or downloading assets.

For each future video: search/open sources and manually review them; enter your own
brief; review/edit the script and storyboard; verify every factual claim; import only
rights-checked assets and approve them; approve local rendering; then watch the complete
video and check captions, credits, and the generated human-review package. Analytics
accepts only a CSV you provide. It does not access YouTube accounts.

The asset panel can open the supplied Adobe Stock search in a browser tab. Search,
sign-in, licensing, and download happen on Adobe's site; the app does not scrape results
or download previews. License a non-editorial asset first, download the licensed file,
then import it locally with its title, creator, source page, direct source, and license.
Choose **Adobe Stock Standard License** only after checking the asset in Adobe's License
History. The app stores the provenance and hash but cannot verify Adobe's purchase
record. Read [Adobe's licensing FAQ](https://helpx.adobe.com/stock/web/common-questions/usage-licensing.html)
and [license terms](https://stock.adobe.com/license-terms).

## Configuration

`.env.example` is a minimal, secret-free template:

```text
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=granite4.2:3b
OLLAMA_VISION_MODEL=moondream:1.8b
APP_ALLOWED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000
VIDEO_OUTPUT_DIR=output
VIDEO_ASSET_DIR=output/assets
ALLOW_WEB_ASSETS=false
```

The Ollama URL must resolve to loopback. The app blocks cloud/remote model hosts.
The API also rejects non-loopback request peers and non-loopback Host values. Keep
Uvicorn bound to `127.0.0.1`; do not use `0.0.0.0`, a LAN IP, a tunnel, or a reverse
proxy. For an independently served local UI, add its exact `http://localhost:<port>` or
`http://127.0.0.1:<port>` origin to `APP_ALLOWED_ORIGINS`, then restart the API. Remote
origins, wildcards, credentials, and paths are rejected.
Keep `ALLOW_WEB_ASSETS=false` for local-only asset downloads; setting it to `true`
enables user-triggered Wikimedia Commons search and downloads. The Adobe browser handoff
requires an explicit click and is not an app download. Never add credentials to `.env`.
Windows SAPI speech is local OS voice synthesis; an optional `WINDOWS_SPEECH_VOICE`
must exactly match an installed offline voice description.

For a separate interface, use `docs/API.md` and `docs/api/openapi.json`. The app serves
the live schema at `/openapi.json` and Swagger UI at `/docs`. After API changes, run
`python scripts/export_openapi.py` to refresh the checked-in contract.

## AniCraft and EffectCraft

On the verified machine, AniCraft 0.3.0 was installed at
`C:\Program Files\ArtCraft\AniCraft\anicraft-cli.exe`. Its official v0.3.0 MCP guide
documents `anicraft-cli mcp --automation-read-root <folder>
--automation-write-root <folder>`. The app launches it with isolated per-job roots and
discovers tool schemas at runtime. Diagnostics only initializes MCP and lists tools;
it does not call board commands. During rendering, every non-read-only tool call pauses
for exact-argument approval. No board was mutated or rendered in verification.

The project-specific Anicraft skill is at
`.agents/skills/anicraft-whiteboard/SKILL.md`. The app reads it into Granite's
Anicraft runtime prompt; the skill itself does not grant Anicraft access. It requires
checking the board legend/examples for the project's U-angle convention and asks when
geometry is ambiguous.

EffectCraft 0.27.0 is installed and verified on the development PC. Its official
Windows guide documents `effectcraft-cli.exe mcp` and the automation read/write-root
options; the app discovers the standard `%LOCALAPPDATA%\Programs\ArtCraft\EffectCraft`
and `C:\Program Files\ArtCraft\EffectCraft` executable paths. For another location,
set `EFFECTCRAFT_CLI` to the exact executable path. Diagnostics starts the headless
MCP server and discovers its live tools without calling them. Every modifying tool
call during a render pauses for exact-argument approval. This verifies discovery, not
that a Tilcayo render has completed; keep backups because EffectCraft is still alpha.

## Outputs, tests, known limitations

```text
output\jobs\<job-id>\final.mp4
output\jobs\<job-id>\captions.srt
output\jobs\<job-id>\storyboard.json
output\jobs\<job-id>\asset_manifest.json
output\jobs\<job-id>\youtube_review_package.json
output\jobs\<job-id>\human_review_checklist.md
output\logs\jobs.jsonl
output\analytics\<report-id>.json
```

Run verification:

```powershell
python -m pytest -q
Push-Location .\remotion
npm.cmd run typecheck
Pop-Location
node --check .\src\static\app.js
```

No YouTube upload, public publishing, external image generation, or cloud model is
implemented. EffectCraft startup and tool discovery are verified, but a video render
has not yet been validated. The local Windows SAPI voice is OS speech, not a generated
voice model. If narration is unavailable the report identifies it as failed/skipped.
Anicraft startup/tool discovery is verified, not its content rendering or export path.
Remotion and FFmpeg remain the supported local fallback render path.
