document.addEventListener("DOMContentLoaded", () => {
  const byId = (id) => document.getElementById(id);
  const diagnosticsBox = byId("diagnostics");
  const briefForm = byId("brief-form");
  const brief = byId("brief");
  const storyboardPanel = byId("storyboard-panel");
  const storyboard = byId("storyboard");
  const renderApproved = byId("render-approved");
  const sourcesApproved = byId("sources-approved");
  const renderButton = byId("render-button");
  const jobPanel = byId("job-panel");
  const approvalBox = byId("tool-approval");
  const assetList = byId("asset-list");
  let activeJobId = null;
  let activeApprovalId = null;
  let pollTimer = null;
  let researchResults = [];
  let selectedSources = [];
  let assets = [];
  let webAssetsEnabled = false;

  async function request(url, options = {}) {
    const response = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(result.detail || `Request failed (${response.status}).`);
    }
    return result;
  }

  function setText(id, text) {
    byId(id).textContent = text || "";
  }

  function makeStatusCard(label, status, detail) {
    const card = document.createElement("div");
    card.className = `status-card ${status === "available" ? "good" : "warning"}`;
    const title = document.createElement("strong");
    title.textContent = label;
    const state = document.createElement("span");
    state.className = "status-label";
    state.textContent = status || "unknown";
    const message = document.createElement("p");
    message.textContent = detail || "";
    card.append(title, state, message);
    diagnosticsBox.appendChild(card);
  }

  function productDetail(product) {
    const tools = product.tools || [];
    return tools.length
      ? `${product.message} Tools: ${tools.map((tool) => tool.name).join(", ")}`
      : product.message || product.status || "No details returned.";
  }

  async function loadDiagnostics() {
    diagnosticsBox.replaceChildren();
    const loading = document.createElement("p");
    loading.className = "muted";
    loading.textContent = "Checking local services, model limits, and discovered MCP tools…";
    diagnosticsBox.appendChild(loading);
    try {
      const data = await request("/api/diagnostics");
      diagnosticsBox.replaceChildren();
      const model = data.ollama || {};
      const probes = model.probes || {};
      makeStatusCard(
        "Ollama / Granite",
        model.status,
        `${model.ollama_version || "version unknown"} · ${model.model || "model not configured"} · ` +
          `${model.parameter_count ? Number(model.parameter_count).toLocaleString() + " parameters" : "parameter count unavailable"} · ${model.quantization || "quantization unknown"} · ${model.license || "license unknown"} · ` +
          `structured output ${probes.structured_output === true ? "verified" : "not verified"} · ` +
          `tool calling ${probes.tool_calling === true ? "verified" : "not verified"}`
      );
      makeStatusCard(
        "Local vision model",
        data.vision?.status,
        `${data.vision?.model || "not configured"} · ${data.vision?.approx_total_parameter_count ? "≈" + Number(data.vision.approx_total_parameter_count).toLocaleString() + " total parameters" : data.vision?.parameter_count ? Number(data.vision.parameter_count).toLocaleString() + " base parameters" : "count unavailable"} · ` +
          `${(data.vision?.capabilities || []).join(", ") || data.vision?.message || "not available"}`
      );
      makeStatusCard(
        "FFmpeg / ffprobe",
        data.ffmpeg?.available && data.ffprobe?.available ? "available" : "unavailable",
        `${data.ffmpeg?.version || "FFmpeg missing"} · ${data.ffprobe?.version || "ffprobe missing"}`
      );
      makeStatusCard(
        "Remotion / Node",
        data.remotion?.installed && data.node?.available ? "available" : "not installed",
        `Remotion ${data.remotion?.installed ? "installed" : "missing"} · Node ${data.node?.version || "missing"}`
      );
      makeStatusCard(
        "Offline voice",
        data.speech?.status,
        `${data.speech?.engine || data.speech?.message || "No local speech engine found"} · ` +
          `${(data.speech?.voices || []).join(", ") || "no voices listed"}`
      );
      makeStatusCard("Asset access", "available", data.asset_mode === "licensed-web"
        ? "Wikimedia search enabled; each download is user-triggered and license-checked."
        : "Local-only mode; no web asset search or download.");
      makeStatusCard("AniCraft MCP", data.anicraft?.status, productDetail(data.anicraft || {}));
      makeStatusCard("EffectCraft MCP", data.effectcraft?.status, productDetail(data.effectcraft || {}));
      makeStatusCard(
        "YouTube",
        data.youtube?.status,
        "Manual review package only; the app cannot upload or publish."
      );
      makeStatusCard(
        "Output disk space",
        data.disk?.free_gib > 2 ? "available" : "low",
        `${data.disk?.free_gib ?? "unknown"} GiB free at ${data.disk?.path || "configured output volume"}`
      );
      webAssetsEnabled = data.asset_mode === "licensed-web";
      byId("asset-mode-note").textContent = webAssetsEnabled
        ? "Local-only mode is off. Wikimedia assets can be searched, but every download is a deliberate click and current license metadata is rechecked. Local imports still require your rights confirmation."
        : "Local-only mode is enabled. You can import images you have rights to use; no web asset search or download will run.";
      byId("asset-search-form").querySelector("button").disabled = !webAssetsEnabled;
      await loadAssets();
    } catch (error) {
      diagnosticsBox.replaceChildren();
      makeStatusCard("Diagnostics", "failed", error.message);
    }
  }

  function sourceCard(source, index) {
    const card = document.createElement("article");
    card.className = "source-card";
    const title = document.createElement("a");
    title.href = source.url;
    title.target = "_blank";
    title.rel = "noopener noreferrer";
    title.textContent = source.title;
    const excerpt = document.createElement("p");
    excerpt.textContent = source.excerpt || "No search snippet supplied; open the source page.";
    const check = document.createElement("label");
    check.className = "source-select";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.dataset.sourceIndex = String(index);
    const labelText = document.createElement("span");
    labelText.textContent = "I opened and checked this source for relevance and accuracy.";
    check.append(checkbox, labelText);
    card.append(title, excerpt, check);
    return card;
  }

  byId("research-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = byId("research-button");
    button.disabled = true;
    selectedSources = [];
    byId("research-results").replaceChildren();
    setText("research-status", "Searching the public source index…");
    try {
      const data = await request("/api/research", {
        method: "POST",
        body: JSON.stringify({ query: byId("research-query").value }),
      });
      researchResults = data.sources || [];
      if (!researchResults.length) {
        setText("research-status", "No results found. Continue only with sources you can verify.");
      } else {
        byId("research-results").replaceChildren(
          ...researchResults.map(sourceCard)
        );
        setText("research-status", `${researchResults.length} source lead(s). Open and review them; snippets alone are not verification.`);
      }
    } catch (error) {
      setText("research-status", error.message);
    } finally {
      button.disabled = false;
    }
  });

  function collectSelectedSources() {
    selectedSources = Array.from(
      byId("research-results").querySelectorAll("input[data-source-index]:checked")
    )
      .map((checkbox) => researchResults[Number(checkbox.dataset.sourceIndex)])
      .filter(Boolean)
      .map((source) => ({ ...source, verified_by_user: true }));
    setText(
      "research-status",
      `${selectedSources.length} checked source(s) will be supplied to the local planner.`
    );
  }

  byId("research-results").addEventListener("change", collectSelectedSources);

  function refreshShotAssetSelectors() {
    const container = byId("shot-assets");
    container.replaceChildren();
    let plan;
    try {
      plan = JSON.parse(storyboard.value);
    } catch {
      return;
    }
    const approvedAssets = assets.filter((asset) => asset.usage_approved);
    (plan.shots || []).forEach((shot, index) => {
      const row = document.createElement("label");
      row.className = "shot-asset-select";
      row.textContent = `Visual for ${shot.id || `shot ${index + 1}`}`;
      const select = document.createElement("select");
      select.dataset.shotIndex = String(index);
      const none = document.createElement("option");
      none.value = "";
      none.textContent = "Original Remotion graphics / no image";
      select.appendChild(none);
      approvedAssets.forEach((asset) => {
        const option = document.createElement("option");
        option.value = asset.asset_id;
        option.textContent = `${asset.title} · ${asset.license_name}`;
        select.appendChild(option);
      });
      select.value = shot.asset_id || "";
      row.appendChild(select);
      container.appendChild(row);
    });
  }

  byId("shot-assets").addEventListener("change", (event) => {
    if (!event.target.matches("select[data-shot-index]")) return;
    try {
      const plan = JSON.parse(storyboard.value);
      const index = Number(event.target.dataset.shotIndex);
      plan.shots[index].asset_id = event.target.value || null;
      storyboard.value = JSON.stringify(plan, null, 2);
      renderApproved.checked = false;
      updateRenderButton();
    } catch (error) {
      setText("plan-status", `Could not update shot asset: ${error.message}`);
    }
  });

  storyboard.addEventListener("input", refreshShotAssetSelectors);

  function assetCard(asset) {
    const card = document.createElement("article");
    card.className = "asset-card";
    const heading = document.createElement("strong");
    heading.textContent = `${asset.title} · ${asset.license_name}`;
    const image = document.createElement("img");
    image.src = `/api/assets/${encodeURIComponent(asset.asset_id)}/file`;
    image.alt = asset.human_caption || asset.suggested_caption || asset.title;
    const provenance = document.createElement("p");
    provenance.textContent = `Creator: ${asset.creator} · SHA-256: ${asset.sha256}`;
    const source = document.createElement("a");
    source.href = asset.source_page;
    source.target = "_blank";
    source.rel = "noopener noreferrer";
    source.textContent = "Source page";
    const license = document.createElement("a");
    license.href = asset.license_url;
    license.target = "_blank";
    license.rel = "noopener noreferrer";
    license.textContent = `License details${asset.attribution_required ? " (credit required)" : ""}`;
    const suggestions = document.createElement("p");
    suggestions.textContent = asset.suggested_caption
      ? `Local vision suggestion (edit before use): ${asset.suggested_caption} · Tags: ${(asset.suggested_tags || []).join(", ")} · Scene fit: ${asset.suggested_scene_fit || "not assessed"}`
      : "No local vision suggestion yet.";
    const captionLabel = document.createElement("label");
    captionLabel.textContent = "Human-edited caption";
    const caption = document.createElement("input");
    caption.type = "text";
    caption.maxLength = 1000;
    caption.value = asset.human_caption || "";
    captionLabel.appendChild(caption);
    const scene = document.createElement("input");
    scene.type = "text";
    scene.maxLength = 1000;
    scene.placeholder = "Optional storyboard scene for visual-fit suggestion";
    const actions = document.createElement("div");
    actions.className = "button-row";
    const analyze = document.createElement("button");
    analyze.type = "button";
    analyze.className = "secondary";
    analyze.textContent = "Analyze locally";
    analyze.addEventListener("click", async () => {
      analyze.disabled = true;
      setText("asset-status", `Analyzing ${asset.title} with the configured local vision model…`);
      try {
        await request(`/api/assets/${encodeURIComponent(asset.asset_id)}/analyze`, {
          method: "POST",
          body: JSON.stringify({ scene_description: scene.value }),
        });
        setText("asset-status", "Suggestion ready. It is not provenance or a license decision.");
        await loadAssets();
      } catch (error) {
        setText("asset-status", error.message);
      } finally {
        analyze.disabled = false;
      }
    });
    const approve = document.createElement("button");
    approve.type = "button";
    approve.textContent = asset.usage_approved ? "Revoke use approval" : "Save caption & approve use";
    approve.className = asset.usage_approved ? "secondary" : "";
    approve.addEventListener("click", async () => {
      approve.disabled = true;
      try {
        await request(`/api/assets/${encodeURIComponent(asset.asset_id)}/review`, {
          method: "POST",
          body: JSON.stringify({
            human_caption: caption.value,
            approve_usage: !asset.usage_approved,
          }),
        });
        setText("asset-status", "Asset review saved.");
        await loadAssets();
      } catch (error) {
        setText("asset-status", error.message);
      } finally {
        approve.disabled = false;
      }
    });
    actions.append(analyze, approve);
    card.append(heading, image, provenance, source, document.createTextNode(" · "), license, suggestions, captionLabel, scene, actions);
    return card;
  }

  async function loadAssets() {
    const result = await request("/api/assets");
    assets = result.assets || [];
    assetList.replaceChildren();
    if (!assets.length) {
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = "No images imported. Original procedural graphics need no external assets.";
      assetList.appendChild(empty);
    } else {
      assets.forEach((asset) => assetList.appendChild(assetCard(asset)));
    }
    refreshShotAssetSelectors();
  }

  byId("assets-refresh").addEventListener("click", async () => {
    try {
      await loadAssets();
      setText("asset-status", "Asset manifest refreshed and file hashes checked when used.");
    } catch (error) {
      setText("asset-status", error.message);
    }
  });

  function fileAsBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onerror = () => reject(new Error("Could not read the selected image."));
      reader.onload = () => {
        const result = String(reader.result || "");
        const separator = result.indexOf(",");
        if (separator < 0) reject(new Error("Could not encode the selected image."));
        else resolve(result.slice(separator + 1));
      };
      reader.readAsDataURL(file);
    });
  }

  const licenses = {
    "CC0 1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "Public Domain Mark 1.0": "https://creativecommons.org/publicdomain/mark/1.0/",
    "Adobe Stock Standard License": "https://stock.adobe.com/license-terms",
  };

  byId("asset-import-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = byId("asset-import-button");
    const file = byId("asset-file").files[0];
    if (!file || file.size > 10 * 1024 * 1024) {
      setText("asset-status", "Choose a supported image no larger than 10 MiB.");
      return;
    }
    button.disabled = true;
    try {
      const candidate = {
        title: byId("asset-title").value,
        creator: byId("asset-creator").value,
        source_page: byId("asset-source-page").value,
        direct_source: byId("asset-direct-source").value,
        license_name: byId("asset-license").value,
        license_url: licenses[byId("asset-license").value],
      };
      const data = await fileAsBase64(file);
      await request("/api/assets/import", {
        method: "POST",
        body: JSON.stringify({
          data_base64: data,
          candidate,
          rights_confirmed: byId("asset-rights-confirmed").checked,
        }),
      });
      event.target.reset();
      setText("asset-status", "Image copied to the configured local assets folder and recorded in the manifest.");
      await loadAssets();
    } catch (error) {
      setText("asset-status", error.message);
    } finally {
      button.disabled = false;
    }
  });

  byId("asset-search-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = byId("asset-search-button");
    if (!webAssetsEnabled) {
      setText("asset-status", "Enable ALLOW_WEB_ASSETS=true only if you want web asset search.");
      return;
    }
    button.disabled = true;
    const results = byId("asset-search-results");
    results.replaceChildren();
    try {
      const data = await request("/api/assets/search", {
        method: "POST",
        body: JSON.stringify({ query: byId("asset-query").value, limit: 6 }),
      });
      data.candidates.forEach((candidate) => {
        const card = document.createElement("article");
        card.className = "source-card";
        const title = document.createElement("strong");
        title.textContent = candidate.title;
        const detail = document.createElement("p");
        detail.textContent = `${candidate.creator} · ${candidate.license_name}`;
        const link = document.createElement("a");
        link.href = candidate.source_page;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "Review source page and license";
        const download = document.createElement("button");
        download.type = "button";
        download.textContent = "Download this licensed image";
        download.addEventListener("click", async () => {
          download.disabled = true;
          try {
            await request("/api/assets/download", {
              method: "POST",
              body: JSON.stringify({ candidate }),
            });
            setText("asset-status", "Image downloaded after metadata re-verification.");
            await loadAssets();
          } catch (error) {
            setText("asset-status", error.message);
          } finally {
            download.disabled = false;
          }
        });
        card.append(title, detail, link, document.createTextNode(" · "), download);
        results.appendChild(card);
      });
      if (!data.candidates.length) setText("asset-status", "No candidates matched the exact license allowlist.");
    } catch (error) {
      setText("asset-status", error.message);
    } finally {
      button.disabled = false;
    }
  });

  byId("adobe-stock-search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const query = byId("adobe-stock-query").value.trim();
    if (!query || query.length > 160) {
      setText("asset-status", "Enter an Adobe Stock search term of 1-160 characters.");
      return;
    }
    const parameters = new URLSearchParams([
      ["filters[content_type:photo]", "1"],
      ["filters[content_type:illustration]", "1"],
      ["filters[content_type:zip_vector]", "1"],
      ["filters[content_type:video]", "0"],
      ["filters[content_type:template]", "0"],
      ["filters[content_type:3d]", "0"],
      ["filters[content_type:audio]", "0"],
      ["filters[include_stock_enterprise]", "0"],
      ["filters[is_editorial]", "0"],
      ["filters[content_type:image]", "1"],
      ["filters[free_collection]", "0"],
      ["k", query],
      ["order", "relevance"],
      ["limit", "100"],
      ["search_type", "filter-select"],
      ["search_page", "1"],
      ["price[$]", "1"],
      ["get_facets", "1"],
    ]);
    const link = byId("adobe-stock-open-link");
    link.href = `https://stock.adobe.com/search?${parameters.toString()}`;
    link.click();
    setText("asset-status", "Adobe Stock search opened if your browser allowed the new tab. If blocked, use the link below.");
  });

  function updateRenderButton() {
    let sourceRequired = false;
    try {
      const plan = JSON.parse(storyboard.value);
      sourceRequired = Boolean((plan.research_sources || []).length || (plan.fact_claims || []).length);
    } catch {
      sourceRequired = true;
    }
    renderButton.disabled =
      !renderApproved.checked || (sourceRequired && !sourcesApproved.checked);
  }

  function showJob(job) {
    setText("job-status", `${job.status}: ${job.message}`);
    byId("cancel-job").disabled =
      job.cancel_requested ||
      ["completed", "completed_with_fallbacks", "failed", "denied", "cancelled"].includes(job.status);
    const resultBox = byId("job-result");
    const paths = byId("job-paths");
    resultBox.textContent = job.report ? JSON.stringify(job.report, null, 2) : "";
    paths.textContent = job.report
      ? `Video: ${job.report.output_path}\nReview package: ${job.report.review_package_path}\nLogs: output/logs/jobs.jsonl`
      : "";
    byId("review-output").classList.add("hidden");
    if (job.report && ["completed", "completed_with_fallbacks"].includes(job.status)) {
      const videoUrl = `/api/jobs/${encodeURIComponent(job.job_id)}/files/final.mp4`;
      byId("video-preview").src = videoUrl;
      const links = byId("review-links");
      links.replaceChildren();
      [
        ["Download final video", "final.mp4"],
        ["Human review checklist", "human_review_checklist.md"],
        ["YouTube review metadata", "youtube_review_package.json"],
        ["Download captions", "captions.srt"],
      ].forEach(([label, filename]) => {
        const anchor = document.createElement("a");
        anchor.href = `/api/jobs/${encodeURIComponent(job.job_id)}/files/${filename}`;
        anchor.textContent = label;
        anchor.download = filename;
        links.appendChild(anchor);
      });
      byId("review-output").classList.remove("hidden");
    }

    const eventList = byId("job-events");
    eventList.replaceChildren();
    (job.events || []).forEach((event) => {
      const item = document.createElement("li");
      item.textContent = `${event.timestamp} · ${event.event}`;
      eventList.appendChild(item);
    });

    const pending = job.pending_action;
    if (pending) {
      activeApprovalId = pending.request_id;
      setText("tool-name", pending.tool);
      byId("tool-arguments").textContent = JSON.stringify(pending.arguments, null, 2);
      approvalBox.classList.remove("hidden");
    } else {
      activeApprovalId = null;
      approvalBox.classList.add("hidden");
    }
    if (job.error) resultBox.textContent = job.error;
  }

  async function refreshOutputs() {
    const list = byId("outputs");
    list.replaceChildren();
    try {
      const result = await request("/api/outputs");
      if (!result.jobs.length) {
        const empty = document.createElement("li");
        empty.className = "muted";
        empty.textContent = "No completed videos found.";
        list.appendChild(empty);
        return;
      }
      result.jobs.forEach((job) => {
        const item = document.createElement("li");
        item.textContent = `${job.path} (${job.size_bytes} bytes)`;
        list.appendChild(item);
      });
    } catch (error) {
      const item = document.createElement("li");
      item.textContent = `Could not list outputs: ${error.message}`;
      list.appendChild(item);
    }
  }

  async function pollJob() {
    if (!activeJobId) return;
    try {
      const job = await request(`/api/jobs/${encodeURIComponent(activeJobId)}`);
      showJob(job);
      if (["completed", "completed_with_fallbacks", "failed", "denied", "cancelled"].includes(job.status)) {
        clearTimeout(pollTimer);
        pollTimer = null;
        await refreshOutputs();
        return;
      }
    } catch (error) {
      setText("job-status", `Could not read render status: ${error.message}`);
    }
    pollTimer = setTimeout(pollJob, 1000);
  }

  async function decideOperation(approved) {
    if (!activeJobId || !activeApprovalId) return;
    const requestId = activeApprovalId;
    byId("approve-tool").disabled = true;
    byId("deny-tool").disabled = true;
    try {
      await request(`/api/jobs/${encodeURIComponent(activeJobId)}/approval`, {
        method: "POST",
        body: JSON.stringify({ request_id: requestId, approved }),
      });
      approvalBox.classList.add("hidden");
    } catch (error) {
      setText("job-status", error.message);
    } finally {
      byId("approve-tool").disabled = false;
      byId("deny-tool").disabled = false;
      if (!pollTimer) pollTimer = setTimeout(pollJob, 300);
    }
  }

  byId("diagnostics-button").addEventListener("click", loadDiagnostics);
  byId("outputs-button").addEventListener("click", refreshOutputs);
  brief.addEventListener("input", () => {
    setText("brief-count", `${brief.value.length.toLocaleString()} / 12,000`);
  });

  briefForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = byId("plan-button");
    button.disabled = true;
    setText("plan-status", "Asking local Granite for a structured storyboard…");
    try {
      const result = await request("/api/plan", {
        method: "POST",
        body: JSON.stringify({ brief: brief.value, sources: selectedSources }),
      });
      storyboard.value = JSON.stringify(result.plan, null, 2);
      storyboardPanel.classList.remove("hidden");
      renderApproved.checked = false;
      sourcesApproved.checked = false;
      refreshShotAssetSelectors();
      updateRenderButton();
      setText(
        "plan-status",
        result.plan.clarifications.length
          ? "Granite needs clarification. Answer the questions in the plan and remove them only after resolving them."
          : "Storyboard ready. Review the script, facts, sources, and each shot before approval."
      );
      storyboardPanel.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) {
      setText("plan-status", error.message);
    } finally {
      button.disabled = false;
    }
  });

  renderApproved.addEventListener("change", updateRenderButton);
  sourcesApproved.addEventListener("change", updateRenderButton);

  renderButton.addEventListener("click", async () => {
    if (renderButton.disabled) return;
    let plan;
    try {
      plan = JSON.parse(storyboard.value);
    } catch {
      setText("plan-status", "Storyboard is not valid JSON.");
      return;
    }
    renderButton.disabled = true;
    try {
      const job = await request("/api/render", {
        method: "POST",
        body: JSON.stringify({
          plan,
          approved: true,
          sources_approved: sourcesApproved.checked,
          include_narration: byId("include-narration").checked,
        }),
      });
      activeJobId = job.job_id;
      jobPanel.classList.remove("hidden");
      showJob(job);
      pollJob();
      jobPanel.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) {
      setText("plan-status", error.message);
      updateRenderButton();
    }
  });

  byId("approve-tool").addEventListener("click", () => decideOperation(true));
  byId("deny-tool").addEventListener("click", () => decideOperation(false));
  byId("cancel-job").addEventListener("click", async () => {
    if (!activeJobId) return;
    byId("cancel-job").disabled = true;
    try {
      const job = await request(`/api/jobs/${encodeURIComponent(activeJobId)}/cancel`, {
        method: "POST",
      });
      showJob(job);
      setText("job-status", `${job.status}: ${job.message}`);
    } catch (error) {
      setText("job-status", error.message);
      byId("cancel-job").disabled = false;
    }
  });

  byId("analytics-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const file = byId("analytics-file").files[0];
    if (!file || file.size > 2 * 1024 * 1024) {
      setText("analytics-status", "Choose a CSV file no larger than 2 MiB.");
      return;
    }
    byId("analytics-button").disabled = true;
    byId("analytics-result").textContent = "";
    setText("analytics-status", "Analyzing your selected CSV locally…");
    try {
      const csvText = await file.text();
      const result = await request("/api/analytics/import", {
        method: "POST",
        body: JSON.stringify({ csv_text: csvText }),
      });
      byId("analytics-result").textContent = JSON.stringify(result, null, 2);
      setText("analytics-status", "Aggregate report saved locally. No raw export is retained.");
    } catch (error) {
      setText("analytics-status", error.message);
    } finally {
      byId("analytics-button").disabled = false;
    }
  });

  loadDiagnostics();
  refreshOutputs();
});
