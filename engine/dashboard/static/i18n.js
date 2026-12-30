const I18N = {
  en: {
    pageTitle: "Workspace dashboard",
    eyebrow: "Private workspace",
    loading: "Loading workspace…",
    refresh: "Refresh",
    workspace: "Workspace",
    guide: "Guide",
    projects: "Projects",
    hint: "Reads live files from workspace/. Public layout example: examples/sample-project/. This dashboard is read-only.",
    overview: "Overview",
    references: "References",
    episodes: "Episodes",
    files: "Files",
    close: "Close",
    language: "Language",
    noProjects: "No private projects yet.",
    languageUnset: "language unset",
    episodeCount: "{count} episode(s)",
    firstRun: "First run",
    noProjectYet: "No private project yet",
    readOnlyWorkspace: "This dashboard reads the live workspace/. It does not create folders, projects, or approvals.",
    whatToDoNow: "What to do now",
    pipelineGuide: "Pipeline guide",
    guideline: "Guideline",
    howToUse: "How to use this workspace",
    followSteps: "Follow these steps in order. Stop at customization, script, spending, asset, and final approval gates.",
    currentNextSteps: "Current next steps",
    noNextStep: "No next step is listed.",
    stepN: "Step {n}",
    publicLayout: "Public layout example",
    publicLayoutDetail: "Use examples/sample-project/ as the public folder shape. Live private files stay in workspace/.",
    inspectSample: "Inspect examples/sample-project/ in the cloned repository.",
    cliFallback: "If agentic-video is not on PATH, use python -m engine with the same arguments.",
    dashboardLimits: "The dashboard does not replace CLI checks, story QA, or human approval.",
    workspaceReady: "workspace ready",
    workspaceMissing: "workspace missing",
    projectCount: "{count} project(s)",
    noPrivateProject: "no private project",
    ffmpegFound: "ffmpeg found",
    ffmpegMissing: "ffmpeg missing",
    workspaceIgnored: "workspace ignored",
    gitignoreAttention: "gitignore needs attention",
    customizationReady: "customization ready",
    customizationBlocked: "customization blocked",
    sheetsAttention: "sheets need attention",
    sheetsChecked: "sheets checked",
    reelImported: "reel notes imported",
    reelMissing: "reel notes missing",
    reelOptionalShort: "reel optional",
    reelOptionalStatus: "optional",
    reelAwaiting: "waiting for Muse paste",
    museTitle: "Muse reel reference",
    museHow: "This dashboard shows Muse status. It does not log in to Instagram or Muse, and it does not write the notes.",
    museEnable: "To use this feature, list Instagram pages in the private project.yaml under reel_reference, then export a Muse prompt.",
    museRequired: "required",
    museSource: "source",
    musePages: "pages",
    museNoPages: "No Instagram pages are listed yet.",
    musePromptExported: "prompt exported",
    musePasteImported: "Muse paste imported",
    museStyleFile: "style notes file",
    museCommands: "Commands",
    museSteps: "Handoff",
    museStep1: "Export a standalone Muse prompt from the private project.",
    museStep2: "Connect Instagram in Muse with the official account flow, then paste the prompt.",
    museStep3: "Save Muse's complete reply and import it. Do not paste a password.",
    museStep4: "Imported notes are technique references for later writing. They are not a script and not approval.",
    pov: "POV {mode}",
    authoring: "authoring {mode}",
    characters: "Characters",
    models: "Models",
    platforms: "Platforms",
    none: "None",
    unset: "unset",
    nextSteps: "Next steps",
    blockers: "Blockers",
    customizationClear: "Customization check is clear.",
    reelStatus: "Reel reference status",
    needed: "needed",
    status: "status",
    notesReady: "notes ready",
    yes: "yes",
    no: "no",
    reelOptional: "Reel references are optional until this series lists pages or sets reel_reference.required.",
    characterSheets: "Character sheets",
    noSheetImages: "No character sheet images found.",
    missing: "missing",
    referenceMissing: "This reference file is not in the workspace yet.",
    state: "state",
    scriptVersion: "script v{version}",
    shots: "shots",
    captions: "captions",
    approvals: "approvals",
    script: "script",
    preflight: "preflight",
    assets: "assets",
    final: "final",
    handoff: "handoff",
    noneValue: "none",
    noEpisodes: "No episodes yet. Create one with",
    emptyFolder: "Empty folder.",
    noPreview: "No preview.",
    image: "image",
    video: "video",
    audio: "audio",
    doThisNow: "Do this now",
    alsoWaiting: "Also waiting",
    copy: "Copy",
    copied: "Copied",
    viewDetails: "View details",
    currentStep: "Current step",
    youAreHere: "You are here",
    doneStep: "Done",
    upcomingStep: "Upcoming",
    missingFiles: "Missing reference files",
    seriesSetup: "Series setup",
    openReferences: "Open References for Muse pages, files, and commands.",
    approvalGates: "Approval gates",
  },
  "zh-TW": {
    pageTitle: "工作區儀表板",
    eyebrow: "私人工作區",
    loading: "正在載入工作區…",
    refresh: "重新整理",
    workspace: "工作區",
    guide: "指南",
    projects: "專案",
    hint: "讀取 workspace/ 的即時檔案。公開版面範例：examples/sample-project/。此儀表板為唯讀。",
    overview: "總覽",
    references: "參考資料",
    episodes: "集數",
    files: "檔案",
    close: "關閉",
    language: "語言",
    noProjects: "尚未建立私人專案。",
    languageUnset: "尚未設定語言",
    episodeCount: "{count} 集",
    firstRun: "首次使用",
    noProjectYet: "尚未建立私人專案",
    readOnlyWorkspace: "此儀表板讀取即時的 workspace/。它不會建立資料夾、專案或核准。",
    whatToDoNow: "現在要做的事",
    pipelineGuide: "製作流程指南",
    guideline: "指南",
    howToUse: "如何使用此工作區",
    followSteps: "請依序完成這些步驟。在自訂、劇本、花費、素材與最終核准關卡都要停下。",
    currentNextSteps: "目前的下一步",
    noNextStep: "目前沒有列出下一步。",
    stepN: "步驟 {n}",
    publicLayout: "公開版面範例",
    publicLayoutDetail: "請以 examples/sample-project/ 作為公開資料夾結構。即時私人檔案留在 workspace/。",
    inspectSample: "請在已複製的儲存庫中查看 examples/sample-project/。",
    cliFallback: "如果找不到 agentic-video，請改用 python -m engine 加上相同參數。",
    dashboardLimits: "此儀表板不能取代 CLI 檢查、故事 QA 或人工核准。",
    workspaceReady: "工作區已就緒",
    workspaceMissing: "缺少工作區",
    projectCount: "{count} 個專案",
    noPrivateProject: "沒有私人專案",
    ffmpegFound: "已找到 ffmpeg",
    ffmpegMissing: "缺少 ffmpeg",
    workspaceIgnored: "工作區已被忽略",
    gitignoreAttention: "gitignore 需要處理",
    customizationReady: "自訂已完成",
    customizationBlocked: "自訂尚未完成",
    sheetsAttention: "角色表需要處理",
    sheetsChecked: "角色表已檢查",
    reelImported: "已匯入 reel 筆記",
    reelMissing: "缺少 reel 筆記",
    reelOptionalShort: "reel 選用",
    reelOptionalStatus: "選用",
    reelAwaiting: "等待 Muse 回覆",
    museTitle: "Muse reel 參考",
    museHow: "此儀表板只顯示 Muse 狀態。它不會登入 Instagram 或 Muse，也不會代寫筆記。",
    museEnable: "若要使用此功能，請在私人 project.yaml 的 reel_reference 列出 Instagram 頁面，然後匯出 Muse 提示。",
    museRequired: "必要",
    museSource: "來源",
    musePages: "頁面",
    museNoPages: "尚未列出 Instagram 頁面。",
    musePromptExported: "已匯出提示",
    musePasteImported: "已匯入 Muse 回覆",
    museStyleFile: "風格筆記檔",
    museCommands: "指令",
    museSteps: "交接步驟",
    museStep1: "從私人專案匯出獨立的 Muse 提示。",
    museStep2: "在 Muse 用官方帳號流程連接 Instagram，然後貼上提示。",
    museStep3: "儲存 Muse 的完整回覆並匯入。不要貼上密碼。",
    museStep4: "匯入的筆記只是之後寫稿的技法參考，不是劇本，也不是核准。",
    pov: "視角 {mode}",
    authoring: "撰寫模式 {mode}",
    characters: "角色",
    models: "模型",
    platforms: "平台",
    none: "無",
    unset: "未設定",
    nextSteps: "下一步",
    blockers: "阻擋項目",
    customizationClear: "自訂檢查已通過。",
    reelStatus: "Reel 參考狀態",
    needed: "需要",
    status: "狀態",
    notesReady: "筆記就緒",
    yes: "是",
    no: "否",
    reelOptional: "在此系列列出頁面或設定 reel_reference.required 之前，reel 參考為選用。",
    characterSheets: "角色表",
    noSheetImages: "找不到角色表圖片。",
    missing: "缺少",
    referenceMissing: "這個參考檔尚未出現在工作區。",
    state: "狀態",
    scriptVersion: "劇本 v{version}",
    shots: "鏡頭",
    captions: "字幕",
    approvals: "核准",
    script: "劇本",
    preflight: "預檢",
    assets: "素材",
    final: "最終",
    handoff: "交接",
    noneValue: "無",
    noEpisodes: "尚未建立集數。可用以下指令建立：",
    emptyFolder: "空資料夾。",
    noPreview: "沒有預覽。",
    image: "圖片",
    video: "影片",
    audio: "音訊",
    doThisNow: "現在要做",
    alsoWaiting: "一併處理",
    copy: "複製",
    copied: "已複製",
    viewDetails: "查看詳情",
    currentStep: "目前步驟",
    youAreHere: "你在這裡",
    doneStep: "已完成",
    upcomingStep: "之後步驟",
    missingFiles: "缺少的參考檔",
    seriesSetup: "系列設定",
    openReferences: "到「參考資料」查看 Muse 頁面、檔案與指令。",
    approvalGates: "核准關卡",
  },
};

