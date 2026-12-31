const state = {
  snapshot: null,
  projectId: null,
  tab: "overview",
  view: "workspace",
  lang: detectLanguage(),
};

const els = {
  workspacePath: document.getElementById("workspace-path"),
  connectionsPanel: document.getElementById("connections-panel"),
  projectList: document.getElementById("project-list"),
  empty: document.getElementById("empty"),
  guide: document.getElementById("guide"),
  projectView: document.getElementById("project-view"),
  projectId: document.getElementById("project-id"),
  projectTitle: document.getElementById("project-title"),
  projectMeta: document.getElementById("project-meta"),
  statusPills: document.getElementById("status-pills"),
  preview: document.getElementById("preview"),
  previewTitle: document.getElementById("preview-title"),
  previewBody: document.getElementById("preview-body"),
};

document.getElementById("refresh").addEventListener("click", loadSnapshot);
document.getElementById("preview-close").addEventListener("click", () => els.preview.classList.add("hidden"));
document.querySelectorAll(".tabs button").forEach((button) => {
  button.addEventListener("click", () => {
    state.tab = button.dataset.tab;
    render();
  });
});
document.querySelectorAll(".view-switch button").forEach((button) => {
  button.addEventListener("click", () => {
    state.view = button.dataset.view;
    render();
  });
});
document.querySelectorAll(".lang-switch button").forEach((button) => {
  button.addEventListener("click", () => setLanguage(button.dataset.lang));
});

function setLanguage(lang) {
  state.lang = lang === "zh-TW" ? "zh-TW" : "en";
  localStorage.setItem(LANG_KEY, state.lang);
  applyStaticLanguage();
  render();
}

function applyStaticLanguage() {
  document.documentElement.lang = state.lang === "zh-TW" ? "zh-TW" : "en";
  document.title = t(state.lang, "pageTitle");
  document.querySelectorAll("[data-i18n]").forEach((node) => {
    node.textContent = t(state.lang, node.dataset.i18n);
  });
  document.querySelector(".lang-switch").setAttribute("aria-label", t(state.lang, "language"));
  document.querySelectorAll(".lang-switch button").forEach((button) => {
    button.classList.toggle("active", button.dataset.lang === state.lang);
  });
  if (state.snapshot) {
    els.workspacePath.textContent = state.snapshot.workspace || "workspace/";
  }
}

async function loadSnapshot() {
  const response = await fetch("/api/snapshot");
  state.snapshot = await response.json();
  els.workspacePath.textContent = state.snapshot.workspace || "workspace/";
  const projects = state.snapshot.projects || [];
  if (!projects.length) {
    state.projectId = null;
    state.view = "workspace";
  } else if (!state.projectId || !projects.some((project) => project.id === state.projectId)) {
    state.projectId = projects[0].id;
  }
  render();
}

function currentProject() {
  return (state.snapshot.projects || []).find((project) => project.id === state.projectId);
}

function render() {
  if (!state.snapshot) return;
  applyStaticLanguage();
  document.querySelectorAll(".view-switch button").forEach((button) => {
    button.classList.toggle("active", button.dataset.view === state.view);
  });
  renderConnections();
  renderList();
  const projects = state.snapshot.projects || [];
  if (state.view === "guide") {
    els.guide.classList.remove("hidden");
    els.empty.classList.add("hidden");
    els.projectView.classList.add("hidden");
    renderGuide(false);
    return;
  }
  els.guide.classList.add("hidden");
  if (!projects.length) {
    els.empty.classList.remove("hidden");
    els.projectView.classList.add("hidden");
    renderEmpty();
    return;
  }
  els.empty.classList.add("hidden");
  renderProject();
}

function renderList() {
  els.projectList.innerHTML = "";
  const projects = state.snapshot.projects || [];
  if (!projects.length) {
    els.projectList.innerHTML = `<p class='muted'>${escapeHtml(t(state.lang, "noProjects"))}</p>`;
    return;
  }
  for (const project of projects) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = project.id === state.projectId && state.view === "workspace" ? "active" : "";
    button.innerHTML = `<strong>${escapeHtml(project.id)}</strong><br><span class="muted">${escapeHtml(project.language || t(state.lang, "languageUnset"))} · ${escapeHtml(t(state.lang, "episodeCount", { count: project.episodes.length }))}</span>`;
    button.addEventListener("click", () => {
      state.projectId = project.id;
      state.view = "workspace";
      render();
    });
    els.projectList.appendChild(button);
  }
}

function renderEmpty() {
  const setup = state.snapshot.setup || {};
  els.empty.innerHTML = `
    <p class="eyebrow">${escapeHtml(t(state.lang, "firstRun"))}</p>
    <h2>${escapeHtml(t(state.lang, "noProjectYet"))}</h2>
    <p>${escapeHtml(t(state.lang, "readOnlyWorkspace"))}</p>
    ${renderSetupStatus(setup)}
    ${renderNow(state.snapshot.next_steps || [])}
    <p class="muted">${escapeHtml(t(state.lang, "cliFallback"))}</p>
    ${renderSampleLayout(setup)}
    <h3 class="section-title">${escapeHtml(t(state.lang, "pipelineGuide"))}</h3>
    ${renderGuidelines(state.snapshot.guidelines || [], currentGuidelineId(state.snapshot.next_steps || []))}
  `;
  bindCommands(els.empty);
}

