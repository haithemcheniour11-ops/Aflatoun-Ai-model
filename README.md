# REPLAY AI Content Studio

- **Team:** Aflatoun
- **Members:** Haithem Cheniour · Roukaya sallem · Eya Hammemi · Tasnim Gargouri
- **Channel links:** [YouTube](https://youtube.com/@hackathonteam-y6y)

Team, member names, and channel URL were provided by the team.

## What it does

A local-first Windows app turns a topic you provide into a source-aware script and
editable storyboard, then renders 9:16 or 16:9 motion-graphics scenes and a review package.
The web UI supports public-source discovery, human fact review, licensed-image
provenance, optional local vision suggestions, offline Windows voice synthesis,
Remotion rendering, FFmpeg normalization/stitching, and analysis of authorized
user-provided YouTube Studio CSV exports.

Generation inputs are sent only to the configured loopback Ollama service. Research
and optional Wikimedia Commons asset search use the internet; imported analytics stay
local. Publishing, account connection, and YouTube uploads are not implemented.
Every completed video is marked **needs human review**; it is never published by the
app.

The studio demo sample is an app-rendered demonstration made from the supplied hackathon
topic. Granite's initial storyboard was manually corrected to remove unsupported claims;
no performance metrics or publishing are shown or claimed. It is not a claim that every
optional integration works:

```text
demo\sample-reel.mp4
```

It uses original procedural Remotion graphics, captions, and (when present) a local
Windows SAPI voice. It contains no stock photos or music.
Verified output: 30.8 seconds, 1080x1920, 30 fps H.264 in BT.709 `yuv420p`, AAC audio,
and English captions. No external images, music, performance data, or publishing were used.

The Tilcayo sample was rendered by the packaged app from the reviewed nine-scene plan:

```text
production\tilcayo\tilcayo-reel.mp4
```

Verified output: 39.5 seconds, 1920x1080, 30 fps H.264 `yuv420p`, AAC mono. It has a
procedural paper-grain background and original vector illustrations, with no external
images or music. Microsoft Zira was synthesized locally by Windows SAPI (32.75 seconds;
silence is padded to the video end). English subtitles are in
`production\tilcayo\tilcayo-reel-captions.srt`. The video remains **needs human review**;
it was not uploaded or published.

## Models and local requirements

| Use | Exact local model | Parameters | Quantization / disk | License / task |
| --- | --- | ---: | --- | --- |
| Script and storyboard | `granite4.2:3b` | 3,659,737,600 | Q4_K_M; about 2.2 GB | Apache-2.0; text, structured output, tool calling |
| Optional image caption/tag suggestion | `moondream:1.8b` | 1,418,270,720 base + 454.45M reported vision projector; about 1.873B total | Q4_0; about 1.7 GB | Apache-2.0; local vision |

Counts, capabilities, quantization, and licenses above were checked on the development
machine with Ollama `0.40.25` and `ollama show --verbose`. Diagnostics checks local
metadata and refuses models over 4B. The projector figure is reported to two decimal
places in millions by Ollama; the combined total is therefore approximate. The installed
`gemma4:e4b` is 7,518,000,000 parameters and is excluded.

Voice-over uses the installed Windows SAPI offline voices (not another AI model and not
a cloud service). No image-generation or video-generation model is required: graphics
are procedural Remotion scenes. The tested PC is Windows 10 Pro, Python 3.13.14,
Node.js 26.15.1, Intel UHD graphics, 15.7 GiB RAM, FFmpeg 9.1, Ollama 0.40.25. The
event brief specifies Windows 11; that OS and the event PC have not been tested.

## Build another interface

The FastAPI service publishes its live contract at `/openapi.json` and interactive
`/docs`. A versioned snapshot is checked in at `docs/api/openapi.json`; see
[`docs/API.md`](docs/API.md) for the endpoint map, safe local-origin setup, and client
example. Regenerate the snapshot with `python scripts/export_openapi.py`.

The API rejects non-loopback peers and hosts. A separate frontend may use CORS only
from an explicitly configured loopback origin in `APP_ALLOWED_ORIGINS`; public origins,
wildcards, and reverse-proxy exposure are not supported. Keep the API bound to
`127.0.0.1`.

[`docs/FEATURES.md`](docs/FEATURES.md) distinguishes working, conditional, and
unimplemented capabilities, including integrations not used by the sample. Project
skills live under `.agents/skills/`; their sources, purpose, license, and runtime
loading behavior are listed in `docs/skills-manifest.json`. See
[`CONTRIBUTING.md`](CONTRIBUTING.md) and [`SECURITY.md`](SECURITY.md) before sharing
changes. Project code is MIT-licensed; model, dependency, and optional asset licenses
remain their respective upstream terms.

## Fresh Windows install

1. Install Python 3.10+, [Ollama for Windows](https://ollama.com/download/windows),
   Node.js, and FFmpeg with `ffmpeg.exe` and `ffprobe.exe` available on `PATH`.
2. In PowerShell, from the project folder:

   ```powershell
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

3. Start Ollama and install the models (about 3.9 GB total; download time depends on
   the connection):

   ```powershell
   ollama pull granite4.2:3b
   ollama pull moondream:1.8b
   ollama list
   ollama show --verbose granite4.2:3b
   ollama show --verbose moondream:1.8b
   ```

   You may omit Moondream if you do not need local image suggestions. Do not configure
   a model above 4B. Use the diagnostics page to verify the selected models.
4. Start the app:

   ```powershell
   python -m uvicorn app:app --app-dir src --host 127.0.0.1 --port 8000
   ```

   Open <http://127.0.0.1:8000>, choose **Check setup**, then enter your own topic/brief.
   Nothing is prefilled or generated automatically.

`npm.ps1` may be blocked by PowerShell execution policy; use `npm.cmd`. FFmpeg builds
are provided by third parties linked from FFmpeg's download page; verify the publisher.
Python dependencies and the Remotion lockfile are included.

## Workflow

1. Optionally search Wikipedia, open source pages, and check the relevant facts.
2. Enter your topic/brief. Granite returns a validated structured plan; answer any
   clarification questions and edit the script/storyboard JSON.
3. Optionally import a local image with rights metadata, use the Adobe Stock browser
   handoff, or enable Wikimedia Commons search in `.env`. Exact allowlisted licenses
   are required. The local vision model can suggest captions/tags/scene fit; those
   remain editable suggestions. Review the provenance and explicitly approve any
   image before assigning it to a shot.
4. Check source claims, approve the storyboard for local rendering, and optionally
   create narration using an installed Windows offline voice.
5. Inspect the rendered video, captions, source links, manifest, and human-review
   checklist. A human team member must review every video before any manual upload.
6. To learn from performance, import an authorized CSV export. The app reports sample
   size and observation dates and offers non-causal suggestions; it does not scrape
   YouTube or claim that a change caused a result.

Use **Check setup** or visit `/api/diagnostics` for a read-only check. It does not
download assets, edit a board, generate a video, or publish. After models/assets are
installed, text/vision/narration generation and rendering can run offline. Internet
research and optional web assets require a connection.

## Integrations and limits

- **Ollama/Granite:** locally installed and verified. The planner uses JSON Schema
  structured output, validates every plan, and refuses a remote Ollama URL.
- **AniCraft:** installed version `0.3.0`; its documented MCP server started and its
  live schemas were discovered on the development PC. No board was changed or exported
  in verification. Each non-read-only call has an exact-arguments approval gate.
  The `.agents/skills/anicraft-whiteboard/SKILL.md` teaches the agent to inspect the
  board legend before interpreting project-specific U-angle geometry; it does not
  grant product access.
- **EffectCraft:** version `0.27.0` and its 28 MCP tools were discovered on this PC.
  This sample did not use EffectCraft; no EffectCraft render is claimed.
- **Remotion:** local `4.0.551` project includes animated, reusable vertical and landscape
  compositions. Per-shot renderer selection is preserved in the report.
- **FFmpeg:** normalizes clips to 1080×1920 or 1920×1080, requested frame rate, H.264
  and `yuv420p`,
  stitches clips, and muxes narration. Missing/invalid clips and nonzero commands fail
  the job instead of reporting success.
- **YouTube:** no upload/API integration. Review package recommends manual upload as
  Private until human approval. Follow current YouTube Terms and synthetic-content
  disclosure requirements. No paid promotion, bought views, or unlicensed media.

## Skills and asset rights

The app explicitly reads `.agents/skills/replay-content-studio/SKILL.md` and injects it
into Granite's system prompt; Ollama does not auto-discover Agent Skills. The skill is
project-authored under the repository MIT license. `docs/skills-manifest.json` records
the source and use. A Remotion community skill candidate was inspected at pinned commit
`5aa7ec5dea3e3f8dcb97345393b05a4f43648e1a` but not copied: its repository has no
verified license.

The sample uses original procedural graphics only. Optional Commons downloads require
current metadata to match the reviewed candidate and an exact allowlist entry: CC0 1.0,
CC BY 4.0, CC BY-SA 4.0, or Public Domain Mark 1.0. The Adobe Stock panel opens the
official search site but does not call an API, scrape results, sign in, purchase, or
download previews. License assets with Adobe and download the licensed file yourself;
only choose **Adobe Stock Standard License** when that is the license shown in Adobe
License History. Do not use editorial-only items. The app does not verify Adobe
purchase records; the rights checkbox is your confirmation. See
[Adobe's licensing FAQ](https://helpx.adobe.com/stock/web/common-questions/usage-licensing.html)
and [license terms](https://stock.adobe.com/license-terms). Attribution is recorded where required. The
manifest records title, creator, source page, direct source, license and link, retrieval
date, local filename, and SHA-256. A missing caption is never treated as a license.
Set `ALLOW_WEB_ASSETS=false` for local-only asset downloads (the default); the Adobe
handoff opens only when you click it.

## Tilcayo documentary sample

The fact-checked 16:9 script, Granite brief, sources, render plan, and original
nine-panel storyboard sketch are in `production\tilcayo\`, alongside the rendered video,
captions, render metadata, and human-review checklist. The sample uses original
procedural art only; no external photos, music, or files from
`C:\Users\lenovo\aflatoon` are embedded. The video has not been reviewed or published.

## Outputs and tests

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

Render progress is shown per shot. Cancel stops between bounded render/FFmpeg steps and
keeps completed intermediates for inspection; a currently running external process may
finish first. Jobs are not automatically resumed after an app restart.

Run:

```powershell
python -m pytest -q
Push-Location .\remotion
npm.cmd run typecheck
Pop-Location
```

Do not put credentials in the project or logs. `.env`, caches, installed dependencies,
downloaded assets, output, and generated media are ignored by Git.

## Known setup action before submission

Verify the packaged application on the event's Windows 11 PC. The Tilcayo render is a
sample made from the team-provided brief; it is not an automatically generated future
video.