const GUIDELINES = {
  en: {
    init: {
      title: "Initialize and check local tools",
      detail: "Create the private workspace and confirm Python, FFmpeg, and Git ignore rules. You can do this before connecting Higgsfield.",
    },
    create: {
      title: "Create a private project",
      detail: "Copy the public templates into workspace/projects/<name>/. Clone users should inspect examples/sample-project/ for the standard layout. Do not commit that private folder.",
    },
    customize: {
      title: "Customize the copied series files",
      detail: "Edit only files under workspace/projects/<name>/. Set language, characters, art style, storytelling, narrator, and branding. If story POV is fixed, set story_pov and keep that owner. Load creative-direction.md when it is present.",
    },
    references: {
      title: "Add references, sheets, and optional reel notes",
      detail: "Keep series references in the private project. If character sheets are required, store them in references/character-sheets/<character-id>/. If the series uses Instagram reel style, export a Muse prompt, import the notes, and never paste an Instagram or Muse password.",
    },
    episode: {
      title: "Create an episode and follow the authoring mode",
      detail: "If the script is still a placeholder, follow authoring.mode. External authoring exports a standalone Claude prompt and imports JSON. Cursor must not choose the topic or write the story in that mode. Internal authoring writes the draft or gives one complete Claude prompt.",
    },
    qa: {
      title: "Run story QA, then stop for human approval",
      detail: "After a real script and storyboard exist, run story QA. PASS only allows human review. It is not approval and does not start paid production. REVISE or BLOCK stays at the script gate.",
    },
    produce: {
      title: "Discover models, plan cost, then generate only after approval",
      detail: "Use the live Higgsfield catalog. Do not invent model IDs or prices. If the estimate is unreliable, stop. Paid generation needs recorded spending approval and --execute --confirm-spend.",
    },
    finish: {
      title: "Assemble, review, and export only after final approval",
      detail: "Assemble with FFmpeg. Captions must already have timestamps. Stop for asset review and final review. Regeneration writes a new version and leaves approved files in place. Do not publish unless asked in a later step.",
    },
  },
  "zh-TW": {
    init: {
      title: "初始化並檢查本機工具",
      detail: "建立私人工作區，並確認 Python、FFmpeg 與 Git 忽略規則。連線 Higgsfield 之前就可以做這一步。",
    },
    create: {
      title: "建立私人專案",
      detail: "把公開範本複製到 workspace/projects/<name>/。複製儲存庫的使用者應查看 examples/sample-project/ 的標準結構。不要提交那個私人資料夾。",
    },
    customize: {
      title: "自訂已複製的系列檔案",
      detail: "只編輯 workspace/projects/<name>/ 底下的檔案。設定語言、角色、美術風格、敘事、旁白與品牌。若故事視角固定，請設定 story_pov 並維持該擁有者。若有 creative-direction.md，請一併載入。",
    },
    references: {
      title: "加入參考資料、角色表與可選的 reel 筆記",
      detail: "系列參考資料留在私人專案。若需要角色表，放在 references/character-sheets/<character-id>/。若系列使用 Instagram reel 風格，請匯出 Muse 提示、匯入筆記，並且不要貼上 Instagram 或 Muse 密碼。",
    },
    episode: {
      title: "建立一集並依照撰寫模式進行",
      detail: "若劇本仍是佔位內容，請依照 authoring.mode。外部撰寫會匯出獨立的 Claude 提示並匯入 JSON。該模式下 Cursor 不可選擇主題或撰寫故事。內部撰寫則直接寫草稿，或提供一份完整的 Claude 提示。",
    },
    qa: {
      title: "執行故事 QA，然後停下來等待人工核准",
      detail: "真正的劇本與分鏡完成後，執行故事 QA。PASS 只代表可以交給人工審閱，不是核准，也不會開始付費製作。REVISE 或 BLOCK 會停在劇本關卡。",
    },
    produce: {
      title: "探索模型、估算費用，並在核准後才生成",
      detail: "使用即時的 Higgsfield 目錄。不要自行編造模型 ID 或價格。若估算不可靠，請停止。付費生成需要已記錄的花費核准，以及 --execute --confirm-spend。",
    },
    finish: {
      title: "組裝、審閱，並在最終核准後才匯出",
      detail: "使用 FFmpeg 組裝。字幕必須已有時間戳。在素材審閱與最終審閱關卡停下。重新生成會寫入新版本，已核准檔案會保留。除非之後另外要求，否則不要發布。",
    },
  },
};