function renderGuide(compact) {
  const setup = state.snapshot.setup || {};
  const steps = currentNextSteps();
  els.guide.innerHTML = `
    <p class="eyebrow">${escapeHtml(t(state.lang, "guideline"))}</p>
    <h2>${escapeHtml(t(state.lang, "howToUse"))}</h2>
    <p class="muted">${escapeHtml(t(state.lang, "followSteps"))}</p>
    ${compact ? "" : renderSetupStatus(setup)}
    ${renderNow(steps)}
    <h3 class="section-title">${escapeHtml(t(state.lang, "pipelineGuide"))}</h3>
    ${renderGuidelines(state.snapshot.guidelines || [], currentGuidelineId(steps))}
    ${renderSampleLayout(setup)}
    <p class="muted">${escapeHtml(t(state.lang, "cliFallback"))} ${escapeHtml(t(state.lang, "dashboardLimits"))}</p>
  `;
  bindCommands(els.guide);
}

function currentNextSteps() {
  const project = currentProject();
  if (project && (project.next_steps || []).length) return project.next_steps;
  return state.snapshot.next_steps || [];
}

function renderConnections() {
  const connections = state.snapshot.connections || {};
  const project = currentProject();
  const items = [...(connections.items || [])];
  if (project && project.readiness && project.readiness.items) {
    items.push(...project.readiness.items);
  }
  const localReady = Boolean(connections.local_ready);
  const paidReady = Boolean(connections.paid_generation_ready);
  const projectReady = project ? Boolean((project.readiness || {}).ready) : false;
  const summary = [
    pill(localReady ? t(state.lang, "localReady") : t(state.lang, "localNotReady"), localReady ? "good" : "bad"),
    pill(paidReady ? t(state.lang, "paidReady") : t(state.lang, "paidNotReady"), paidReady ? "good" : "warn"),
  ];
  if (project) {
    summary.push(pill(projectReady ? t(state.lang, "projectReady") : t(state.lang, "projectNotReady"), projectReady ? "good" : "warn"));
  }
  els.connectionsPanel.innerHTML = `
    <article class="connections-board">
      <div class="connections-head">
        <div>
          <p class="eyebrow">${escapeHtml(t(state.lang, "statusBoard"))}</p>
          <h2>${escapeHtml(t(state.lang, "connectionsTitle"))}</h2>
          <p class="muted">${escapeHtml(t(state.lang, "connectionsHint"))}</p>
        </div>
        <div class="pills">${summary.join("")}</div>
      </div>
      ${renderConnectionTable(items)}
      ${renderConnectPanel(project)}
    </article>
  `;
  bindConnect(els.connectionsPanel);
}

function renderConnectPanel(project) {
  const connect = (state.snapshot.connections || {}).connect || {};
  const urls = connect.urls || {};
  const confirmed = connect.confirmed || {};
  const episode = project && (project.episodes || [])[0];
  const external = project && (project.authoring || {}).mode === "external";
  return `
    <h3 class="section-title">${escapeHtml(t(state.lang, "connectTitle"))}</h3>
    <p class="muted">${escapeHtml(t(state.lang, "connectHint"))}</p>
    <div class="connect-grid">
      <article class="connect-card">
        <h3>${escapeHtml(t(state.lang, "usageCard"))}</h3>
        <p>${escapeHtml(t(state.lang, "usageHelp"))}</p>
        <div class="connect-actions">
          <a href="${escapeHtml(urls.cursor_usage || "https://cursor.com/dashboard")}" target="_blank" rel="noreferrer">${escapeHtml(t(state.lang, "openUsage"))}</a>
        </div>
        <label for="usage-percent">${escapeHtml(t(state.lang, "usagePercent"))}</label>
        <input id="usage-percent" type="number" min="0" max="1000" step="0.1" />
        <div class="connect-actions">
          <button type="button" data-connect="usage">${escapeHtml(t(state.lang, "saveUsage"))}</button>
        </div>
        <p class="connect-status muted" data-status="usage"></p>
      </article>
      <article class="connect-card">
        <h3>${escapeHtml(t(state.lang, "museCard"))}</h3>
        <p>${escapeHtml(confirmed.muse ? t(state.lang, "readyYes") : t(state.lang, "readyNo"))}</p>
        <div class="connect-actions">
          <a href="${escapeHtml(urls.muse || "https://muse.ai/")}" target="_blank" rel="noreferrer">${escapeHtml(t(state.lang, "openMuse"))}</a>
          <button type="button" data-connect="confirm" data-target="muse">${escapeHtml(t(state.lang, "confirmConnect"))}</button>
        </div>
        ${project ? `
          <label for="muse-pages">${escapeHtml(t(state.lang, "instagramPages"))}</label>
          <input id="muse-pages" type="text" />
          <div class="connect-actions">
            <button type="button" data-connect="muse-export">${escapeHtml(t(state.lang, "exportMuse"))}</button>
            <button type="button" data-connect="copy-prompt" data-kind="muse">${escapeHtml(t(state.lang, "copyPrompt"))}</button>
          </div>
          <label for="muse-paste">${escapeHtml(t(state.lang, "musePaste"))}</label>
          <textarea id="muse-paste"></textarea>
          <div class="connect-actions">
            <button type="button" data-connect="muse-import">${escapeHtml(t(state.lang, "importMuse"))}</button>
          </div>
        ` : `<p class="muted">${escapeHtml(t(state.lang, "connectNeedProject"))}</p>`}
        <p class="connect-status muted" data-status="muse"></p>
      </article>
      <article class="connect-card">
        <h3>${escapeHtml(t(state.lang, "claudeCard"))}</h3>
        <p>${escapeHtml(confirmed.claude ? t(state.lang, "readyYes") : t(state.lang, "readyNo"))}</p>
        <div class="connect-actions">
          <a href="${escapeHtml(urls.claude || "https://claude.ai/")}" target="_blank" rel="noreferrer">${escapeHtml(t(state.lang, "openClaude"))}</a>
          <button type="button" data-connect="confirm" data-target="claude">${escapeHtml(t(state.lang, "confirmConnect"))}</button>
        </div>
        ${!project ? `<p class="muted">${escapeHtml(t(state.lang, "connectNeedProject"))}</p>` : ""}
        ${project && !episode ? `<p class="muted">${escapeHtml(t(state.lang, "connectNeedEpisode"))}</p>` : ""}
        ${project && episode && !external ? `<p class="muted">${escapeHtml(t(state.lang, "connectNeedExternal"))}</p>` : ""}
        ${project && episode && external ? `
          <label for="claude-blank">${escapeHtml(t(state.lang, "claudeBlank"))}</label>
          <input id="claude-blank" type="text" placeholder="[BLANK]" />
          <div class="connect-actions">
            <button type="button" data-connect="claude-export">${escapeHtml(t(state.lang, "exportClaude"))}</button>
            <button type="button" data-connect="copy-prompt" data-kind="claude">${escapeHtml(t(state.lang, "copyPrompt"))}</button>
          </div>
          <label for="claude-paste">${escapeHtml(t(state.lang, "claudePaste"))}</label>
          <textarea id="claude-paste"></textarea>
          <div class="connect-actions">
            <button type="button" data-connect="claude-import">${escapeHtml(t(state.lang, "importClaude"))}</button>
          </div>
        ` : ""}
        <p class="connect-status muted" data-status="claude"></p>
      </article>
      <article class="connect-card">
        <h3>${escapeHtml(t(state.lang, "instagramCard"))}</h3>
        <p>${escapeHtml(confirmed.instagram ? t(state.lang, "readyYes") : t(state.lang, "readyNo"))}</p>
        <div class="connect-actions">
          <a href="${escapeHtml(urls.instagram || "https://www.instagram.com/accounts/login/")}" target="_blank" rel="noreferrer">${escapeHtml(t(state.lang, "openInstagram"))}</a>
          <a href="${escapeHtml(urls.muse || "https://muse.ai/")}" target="_blank" rel="noreferrer">${escapeHtml(t(state.lang, "openMuse"))}</a>
          <button type="button" data-connect="confirm" data-target="instagram">${escapeHtml(t(state.lang, "confirmConnect"))}</button>
        </div>
        <p class="connect-status muted" data-status="instagram"></p>
      </article>
    </div>
  `;
}

async function postJson(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "Request failed");
  return payload;
}

function setConnectStatus(root, key, message, bad) {
  const node = root.querySelector(`[data-status="${key}"]`);
  if (!node) return;
  node.textContent = message;
  node.style.color = bad ? "var(--bad)" : "var(--good)";
}

function bindConnect(root) {
  if (!root) return;
  root.querySelectorAll("[data-connect]").forEach((button) => {
    button.addEventListener("click", async () => {
      const project = currentProject();
      const episode = project && (project.episodes || [])[0];
      const action = button.dataset.connect;
      try {
        if (action === "usage") {
          const value = root.querySelector("#usage-percent").value;
          await postJson("/api/cursor-usage", { percent_used: value });
          setConnectStatus(root, "usage", t(state.lang, "saved"), false);
          await loadSnapshot();
          return;
        }
        if (action === "confirm") {
          await postJson("/api/connect", { target: button.dataset.target });
          setConnectStatus(root, button.dataset.target, t(state.lang, "saved"), false);
          await loadSnapshot();
          return;
        }
        if (!project) throw new Error(t(state.lang, "connectNeedProject"));
        if (action === "muse-export") {
          const pages = (root.querySelector("#muse-pages") || {}).value || "";
          const result = await postJson("/api/muse/export", { project: project.id, pages });
          setConnectStatus(root, "muse", result.prompt_path || t(state.lang, "saved"), false);
          await loadSnapshot();
          return;
        }
        if (action === "muse-import") {
          const paste = (root.querySelector("#muse-paste") || {}).value || "";
          await postJson("/api/muse/import", { project: project.id, paste });
          setConnectStatus(root, "muse", t(state.lang, "saved"), false);
          await loadSnapshot();
          return;
        }
        if (action === "claude-export") {
          if (!episode) throw new Error(t(state.lang, "connectNeedEpisode"));
          const blank = (root.querySelector("#claude-blank") || {}).value || "";
          const result = await postJson("/api/claude/export", {
            project: project.id,
            episode: episode.id,
            blank,
            mode: "NEW_EPISODE",
          });
          setConnectStatus(root, "claude", result.prompt_path || t(state.lang, "saved"), false);
          await loadSnapshot();
          return;
        }
        if (action === "claude-import") {
          if (!episode) throw new Error(t(state.lang, "connectNeedEpisode"));
          const paste = (root.querySelector("#claude-paste") || {}).value || "";
          await postJson("/api/claude/import", { project: project.id, episode: episode.id, paste });
          setConnectStatus(root, "claude", t(state.lang, "saved"), false);
          await loadSnapshot();
          return;
        }
        if (action === "copy-prompt") {
          if (!project) throw new Error(t(state.lang, "connectNeedProject"));
          const kind = button.dataset.kind;
          const episodeQuery = kind === "claude" && episode ? `&episode=${encodeURIComponent(episode.id)}` : "";
          const response = await fetch(`/api/prompt?project=${encodeURIComponent(project.id)}&kind=${encodeURIComponent(kind)}${episodeQuery}`);
          const payload = await response.json();
          if (!payload.text) throw new Error(payload.error || t(state.lang, "connectNeedProject"));
          const copied = await copyText(payload.text);
          setConnectStatus(root, kind, copied ? t(state.lang, "copied") : t(state.lang, "copy"), !copied);
        }
      } catch (error) {
        const key = action === "usage" ? "usage" : action && action.startsWith("claude") ? "claude" : action === "confirm" ? button.dataset.target : action && action.startsWith("copy") ? button.dataset.kind : "muse";
        setConnectStatus(root, key, error.message || String(error), true);
      }
    });
  });
}