const STEPS = {
  en: {},
  "zh-TW": {
    install_python: {
      title: "安裝 Python 3.11 或更新版本",
      detail: "引擎需要 Python 3.11+，才能執行 init 或建立專案。",
    },
    create_workspace: {
      title: "建立私人工作區",
      detail: "尚未有 workspace/ 資料夾。請先初始化，再執行 doctor。此儀表板不會建立該資料夾。",
    },
    check_local_tools: {
      title: "檢查本機工具",
      detail: "確認 FFmpeg、ffprobe，以及 Git 會忽略 workspace/。",
    },
    finish_workspace_setup: {
      title: "完成工作區設定",
      detail: "workspace/ 已存在，但缺少 workspace/projects/。請再執行一次 init。",
    },
    inspect_public_layout: {
      title: "查看公開版面",
      detail: "打開 examples/sample-project/ 查看標準私人專案結構。該資料夾只使用佔位角色。",
    },
    create_private_series: {
      title: "建立私人系列",
      detail: "從公開範本建立專案，然後只編輯 workspace/projects/<name>/ 底下複製出來的檔案。",
    },
    refresh_dashboard: {
      title: "重新整理此儀表板",
      detail: "專案建立後，重新整理即可看到自訂狀態、參考資料與集數。",
    },
    open_series_customize: {
      title: "打開系列並完成自訂",
      detail: "選擇一個專案，補齊缺少項目，然後執行專案檢查。自訂尚未完成時，不要規劃或生成。",
    },
    install_ffmpeg: {
      title: "安裝 FFmpeg",
      detail: "之後組裝與驗證需要 FFmpeg 與 ffprobe。",
    },
    finish_customization: {
      title: "完成系列自訂",
      detail: "補齊缺少的自訂項目。",
    },
    add_character_sheets: {
      title: "加入必要的角色表",
      detail: "製作前先檢查角色表。缺少的角色表屬於首次生成：先估算費用並詢問花費許可。",
    },
    export_reel_prompt: {
      title: "匯出 Muse reel 參考提示",
      detail: "請匯出 Muse 提示，然後匯入風格筆記。",
    },
    import_reel_notes: {
      title: "匯入 Muse reel 風格筆記",
      detail: "把已匯出的提示貼到 Muse，儲存完整回覆，然後匯入。不要貼上密碼。",
    },
    create_first_episode: {
      title: "建立第一集",
      detail: "建立集數資料夾，然後依照此專案的撰寫模式進行。",
    },
    finish_manual_handoff: {
      title: "完成 {episode} 的手動交接",
      detail: "有一份提示正在等待貼上結果。匯入該結果後再檢查一次。貼上的草稿不是核准。",
    },
    complete_draft: {
      title: "完成 {episode} 的草稿",
      detail: "故事 QA 之前需要真正的劇本與分鏡。",
    },
    run_story_qa: {
      title: "為 {episode} 執行故事 QA",
      detail: "人工核准劇本前，QA 必須回傳 PASS。PASS 不是核准。",
    },
    plan_episode: {
      title: "探索模型並規劃 {episode}",
      detail: "設定即時模型 ID，然後在花費核准前審閱點數估算。",
    },
    review_assets: {
      title: "審閱 {episode} 的生成素材",
      detail: "停在素材關卡。重新生成會寫入新版本。",
    },
    assemble_review: {
      title: "組裝並審閱 {episode}",
      detail: "使用 FFmpeg 組裝、驗證輸出，然後停下來等待最終核准。",
    },
    series_ready: {
      title: "系列已可進入下一個已核准步驟",
      detail: "繼續使用 CLI 檢查與人工關卡。此儀表板維持唯讀。",
    },
  },
};

const FACTOR_ASKS = {
  "zh-TW": {
    art_style: "請自訂 art-style.md，寫入此系列的視覺識別。",
    storytelling: "請自訂 storytelling.md，寫入此系列的故事規則。",
    language: "請設定此系列的語言。",
    story_pov: "請確認故事視角設定。若為固定視角，請套用設定中的擁有者。",
    characters: "請自訂角色資料。",
    character_sheet: "需要角色參考圖。請把已核准角色表放到 references/character-sheets/<character-id>/。",
    character_sheets: "需要角色參考圖。請把已核准角色表放到 references/character-sheets/<character-id>/。",
    narrator: "請自訂 narrator.yaml 與旁白設定。",
    generation: "請補上 generation 設定。模型 ID 應在即時探索後再填。",
    reel_reference_pages: "reel_reference 已要求，但尚未列出 Instagram 頁面。",
    reel_style: "缺少已匯入的 Muse reel 風格筆記。請匯出提示、貼到 Muse，再匯入回覆。",
    script: "請完成此集劇本。",
    storyboard: "請完成此集分鏡。",
    captions: "請加入帶有明確起迄時間的字幕。",
    claude_draft: "請匯出 NEW_EPISODE 提示。不要修改本機或 Cursor 起草的稿件。",
  },
};