function renderConnectionTable(items) {
  if (!items.length) return `<p class="muted">${escapeHtml(t(state.lang, "noConnections"))}</p>`;
  const rows = items.map((item) => {
    const tone = item.tone || (item.ready ? "good" : "warn");
    const readyLabel = item.ready ? t(state.lang, "readyYes") : t(state.lang, "readyNo");
    return `<tr>
      <td><strong>${escapeHtml(translateConnectionLabel(state.lang, item))}</strong></td>
      <td><span class="connection-ready ${tone}">${escapeHtml(readyLabel)}</span></td>
      <td>${escapeHtml(translateConnectionStatus(state.lang, item.status))}</td>
      <td>${escapeHtml(item.detail || "")}${item.next_action ? `<p class="connection-detail">${escapeHtml(item.next_action)}</p>` : ""}</td>
    </tr>`;
  }).join("");
  return `<table class="connection-table">
    <thead><tr>
      <th>${escapeHtml(t(state.lang, "connectionName"))}</th>
      <th>${escapeHtml(t(state.lang, "readyColumn"))}</th>
      <th>${escapeHtml(t(state.lang, "status"))}</th>
      <th>${escapeHtml(t(state.lang, "connectionDetail"))}</th>
    </tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

function renderSetupStatus(setup) {
  const tools = setup.tools || {};
  const connections = (state.snapshot && state.snapshot.connections) || {};
  const higgsfieldCli = (connections.items || []).find((item) => item.id === "higgsfield_cli") || {};
  const higgsfield = (connections.items || []).find((item) => item.id === "higgsfield_connection") || {};
  const pills = [
    pill(setup.workspace_exists ? t(state.lang, "workspaceReady") : t(state.lang, "workspaceMissing"), setup.workspace_exists ? "good" : "bad"),
    pill(setup.has_projects ? t(state.lang, "projectCount", { count: (setup.project_names || []).length }) : t(state.lang, "noPrivateProject"), setup.has_projects ? "good" : "warn"),
    pill(tools.python && tools.python.ok ? t(state.lang, "pythonFound") : t(state.lang, "pythonMissing"), tools.python && tools.python.ok ? "good" : "bad"),
    pill(tools.ffmpeg && tools.ffmpeg.ok ? t(state.lang, "ffmpegFound") : t(state.lang, "ffmpegMissing"), tools.ffmpeg && tools.ffmpeg.ok ? "good" : "warn"),
    pill(tools.ffprobe && tools.ffprobe.ok ? t(state.lang, "ffprobeFound") : t(state.lang, "ffprobeMissing"), tools.ffprobe && tools.ffprobe.ok ? "good" : "warn"),
    pill(tools.gitignore && tools.gitignore.ok ? t(state.lang, "workspaceIgnored") : t(state.lang, "gitignoreAttention"), tools.gitignore && tools.gitignore.ok ? "good" : "bad"),
    pill(
      higgsfieldCli.ready ? t(state.lang, "higgsfieldCliReady") : t(state.lang, "higgsfieldCliOptional"),
      higgsfieldCli.ready ? "good" : "warn",
    ),
    pill(
      higgsfield.ready ? t(state.lang, "higgsfieldConnected") : t(state.lang, "higgsfieldNotConnected"),
      higgsfield.ready ? "good" : "warn",
    ),
  ];
  return `<div class="pills status-row">${pills.join("")}</div>`;
}

function renderNow(steps) {
  if (!steps.length) return `<p class='muted'>${escapeHtml(t(state.lang, "noNextStep"))}</p>`;
  const [first, ...rest] = steps.map((raw) => translateStep(state.lang, raw));
  return `
    <article class="now-card">
      <div class="now-head">
        <div>
          <p class="eyebrow">${escapeHtml(t(state.lang, "doThisNow"))}</p>
          <strong>${escapeHtml(first.title || "")}</strong>
        </div>
        ${pill(t(state.lang, "youAreHere"), "warn")}
      </div>
      <p>${escapeHtml(first.detail || "")}</p>
      ${first.command ? renderCommand(first.command) : ""}
    </article>
    ${rest.length ? `<h3 class="section-title">${escapeHtml(t(state.lang, "alsoWaiting"))}</h3>${renderTaskList(rest)}` : ""}
  `;
}

function renderTaskList(steps) {
  return `<ol class="task-list">${steps.map((step, index) => `
    <li class="task-row">
      <div>
        <span class="task-index">${index + 2}</span>
        <strong>${escapeHtml(step.title || "")}</strong>
        <p class="muted">${escapeHtml(step.detail || "")}</p>
        ${step.command ? renderCommand(step.command) : ""}
      </div>
    </li>`).join("")}</ol>`;
}

function renderSteps(steps) {
  if (!steps.length) return `<p class='muted'>${escapeHtml(t(state.lang, "noNextStep"))}</p>`;
  return renderNow(steps);
}

function renderGuidelines(guidelines, currentId) {
  const currentIndex = guidelines.findIndex((item) => item.id === currentId);
  return `<div class="guide-list">${guidelines.map((raw, index) => {
    const item = translateGuideline(state.lang, raw);
    const tone = currentIndex === -1 ? "" : index < currentIndex ? "is-done" : index === currentIndex ? "is-current" : "";
    const label = currentIndex === -1
      ? t(state.lang, "stepN", { n: index + 1 })
      : index < currentIndex
        ? t(state.lang, "doneStep")
        : index === currentIndex
          ? t(state.lang, "currentStep")
          : t(state.lang, "upcomingStep");
    return `
    <article class="guide-step ${tone}">
      <div class="guide-step-head">
        <p class="eyebrow">${escapeHtml(t(state.lang, "stepN", { n: index + 1 }))} · ${escapeHtml(label)}</p>
      </div>
      <strong>${escapeHtml(item.title || "")}</strong>
      <p>${escapeHtml(item.detail || "")}</p>
      ${(item.commands || []).map((command) => renderCommand(command)).join("")}
    </article>`;
  }).join("")}</div>`;
}

function currentGuidelineId(steps) {
  const map = {
    create_workspace: "init",
    check_local_tools: "init",
    finish_workspace_setup: "init",
    inspect_public_layout: "create",
    create_private_series: "create",
    refresh_dashboard: "create",
    open_series_customize: "customize",
    finish_customization: "customize",
    add_character_sheets: "references",
    export_reel_prompt: "references",
    import_reel_notes: "references",
    create_first_episode: "episode",
    finish_manual_handoff: "episode",
    complete_draft: "episode",
    run_story_qa: "qa",
    plan_episode: "produce",
    review_assets: "produce",
    assemble_review: "finish",
    series_ready: "finish",
    install_ffmpeg: "init",
    install_python: "init",
  };
  return map[(steps[0] || {}).id] || "";
}

function renderCommand(command) {
  return `<div class="command"><code>${escapeHtml(command)}</code><button type="button" class="copy-btn" data-copy="${escapeHtml(command)}">${escapeHtml(t(state.lang, "copy"))}</button></div>`;
}

function bindCommands(root) {
  if (!root) return;
  root.querySelectorAll(".copy-btn").forEach((button) => {
    button.addEventListener("click", async () => {
      const value = button.dataset.copy || "";
      const copied = await copyText(value);
      button.textContent = copied ? t(state.lang, "copied") : t(state.lang, "copy");
    });
  });
  root.querySelectorAll("[data-open-tab]").forEach((button) => {
    button.addEventListener("click", () => {
      state.tab = button.dataset.openTab;
      render();
    });
  });
}

function renderSampleLayout(setup) {
  const files = setup.sample_files || [];
  const listing = files.length
    ? `<ul class="sample-files">${files.map((path) => `<li><code>${escapeHtml(path)}</code></li>`).join("")}</ul>`
    : `<p class="muted">${escapeHtml(t(state.lang, "inspectSample"))}</p>`;
  return `
    <article class="ref-block">
      <h3>${escapeHtml(t(state.lang, "publicLayout"))}</h3>
      <p>${escapeHtml(t(state.lang, "publicLayoutDetail"))}</p>
      ${listing}
    </article>
  `;
}

function renderProject() {
  const project = currentProject();
  if (!project) return;
  els.projectView.classList.remove("hidden");
  els.projectId.textContent = project.id;
  els.projectTitle.textContent = (project.branding && project.branding.series_title) || project.id;
  els.projectMeta.textContent = [
    project.language,
    project.aspect_ratio,
    t(state.lang, "pov", { mode: project.story_pov.mode || "selectable" }),
    t(state.lang, "authoring", { mode: project.authoring.mode || "internal" }),
  ].filter(Boolean).join(" · ");
  els.statusPills.innerHTML = [
    pill(project.customization.ready ? t(state.lang, "customizationReady") : t(state.lang, "customizationBlocked"), project.customization.ready ? "good" : "bad"),
    pill(project.character_sheets.ready === false ? t(state.lang, "sheetsAttention") : t(state.lang, "sheetsChecked"), project.character_sheets.ready === false ? "warn" : "good"),
    reelPill(project),
  ].join("");
  document.querySelectorAll(".tabs button").forEach((button) => {
    button.classList.toggle("active", button.dataset.tab === state.tab);
  });
  for (const name of ["overview", "references", "episodes", "files"]) {
    document.getElementById(`tab-${name}`).classList.toggle("hidden", state.tab !== name);
  }
  renderOverview(project);
  renderReferences(project);
  renderEpisodes(project);
  renderFiles(project);
}

function renderOverview(project) {
  const missing = (project.customization.missing || [])
    .map((item) => `<div class="missing"><strong>${escapeHtml(translateFactorName(state.lang, item.factor))}</strong><p>${escapeHtml(translateFactorAsk(state.lang, item))}</p></div>`)
    .join("") || `<div class="card"><p>${escapeHtml(t(state.lang, "customizationClear"))}</p></div>`;
  const overview = document.getElementById("tab-overview");
  overview.innerHTML = `
    ${renderNow(project.next_steps || [])}
    <h3 class="section-title">${escapeHtml(t(state.lang, "blockers"))}</h3>
    ${missing}
    <h3 class="section-title">${escapeHtml(t(state.lang, "seriesSetup"))}</h3>
    <div class="cards">
      <article class="card"><h3>${escapeHtml(t(state.lang, "characters"))}</h3><p>${project.characters.map((item) => escapeHtml(item.name || item.id)).join(", ") || escapeHtml(t(state.lang, "none"))}</p></article>
      <article class="card"><h3>${escapeHtml(t(state.lang, "models"))}</h3><p>${escapeHtml(t(state.lang, "generationMode"))}: ${escapeHtml(project.generation.mode || "cli")}<br>${escapeHtml(t(state.lang, "image"))}: ${escapeHtml(project.generation.image_model || t(state.lang, "unset"))}<br>${escapeHtml(t(state.lang, "video"))}: ${escapeHtml(project.generation.video_model || t(state.lang, "unset"))}<br>${escapeHtml(t(state.lang, "audio"))}: ${escapeHtml(project.generation.audio_model || t(state.lang, "unset"))}</p></article>
      <article class="card"><h3>${escapeHtml(t(state.lang, "platforms"))}</h3><p>${escapeHtml((project.platforms && project.platforms.primary) || t(state.lang, "unset"))}</p></article>
      <article class="card"><h3>${escapeHtml(t(state.lang, "museTitle"))}</h3><p>${escapeHtml(reelSummary(project))}</p><p class="muted">${escapeHtml(t(state.lang, "openReferences"))}</p><button type="button" class="text-btn" data-open-tab="references">${escapeHtml(t(state.lang, "viewDetails"))}</button></article>
    </div>
    ${renderEpisodeGlance(project)}
  `;
  bindFileLinks(overview, project.id);
  bindCommands(overview);
}

function renderEpisodeGlance(project) {
  const episodes = project.episodes || [];
  if (!episodes.length) {
    return `<h3 class="section-title">${escapeHtml(t(state.lang, "episodes"))}</h3><p class="muted">${escapeHtml(t(state.lang, "noEpisodes"))}</p>${renderCommand(`agentic-video episode create --project ${project.id} --episode ep01`)}`;
  }
  return `
    <h3 class="section-title">${escapeHtml(t(state.lang, "episodes"))}</h3>
    <div class="cards">${episodes.map((episode) => `
      <article class="card">
        <h3>${escapeHtml(episode.id)}</h3>
        <p>${escapeHtml(t(state.lang, "state"))}: ${escapeHtml(episode.state)}${episode.stage ? ` · ${escapeHtml(episode.stage)}` : ""}${episode.status ? ` · ${escapeHtml(episode.status)}` : ""}</p>
        <p class="muted">${escapeHtml(t(state.lang, "handoff"))}: ${escapeHtml(episode.manual_handoff || t(state.lang, "noneValue"))}</p>
        <p class="muted">${escapeHtml(t(state.lang, "approvalGates"))}: ${escapeHtml(t(state.lang, "script"))} ${yesNo(episode.approvals.script)}, ${escapeHtml(t(state.lang, "preflight"))} ${yesNo(episode.approvals.preflight)}, ${escapeHtml(t(state.lang, "assets"))} ${yesNo(episode.approvals.assets)}, ${escapeHtml(t(state.lang, "final"))} ${yesNo(episode.approvals.final)}</p>
      </article>`).join("")}</div>
  `;
}

function renderReferences(project) {
  const refs = project.references || {};
  const present = (refs.files || []).filter((file) => file.exists);
  const missing = (refs.files || []).filter((file) => !file.exists);
  const files = present.map((file) => `
    <article class="ref-block">
      <h3>${escapeHtml(file.path)}</h3>
      <pre>${escapeHtml(file.preview || "")}</pre>
    </article>
  `).join("");
  const missingBlock = missing.length
    ? `<article class="ref-block"><h3>${escapeHtml(t(state.lang, "missingFiles"))}</h3><ul class="missing-list">${missing.map((file) => `<li><code>${escapeHtml(file.path)}</code></li>`).join("")}</ul><p class="muted">${escapeHtml(t(state.lang, "referenceMissing"))}</p></article>`
    : "";
  const sheets = (refs.character_sheet_images || []).map((path) => `
    <figure>
      <img alt="${escapeHtml(path)}" src="/media?project=${encodeURIComponent(project.id)}&path=${encodeURIComponent(path)}">
      <figcaption class="muted">${escapeHtml(path)}</figcaption>
    </figure>
  `).join("") || `<p class='muted'>${escapeHtml(t(state.lang, "noSheetImages"))}</p>`;
  const references = document.getElementById("tab-references");
  references.innerHTML = `
    ${renderMusePanel(project)}
    <article class="ref-block">
      <h3>${escapeHtml(t(state.lang, "characterSheets"))}</h3>
      <div class="sheet-grid">${sheets}</div>
    </article>
    ${files}
    ${missingBlock}
  `;
  bindFileLinks(references, project.id);
  bindCommands(references);
}

function reelPill(project) {
  const reel = project.reel_reference_status || {};
  if (!reel.needed) return pill(t(state.lang, "reelOptionalShort"), "good");
  if ((project.references || {}).reel_style_ready) return pill(t(state.lang, "reelImported"), "good");
  if (reel.awaiting_muse || reel.status === "AWAITING_MANUAL_INPUT") return pill(t(state.lang, "reelAwaiting"), "warn");
  return pill(t(state.lang, "reelMissing"), "warn");
}

function reelSummary(project) {
  const reel = project.reel_reference_status || {};
  if (!reel.needed) return t(state.lang, "reelOptional");
  if ((project.references || {}).reel_style_ready) return t(state.lang, "reelImported");
  if (reel.awaiting_muse || reel.status === "AWAITING_MANUAL_INPUT") return t(state.lang, "reelAwaiting");
  return t(state.lang, "reelMissing");
}

function museFileLinks(project, files) {
  const links = [];
  if (files.prompt) links.push(fileButton(project.id, "references/muse-reel-prompt.md", "references/muse-reel-prompt.md"));
  if (files.style) links.push(fileButton(project.id, "references/reel-style.md", "references/reel-style.md"));
  if (files.imported_paste) links.push(fileButton(project.id, "references/reel-reference-import.md", "references/reel-reference-import.md"));
  if (files.status_file) links.push(fileButton(project.id, "references/reel-reference-status.json", "references/reel-reference-status.json"));
  return links.join(" ") || "";
}

function bindFileLinks(root, projectId) {
  if (!root) return;
  root.querySelectorAll(".file-link").forEach((button) => {
    button.addEventListener("click", () => openPreview(projectId, button.dataset.path));
  });
}

function renderMusePanel(project) {
  const reel = project.reel_reference_status || {};
  const refs = project.references || {};
  const commands = reel.commands || {};
  const pages = (reel.pages || []).map((page) => {
    const handle = page.handle || page;
    const url = page.url || "";
    return `<li><code>${escapeHtml(handle)}</code>${url ? ` · ${escapeHtml(url)}` : ""}</li>`;
  }).join("");
  const files = reel.files || {};
  const note = reel.needed
    ? translateKnownDetail(state.lang, reel.next_action || "")
    : t(state.lang, "museEnable");
  return `
    <article class="ref-block muse-panel">
      <h3>${escapeHtml(t(state.lang, "museTitle"))}</h3>
      <p>${escapeHtml(t(state.lang, "needed"))}: ${reel.needed ? t(state.lang, "yes") : t(state.lang, "no")} · ${escapeHtml(t(state.lang, "museRequired"))}: ${reel.required ? t(state.lang, "yes") : t(state.lang, "no")} · ${escapeHtml(t(state.lang, "status"))}: ${escapeHtml(reel.needed ? (reel.status || "MISSING") : t(state.lang, "reelOptionalStatus"))} · ${escapeHtml(t(state.lang, "notesReady"))}: ${refs.reel_style_ready ? t(state.lang, "yes") : t(state.lang, "no")}</p>
      <p>${escapeHtml(t(state.lang, "museSource"))}: ${escapeHtml(reel.source || "muse")}</p>
      <p>${escapeHtml(t(state.lang, "musePages"))}:</p>
      ${pages ? `<ul class="sample-files">${pages}</ul>` : `<p class="muted">${escapeHtml(t(state.lang, "museNoPages"))}</p>`}
      <p>${escapeHtml(t(state.lang, "musePromptExported"))}: ${files.prompt ? t(state.lang, "yes") : t(state.lang, "no")} · ${escapeHtml(t(state.lang, "musePasteImported"))}: ${files.imported_paste ? t(state.lang, "yes") : t(state.lang, "no")} · ${escapeHtml(t(state.lang, "museStyleFile"))}: ${files.style ? t(state.lang, "yes") : t(state.lang, "no")}</p>
      <p>${museFileLinks(project, files)}</p>
      <p class="muted">${escapeHtml(note)}</p>
      <p class="muted">${escapeHtml(t(state.lang, "museHow"))}</p>
      <h3>${escapeHtml(t(state.lang, "museSteps"))}</h3>
      <ol class="steps">
        <li class="step"><p>${escapeHtml(t(state.lang, "museStep1"))}</p></li>
        <li class="step"><p>${escapeHtml(t(state.lang, "museStep2"))}</p></li>
        <li class="step"><p>${escapeHtml(t(state.lang, "museStep3"))}</p></li>
        <li class="step"><p>${escapeHtml(t(state.lang, "museStep4"))}</p></li>
      </ol>
      <h3>${escapeHtml(t(state.lang, "museCommands"))}</h3>
      ${[commands.check, commands.export, commands.import].filter(Boolean).map((command) => renderCommand(command)).join("")}
    </article>
  `;
}

function renderEpisodes(project) {
  const html = (project.episodes || []).map((episode) => `
    <article class="episode">
      <h3>${escapeHtml(episode.id)}</h3>
      <p>${escapeHtml(t(state.lang, "state"))}: ${escapeHtml(episode.state)}${episode.stage ? ` · ${escapeHtml(episode.stage)}` : ""}${episode.status ? ` · ${escapeHtml(episode.status)}` : ""} · ${escapeHtml(t(state.lang, "scriptVersion", { version: episode.script_version || "?" }))} · ${escapeHtml(t(state.lang, "shots"))}: ${episode.shot_count} · ${escapeHtml(t(state.lang, "captions"))}: ${episode.caption_count}</p>
      <p>${escapeHtml(t(state.lang, "approvals"))}: ${escapeHtml(t(state.lang, "script"))} ${yesNo(episode.approvals.script)}, ${escapeHtml(t(state.lang, "preflight"))} ${yesNo(episode.approvals.preflight)}, ${escapeHtml(t(state.lang, "assets"))} ${yesNo(episode.approvals.assets)}, ${escapeHtml(t(state.lang, "final"))} ${yesNo(episode.approvals.final)}</p>
      <p class="muted">${escapeHtml(t(state.lang, "handoff"))}: ${escapeHtml(episode.manual_handoff || t(state.lang, "noneValue"))}</p>
      <p>${(episode.files || []).map((name) => fileButton(project.id, `episodes/${episode.id}/${name}`, name)).join(" ")}</p>
    </article>
  `).join("") || `<p class='muted'>${escapeHtml(t(state.lang, "noEpisodes"))}</p>${renderCommand(`agentic-video episode create --project ${project.id} --episode ep01`)}`;
  document.getElementById("tab-episodes").innerHTML = html;
  document.querySelectorAll("#tab-episodes .file-link").forEach((button) => {
    button.addEventListener("click", () => openPreview(project.id, button.dataset.path));
  });
  bindCommands(document.getElementById("tab-episodes"));
}

function renderFiles(project) {
  document.getElementById("tab-files").innerHTML = `<div class="tree">${renderTree(project.id, project.tree || [])}</div>`;
  document.querySelectorAll("#tab-files .file-link").forEach((button) => {
    button.addEventListener("click", () => openPreview(project.id, button.dataset.path));
  });
}

function renderTree(projectId, nodes) {
  if (!nodes.length) return `<p class='muted'>${escapeHtml(t(state.lang, "emptyFolder"))}</p>`;
  const items = nodes.map((node) => {
    if (node.kind === "dir") {
      return `<li><strong>${escapeHtml(node.name)}/</strong>${renderTree(projectId, node.children || [])}</li>`;
    }
    return `<li>${fileButton(projectId, node.path, node.name)}</li>`;
  }).join("");
  return `<ul>${items}</ul>`;
}

function fileButton(projectId, path, label) {
  return `<button type="button" class="file-link" data-path="${escapeHtml(path)}">${escapeHtml(label)}</button>`;
}

async function openPreview(projectId, path) {
  const response = await fetch(`/api/file?project=${encodeURIComponent(projectId)}&path=${encodeURIComponent(path)}`);
  const payload = await response.json();
  els.preview.classList.remove("hidden");
  els.previewTitle.textContent = `${projectId}/${path}`;
  els.previewBody.textContent = payload.text || payload.error || t(state.lang, "noPreview");
}

function translateConnectionLabel(lang, item) {
  const labels = CONNECTION_LABELS[lang] || CONNECTION_LABELS.en;
  if (String(item.id || "").startsWith("episode:")) {
    return t(lang, "episodeNamed", { id: String(item.id).slice("episode:".length) });
  }
  return labels[item.id] || item.label || item.id;
}

function translateConnectionStatus(lang, status) {
  const labels = CONNECTION_STATUSES[lang] || CONNECTION_STATUSES.en;
  return labels[status] || status || "";
}

function pill(label, tone) {
  return `<span class="pill ${tone}">${escapeHtml(label)}</span>`;
}

function yesNo(value) {
  return value ? t(state.lang, "yes") : t(state.lang, "no");
}

async function copyText(value) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    try {
      await navigator.clipboard.writeText(value);
      return true;
    } catch (_error) {
      // Fall through to the older copy path when the browser blocks clipboard access.
    }
  }
  const area = document.createElement("textarea");
  area.value = value;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.left = "-9999px";
  document.body.appendChild(area);
  area.select();
  let copied = false;
  try {
    copied = document.execCommand("copy");
  } catch (_error) {
    copied = false;
  }
  area.remove();
  return copied;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

applyStaticLanguage();
loadSnapshot();