const KNOWN_DETAILS = {
  "zh-TW": {
    "Character sheets are not required for this project.": "此專案不需要角色表。",
    "Missing character sheets. Treat this as first-time generation. Estimate cost and ask for permission before Higgsfield generation.": "缺少角色表。這屬於首次生成。請先估算費用，並在 Higgsfield 生成前詢問許可。",
    "Stop and ask the user to approve each sheet or request a regeneration.": "請停下來，請使用者核准每張角色表，或要求重新生成。",
    "Approved character sheets are in place.": "已核准的角色表都已就位。",
    "Reel references are optional for this series.": "此系列的 reel 參考為選用。",
    "Reel-style notes are ready.": "Reel 風格筆記已就緒。",
    "Stop. Collect Muse reel-style notes, import them, then run the check again.": "請停下。收集 Muse reel 風格筆記並匯入，然後再執行一次檢查。",
    "Complete the missing customization factors.": "請補齊缺少的自訂項目。",
    "Check character sheets before production.": "製作前先檢查角色表。",
    "Export a Muse prompt, then import the style notes.": "請匯出 Muse 提示，然後匯入風格筆記。",
    "Paste the exported prompt into Muse, save the complete reply, then import it. Do not paste a password.": "把已匯出的提示貼到 Muse，儲存完整回覆，然後匯入。不要貼上密碼。",
  },
};

const LANG_KEY = "agentic-video-dashboard-lang";

function detectLanguage() {
  const saved = localStorage.getItem(LANG_KEY);
  if (saved === "en" || saved === "zh-TW") return saved;
  const nav = String(navigator.language || "").toLowerCase();
  return nav.startsWith("zh") ? "zh-TW" : "en";
}

function interpolate(template, vars) {
  return String(template || "").replace(/\{(\w+)\}/g, (_, key) => (vars && vars[key] != null ? String(vars[key]) : `{${key}}`));
}

function t(lang, key, vars) {
  const pack = I18N[lang] || I18N.en;
  return interpolate(pack[key] || I18N.en[key] || key, vars);
}

function translateGuideline(lang, item) {
  const pack = (GUIDELINES[lang] || {})[item.id] || (GUIDELINES.en || {})[item.id];
  if (!pack) return item;
  return { ...item, title: pack.title, detail: pack.detail };
}

function translateStep(lang, step) {
  if (lang === "en") return step;
  const pack = (STEPS[lang] || {})[step.id];
  const params = step.params || {};
  if (!pack) {
    return { ...step, detail: translateKnownDetail(lang, step.detail) };
  }
  let detail = interpolate(pack.detail, params);
  if (step.id === "finish_customization") {
    detail = translateFactorAsk(lang, { factor: params.factor, ask: step.detail, detail: step.detail });
  } else if (step.detail) {
    const known = translateKnownDetail(lang, step.detail);
    if (known !== step.detail) detail = known;
  }
  return {
    ...step,
    title: interpolate(pack.title, params),
    detail,
  };
}

function translateKnownDetail(lang, text) {
  if (lang === "en" || !text) return text;
  return (KNOWN_DETAILS[lang] && KNOWN_DETAILS[lang][text]) || text;
}

function translateFactorAsk(lang, item) {
  if (lang === "en") return item.ask || item.detail || "";
  const ask = item.ask || item.detail || "";
  if (item.factor === "character_sheet" || item.factor === "character_sheets") {
    const match = ask.match(/'([^']+)'/);
    const id = match ? match[1] : "";
    if (ask.includes("Review the character sheet") || ask.includes("unapproved")) {
      return id
        ? `請審閱角色 '${id}' 的角色表。核准它，或附上意見要求重新生成。`
        : "請審閱尚未核准的角色表。";
    }
    return id
      ? `角色 '${id}' 還沒有角色表。這屬於首次生成，請先估算費用並詢問許可，再進行 Higgsfield 生成。`
      : FACTOR_ASKS[lang].character_sheet;
  }
  if (item.factor && FACTOR_ASKS[lang] && FACTOR_ASKS[lang][item.factor]) {
    return FACTOR_ASKS[lang][item.factor];
  }
  return translateKnownDetail(lang, ask);
}

function translateFactorName(lang, factor) {
  const labels = {
    en: {
      art_style: "Art style",
      storytelling: "Storytelling",
      language: "Language",
      story_pov: "Story POV",
      characters: "Characters",
      character_sheet: "Character sheet",
      character_sheets: "Character sheets",
      narrator: "Narrator",
      generation: "Generation settings",
      reel_reference_pages: "Reel reference pages",
      reel_style: "Reel style notes",
      script: "Script",
      storyboard: "Storyboard",
      captions: "Captions",
      claude_draft: "Claude draft",
    },
    "zh-TW": {
      art_style: "美術風格",
      storytelling: "敘事",
      language: "語言",
      story_pov: "故事視角",
      characters: "角色",
      character_sheet: "角色表",
      character_sheets: "角色表",
      narrator: "旁白",
      generation: "生成設定",
      reel_reference_pages: "Reel 參考頁面",
      reel_style: "Reel 風格筆記",
      script: "劇本",
      storyboard: "分鏡",
      captions: "字幕",
      claude_draft: "Claude 草稿",
    },
  };
  return (labels[lang] && labels[lang][factor]) || factor;
}
