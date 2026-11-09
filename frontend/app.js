const state = {
  searchMode: 'temporal',
  embeddingModel: 'beit3',
  ocrModel: 'union',
  queryMode: 'text',
  asrWeight: 20,
  asrOnly: false,
  stages: [{id: 1, name: 'Hành động A', query: '', ocrQuery: '', asrQuery: '', ocrWeight: 41, asrWeight: 20}],
  temporalSessionId: null,
  temporalStage: 0,
  results: [],
  selected: [],
  backend: null,
  dresSessionId: null,
  dresEvaluations: [],
  dresSelectedEvaluationId: '',
  dresNameConfirmed: false,
  dresUsername: '',
  dresServerUrl: 'http://192.168.28.151:5000',
  submissionMode: 'dres',
  queryCatalog: [],
  activeQueryFilename: typeof sessionStorage !== 'undefined' ? (sessionStorage.getItem('aic_active_query_v1') || '') : '',
  lastLog: 'Chưa có log.',
  clientId: '',
  memberName: '',
  teamVotes: [],
  trakeFrames: [],
  trakeUsers: {},
  teamNote: { content: '', updated_by: '', client_id: '', updated_at: 0 },
  myTrakeEvent: 1,
  trakeDrawerOpen: false,
  queryViewers: {},
  userDrafts: {},
  draftDebounceTimer: null,
  viewingHeartbeatTimer: null,
  activeTrayTab: 'chung',
  teamSocket: null,
  teamSocketRetryTimer: null,
  lastSearchTiming: null,
  fusionWeightsTouched: false,
  activeVideoItem: null,
  activeShotContextFrames: [],
  activeFrameContextFrames: [],
  frameOverviewFrames: [],
  imageItem: null,
  hoveredCardItem: null,
  shotContextCache: new Map(),
  submissionFeedback: new Map(),
  handledSubmissionEvents: new Set(),
  videoFps: {default_fps: 25, overrides: {}},
  isScrubbingStrip: false,
  hasDraggedStrip: false,
  stripRafId: null,
  isInitialVideoLoad: false,
  showVideoFrameText: false,
  activeVideoTextKeyframeId: '',
  activeVideoTextItem: null,
  activeVideoAsrEntries: [],
  activeVideoAsrContext: null,
  activeVideoAsrHighlightKey: ''
};

const DRES_CACHE_KEY = 'aic_dres_session_v1';
const ACTIVE_QUERY_CACHE_KEY = 'aic_active_query_v1';
const MEMBER_CACHE_KEY = 'aic_team_member_v1';
const SUBMISSION_MODE_CACHE_KEY = 'aic_submission_mode_v1';
let activeHls = null;
let correctCelebrationTimer = null;
let correctSoundUnlocked = false;

function makeClientId() {
  if (crypto && typeof crypto.randomUUID === 'function') return crypto.randomUUID();
  return `client_${Date.now()}_${Math.random().toString(16).slice(2)}`;
}

const els = {
  themeToggleBtn: document.getElementById('themeToggleBtn'),
  memberNameBtn: document.getElementById('memberNameBtn'),
  memberNameDisplay: document.getElementById('memberNameDisplay'),
  statsOpenBtn: document.getElementById('statsOpenBtn'),
  statsModal: document.getElementById('statsModal'),
  closeStatsBtn: document.getElementById('closeStatsBtn'),
  statsTabPersonal: document.getElementById('statsTabPersonal'),
  statsTabTeamHistory: document.getElementById('statsTabTeamHistory'),
  teamHistorySubCount: document.getElementById('teamHistorySubCount'),
  statsTeamHistoryView: document.getElementById('statsTeamHistoryView'),
  teamHistoryList: document.getElementById('teamHistoryList'),
  statsTabLeaderboard: document.getElementById('statsTabLeaderboard'),
  statsPersonalView: document.getElementById('statsPersonalView'),
  statsLeaderboardView: document.getElementById('statsLeaderboardView'),
  personalStatsList: document.getElementById('personalStatsList'),
  leaderboardList: document.getElementById('leaderboardList'),
  personalSubCount: document.getElementById('personalSubCount'),
  teamSubCount: document.getElementById('teamSubCount'),
  appShell: document.getElementById('appShell'),
  queryStrip: document.getElementById('queryStrip'),
  activeQueryContent: document.getElementById('activeQueryContent'),
  videoActiveQueryContent: document.getElementById('videoActiveQueryContent'),
  quickNoteBtn: document.getElementById('quickNoteBtn'),
  quickNoteModal: document.getElementById('quickNoteModal'),
  quickNoteTextarea: document.getElementById('quickNoteTextarea'),
  quickNoteStatus: document.getElementById('quickNoteStatus'),
  closeQuickNoteBtn: document.getElementById('closeQuickNoteBtn'),
  clearQuickNoteBtn: document.getElementById('clearQuickNoteBtn'),
  submissionModeToggle: document.getElementById('submissionModeToggle'),
  stageList: document.getElementById('stageList'),
  videoFilter: document.getElementById('videoFilter'),
  clearBtn: document.getElementById('clearBtn'),
  resetBtn: document.getElementById('resetBtn'),
  status: document.getElementById('status'),
  connectionStatus: document.getElementById('logOpenBtn'),
  results: document.getElementById('results'),
  resultCount: document.getElementById('resultCount'),
  searchMeta: document.getElementById('searchMeta'),
  embeddingModelToggle: document.getElementById('embeddingModelToggle'),

  searchTimingBtn: document.getElementById('searchTimingBtn'),
  selectedFrames: document.getElementById('selectedFrames'),
  selectionTray: document.getElementById('selectionTray'),
  trayTabChung: document.getElementById('trayTabChung'),
  trayTabTrake: document.getElementById('trayTabTrake'),
  selectionCount: document.getElementById('selectionCount'),
  traySubmitBtn: document.getElementById('traySubmitBtn'),
  trakeSubmitBtn: document.getElementById('trakeSubmitBtn'),
  trakePanelToggleBtn: document.getElementById('trakePanelToggleBtn'),
  trakeToggleCount: document.getElementById('trakeToggleCount'),
  trakeDrawer: document.getElementById('trakeDrawer'),
  closeTrakeDrawerBtn: document.getElementById('closeTrakeDrawerBtn'),
  trakeMasterCount: document.getElementById('trakeMasterCount'),
  trakeMasterVideo: document.getElementById('trakeMasterVideo'),
  trakeMasterClearBtn: document.getElementById('trakeMasterClearBtn'),
  trakeMasterSubmitBtn: document.getElementById('trakeMasterSubmitBtn'),
  trakeMasterDropzone: document.getElementById('trakeMasterDropzone'),
  trakeMasterFrames: document.getElementById('trakeMasterFrames'),
  trakeAddMyEventBtn: document.getElementById('trakeAddMyEventBtn'),
  trakeUserCards: document.getElementById('trakeUserCards'),
  videoTrakeTray: document.getElementById('videoTrakeTray'),
  videoMainLayout: document.querySelector('.video-main-layout'),
  videoTrakeCount: document.getElementById('videoTrakeCount'),
  videoOpenTrakeDrawerBtn: document.getElementById('videoOpenTrakeDrawerBtn'),
  videoTrakeFrames: document.getElementById('videoTrakeFrames'),
  videoShell: document.getElementById('videoShell'),
  videoScrubHud: document.getElementById('videoScrubHud'),
  player: document.getElementById('player'),
  videoBackBtn: document.getElementById('videoBackBtn'),
  videoPlayBtn: document.getElementById('videoPlayBtn'),
  videoForwardBtn: document.getElementById('videoForwardBtn'),
  videoVolumeControl: document.getElementById('videoVolumeControl'),
  videoVolumeBtn: document.getElementById('videoVolumeBtn'),
  videoVolumePopover: document.getElementById('videoVolumePopover'),
  videoVolumeSlider: document.getElementById('videoVolumeSlider'),
  videoVolumeValue: document.getElementById('videoVolumeValue'),
  videoTime: document.getElementById('videoTime'),
  videoProgress: document.getElementById('videoProgress'),
  videoSpeedControl: document.getElementById('videoSpeedControl'),
  videoSpeedBtn: document.getElementById('videoSpeedBtn'),
  videoSpeedMenu: document.getElementById('videoSpeedMenu'),
  videoFullscreenBtn: document.getElementById('videoFullscreenBtn'),
  captureFrameBtn: document.getElementById('captureFrameBtn'),
  videoSubmitCurrentBtn: document.getElementById('videoSubmitCurrentBtn'),
  videoTextToggleBtn: document.getElementById('videoTextToggleBtn'),
  videoFrameTextPanel: document.getElementById('videoFrameTextPanel'),
  videoFrameTextLabel: document.getElementById('videoFrameTextLabel'),
  videoFrameTextDetails: document.getElementById('videoFrameTextDetails'),
  expandShotContextBtn: document.getElementById('expandShotContextBtn'),
  expandFrameContextBtn: document.getElementById('expandFrameContextBtn'),
  videoFrameStrip: document.getElementById('videoFrameStrip'),
  videoModal: document.getElementById('videoModal'),
  modalTitle: document.getElementById('modalTitle'),
  closeVideoBtn: document.getElementById('closeVideoBtn'),
  shotOverviewModal: document.getElementById('shotOverviewModal'),
  shotOverviewTitle: document.getElementById('shotOverviewTitle'),
  shotOverviewGrid: document.getElementById('shotOverviewGrid'),
  closeShotOverviewBtn: document.getElementById('closeShotOverviewBtn'),
  frameOverviewModal: document.getElementById('frameOverviewModal'),
  frameOverviewTitle: document.getElementById('frameOverviewTitle'),
  frameOverviewGrid: document.getElementById('frameOverviewGrid'),
  closeFrameOverviewBtn: document.getElementById('closeFrameOverviewBtn'),
  imageModal: document.getElementById('imageModal'),
  imageTitle: document.getElementById('imageTitle'),
  imagePreview: document.getElementById('imagePreview'),
  imageMeta: document.getElementById('imageMeta'),
  imageTextDetails: document.getElementById('imageTextDetails'),
  imageAddTrayBtn: document.getElementById('imageAddTrayBtn'),
  closeImageBtn: document.getElementById('closeImageBtn'),
  errorBanner: document.getElementById('errorBanner'),
  dresOpenBtn: document.getElementById('dresOpenBtn'),
  dresModal: document.getElementById('dresModal'),
  closeDresBtn: document.getElementById('closeDresBtn'),
  dresTitle: document.getElementById('dresTitle'),
  dresLoginView: document.getElementById('dresLoginView'),
  dresSessionView: document.getElementById('dresSessionView'),
  memberNameView: document.getElementById('memberNameView'),
  memberName: document.getElementById('memberName'),
  saveMemberNameBtn: document.getElementById('saveMemberNameBtn'),
  memberBackBtn: document.getElementById('memberBackBtn'),
  taskType: document.getElementById('taskType'),
  qaAnswer: document.getElementById('qaAnswer'),
  qaSubmitBtn: document.getElementById('qaSubmitBtn'),
  dresServer: document.getElementById('dresServer'),
  dresUsername: document.getElementById('dresUsername'),
  dresPassword: document.getElementById('dresPassword'),
  dresLoginBtn: document.getElementById('dresLoginBtn'),
  dresLogoutBtn: document.getElementById('dresLogoutBtn'),
  evaluationSelect: document.getElementById('evaluationSelect'),
  chooseEvaluationBtn: document.getElementById('chooseEvaluationBtn'),
  dresStatus: document.getElementById('dresStatus'),
  logModal: document.getElementById('logModal'),
  correctCelebration: document.getElementById('correctCelebration'),
  correctSubmissionSound: document.getElementById('correctSubmissionSound'),
  closeLogBtn: document.getElementById('closeLogBtn'),
  logContent: document.getElementById('logContent'),
  timingModal: document.getElementById('timingModal'),
  closeTimingBtn: document.getElementById('closeTimingBtn'),
  timingClientTotal: document.getElementById('timingClientTotal'),
  timingBackendTotal: document.getElementById('timingBackendTotal'),
  timingOutsideBackend: document.getElementById('timingOutsideBackend'),
  timingBackendNote: document.getElementById('timingBackendNote'),
  timingTableBody: document.getElementById('timingTableBody'),
  shortcutsBtn: document.getElementById('shortcutsBtn'),
  shortcutsModal: document.getElementById('shortcutsModal'),
  closeShortcutsBtn: document.getElementById('closeShortcutsBtn')
};
// Safe Proxy wrapper: any removed or undefined element returns null gracefully
const rawElsMap = els;
const safeEls = new Proxy(rawElsMap, {
  get(target, prop) {
    if (prop in target) return target[prop];
    return document.getElementById(prop) || null;
  }
});
// Rebind els reference
Object.assign(els, safeEls);

function stageLetter(index) {
  return String.fromCharCode(65 + index);
}

function formatLogSummary(text, mode) {
  const t = String(text || '').toLowerCase().trim();
  if (t === 'correct' || t.includes('correct')) return 'Correct';
  if (t === 'wrong' || t.includes('wrong')) return 'Wrong';
  if (t.includes('đang submit') || t.includes('request') || t.includes('nộp')) return 'Request';
  if (t.includes('đang tìm') || t.includes('searching') || t.includes('đang dịch')) return 'Searching';
  if (t.includes('loading') || t.includes('đang tải') || t.includes('đang kết nối')) return 'Loading';
  if (t.includes('response') || t.includes('đã submit') || t.includes('đã ghi csv')) return 'Response';
  if (t.includes('lỗi') || t.includes('error') || mode === 'error') return 'Error';
  if (t.includes('done') || t.includes('hoàn tất')) return 'Done';
  if (t.includes('đã kết nối') || t.includes('sẵn sàng') || t.includes('ready')) return 'Ready';
  if (mode === 'ok') return 'Done';
  if (mode === 'searching') return 'Searching';
  return text.length <= 10 ? text : 'Ready';
}

function setStatus(text, mode = 'neutral', explicitSummary = null) {
  els.status.textContent = text;
  const statusMode = mode === 'searching' ? 'searching' : (mode === 'ok' ? 'ok' : (mode === 'error' ? 'error' : 'warning'));
  const summary = explicitSummary || formatLogSummary(text, statusMode);
  state.lastStatusSummary = summary;
  state.lastStatusMode = statusMode;

  if (els.connectionStatus) {
    els.connectionStatus.className = `ghost compact log-btn status-pill ${statusMode}`;
    els.connectionStatus.title = `Trạng thái: ${summary} (${text}) - Bấm để xem log chi tiết`;
    const labelEl = els.connectionStatus.querySelector('.log-status-text');
    if (labelEl) {
      labelEl.textContent = summary;
    } else {
      els.connectionStatus.innerHTML = `<svg class="top-btn-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg><span class="status-dot" aria-hidden="true"></span><span id="logStatusText" class="log-status-text">${escapeHtml(summary)}</span>`;
    }
  }
  const timestamp = new Date().toLocaleTimeString('vi-VN');
  const logLine = `[${timestamp}] [${summary.toUpperCase()}] ${text}`;
  if (!state.logs) state.logs = [];
  state.logs.push(logLine);
  if (state.logs.length > 100) state.logs.shift();
}

function showError(message) {
  els.errorBanner.hidden = !message;
  els.errorBanner.textContent = message || '';
}

function setDresStatus(text) {
  if (els.dresStatus) {
    els.dresStatus.textContent = text || '';
  }
}

function activeQuery() {
  return state.queryCatalog.find(query => query.filename === state.activeQueryFilename) || null;
}

function renderQueryStrip() {
  const isCsv = state.submissionMode === 'csv';
  els.queryStrip.hidden = !isCsv;
  if (!isCsv) {
    els.queryStrip.innerHTML = '';
    return;
  }
  els.queryStrip.innerHTML = '';
  state.queryCatalog.forEach(query => {
    const button = document.createElement('button');
    const count = Number(query.answer_count) || 0;
    const viewers = (state.queryViewers && state.queryViewers[query.filename]) || [];
    const viewerTags = viewers.length > 0
      ? `<span class="query-chip-viewers">${viewers.map(name => `<span class="query-chip-viewer">${escapeHtml(name)}</span>`).join('')}</span>`
      : '';
    const viewerTooltip = viewers.length > 0 ? ` • Đang xem: ${viewers.join(', ')}` : '';
    button.type = 'button';
    button.className = `query-chip${count > 0 ? ' has-answers' : ''}${query.filename === state.activeQueryFilename ? ' is-active' : ''}${viewers.length > 0 ? ' has-viewers' : ''}`;
    button.title = `${query.filename}${viewerTooltip}`;
    button.dataset.filename = query.filename;
    button.innerHTML = `<span>${escapeHtml(query.label)}</span><span class="query-chip-count">${count}</span>${viewerTags}`;
    button.addEventListener('click', () => selectLocalQuery(query.filename));
    els.queryStrip.appendChild(button);
  });
}

function renderActiveQuery() {
  const query = activeQuery();
  const isCsv = state.submissionMode === 'csv';
  els.activeQueryContent.hidden = !(query && isCsv);
  els.activeQueryContent.innerHTML = '';
  els.videoActiveQueryContent.hidden = !(query && isCsv);
  els.videoActiveQueryContent.innerHTML = '';
  if (!query || !isCsv) return;
  [els.activeQueryContent, els.videoActiveQueryContent].forEach(container => {
    const label = document.createElement('strong');
    label.textContent = query.label;
    const content = document.createElement('span');
    content.textContent = query.content;
    container.append(label, content);
  });
  if (els.taskType.value !== query.task_type) {
    els.taskType.value = query.task_type;
    renderTaskControls();
  }
}

function renderSubmissionMode() {
  state.submissionMode = 'dres';
  if (els.submissionModeToggle) {
    els.submissionModeToggle.dataset.mode = 'dres';
    els.submissionModeToggle.setAttribute('aria-label', 'Cài đặt DRES');
    els.submissionModeToggle.title = 'Đăng nhập và chọn evaluation DRES';
  }
  els.dresOpenBtn.hidden = true;
  els.queryStrip.hidden = true;
  els.taskType.disabled = false;
  updateMemberNameDisplay();
  if (els.trakeSubmitBtn) els.trakeSubmitBtn.title = 'Nộp TRAKE lên DRES';
  renderQueryStrip();
  renderActiveQuery();
  renderTaskControls();
}

function toggleSubmissionMode() {
  state.submissionMode = 'dres';
  localStorage.setItem(SUBMISSION_MODE_CACHE_KEY, 'dres');
  renderSubmissionMode();
  openDresModal();
}

function currentDisplayName() {
  return (state.memberName || state.dresUsername || '').trim() || 'Thành viên';
}

function sendViewingStatus() {
  if (!state.activeQueryFilename) return;
  const displayName = currentDisplayName();
  const payload = {
    type: 'viewing',
    client_id: state.clientId,
    name: displayName,
    filename: state.activeQueryFilename
  };
  if (state.teamSocket && state.teamSocket.readyState === WebSocket.OPEN) {
    try {
      state.teamSocket.send(JSON.stringify(payload));
    } catch {}
  } else {
    fetch('/team/viewing', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    }).catch(() => {});
  }
}

function updateMemberNameDisplay() {
  const label = document.getElementById('memberNameDisplay');
  if (label) {
    label.textContent = state.memberName || state.dresUsername || 'Đặt tên';
  }
}

function promptChangeMemberName() {
  const current = state.memberName || state.dresUsername || '';
  const entered = prompt('Nhập tên của bạn để hiển thị cho đồng đội:', current);
  if (entered === null) return;
  const clean = entered.trim();
  if (!clean) return;
  state.memberName = clean;
  if (els.memberName) els.memberName.value = clean;
  saveMemberCache();
  updateMemberNameDisplay();
  sendViewingStatus();
  syncUserProfile({ restore_active_query: true });
  fetch('/team/member', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({client_id: state.clientId, name: clean})
  }).catch(() => {});
}

async function syncUserProfile(updates = {}) {
  const name = (state.memberName || state.dresUsername || '').trim();
  if (!name) return;
  try {
    const payload = { name, ...updates };
    const resp = await fetch('/team/user/sync', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (!resp.ok) return;
    const data = await resp.json();
    if (data.drafts && typeof data.drafts === 'object') {
      state.userDrafts = { ...state.userDrafts, ...data.drafts };
      if (state.activeQueryFilename && state.userDrafts[state.activeQueryFilename] !== undefined) {
        if (!els.qaAnswer.matches(':focus')) {
          els.qaAnswer.value = state.userDrafts[state.activeQueryFilename];
        }
      }
    }
    if (data.active_query && updates.restore_active_query) {
      if (state.queryCatalog.some(q => q.filename === data.active_query)) {
        if (state.activeQueryFilename !== data.active_query) {
          selectLocalQuery(data.active_query);
        }
      }
    }
  } catch {}
}

async function loadSubmissionQueries() {
  try {
    const response = await fetch('/submission/queries', {cache: 'no-store'});
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || `HTTP ${response.status}`);
    state.queryCatalog = Array.isArray(payload.queries) ? payload.queries : [];
    const savedQuery = typeof sessionStorage !== 'undefined' ? (sessionStorage.getItem(ACTIVE_QUERY_CACHE_KEY) || '') : '';
    if (savedQuery && state.queryCatalog.some(q => q.filename === savedQuery)) {
      state.activeQueryFilename = savedQuery;
    } else if (!state.activeQueryFilename && state.queryCatalog.length > 0) {
      state.activeQueryFilename = state.queryCatalog[0].filename;
      try { sessionStorage.setItem(ACTIVE_QUERY_CACHE_KEY, state.activeQueryFilename); } catch {}
    } else if (state.activeQueryFilename && !state.queryCatalog.some(q => q.filename === state.activeQueryFilename) && state.queryCatalog.length > 0) {
      state.activeQueryFilename = state.queryCatalog[0].filename;
      try { sessionStorage.setItem(ACTIVE_QUERY_CACHE_KEY, state.activeQueryFilename); } catch {}
    }
    sendViewingStatus();
    renderQueryStrip();
    renderActiveQuery();
    if (state.memberName) syncUserProfile({ restore_active_query: !savedQuery });
  } catch (error) {
    showError(`Không tải được danh sách query: ${error.message || error}`);
  }
}

function selectLocalQuery(filename) {
  state.activeQueryFilename = filename;
  try {
    sessionStorage.setItem(ACTIVE_QUERY_CACHE_KEY, filename);
  } catch {}
  if (state.userDrafts && state.userDrafts[filename] !== undefined) {
    els.qaAnswer.value = state.userDrafts[filename];
  } else {
    els.qaAnswer.value = '';
  }
  sendViewingStatus();
  syncUserProfile({ active_query: filename });
  renderQueryStrip();
  renderActiveQuery();
  renderSubmissionMode();
}

async function selectSharedQuery(filename) {
  selectLocalQuery(filename);
}

function setLog(message) {
  state.lastLog = typeof message === 'string' ? message : JSON.stringify(message, null, 2);
  els.logContent.textContent = state.lastLog || 'Chưa có log.';
}

function parseSubmissionFeedback(text) {
  if (!text) return null;
  try {
    const raw = typeof text === 'object' ? text : JSON.parse(text);
    if (!raw) return null;

    const submission = String(raw.submission || raw.verdict || raw.status_text || '').toUpperCase();
    const description = String(raw.description || raw.message || raw.detail || '').toUpperCase();
    const status = raw.status;

    // Direct match on submission or verdict
    if (submission === 'CORRECT' || submission.startsWith('CORRECT')) return 'correct';
    if (submission === 'WRONG' || submission === 'INCORRECT' || submission.startsWith('WRONG')) return 'wrong';

    // Text contained in description / message
    if (description.includes('CORRECT') && !description.includes('INCORRECT')) return 'correct';
    if (description.includes('WRONG') || description.includes('INCORRECT')) return 'wrong';

    // Boolean status with descriptive hints
    if (status === true && (description.includes('SUCCESS') || description.includes('ACCEPTED') || description.includes('OK'))) {
      return 'correct';
    }
    if (status === false && (description.includes('FAIL') || description.includes('REJECT') || description.includes('ERROR'))) {
      return 'wrong';
    }
  } catch {
    const trimmed = String(text || '').trim().toUpperCase();
    if (trimmed === 'CORRECT' || (trimmed.includes('CORRECT') && !trimmed.includes('INCORRECT'))) return 'correct';
    if (trimmed === 'WRONG' || trimmed.includes('WRONG') || trimmed.includes('INCORRECT')) return 'wrong';
  }
  return null;
}

function submissionFeedbackFor(item) {
  return state.submissionFeedback.get(String(item?.keyframe_id || '')) || '';
}

function submissionFeedbackMarkup(feedback) {
  return '';
}

function hideCorrectCelebration() {
  window.clearTimeout(correctCelebrationTimer);
  correctCelebrationTimer = null;
  if (els.correctSubmissionSound) {
    els.correctSubmissionSound.pause();
    els.correctSubmissionSound.currentTime = 0;
  }
  if (els.correctCelebration) {
    els.correctCelebration.hidden = true;
  }
}

function unlockCorrectSound() {
  if (correctSoundUnlocked) return;
  const audio = els.correctSubmissionSound;
  if (!audio) return;
  audio.muted = true;
  const playPromise = audio.play();
  if (!playPromise) return;
  playPromise.then(() => {
    audio.pause();
    audio.currentTime = 0;
    audio.muted = false;
    correctSoundUnlocked = true;
  }).catch(() => {
    audio.muted = false;
  });
}

function showCorrectCelebration() {
  const audio = els.correctSubmissionSound;
  window.clearTimeout(correctCelebrationTimer);
  if (els.correctCelebration) {
    els.correctCelebration.hidden = false;
  }
  if (audio) {
    audio.pause();
    audio.src = `/correct-submission-sound.mp3?event=${encodeURIComponent(makeClientId())}`;
    audio.currentTime = 0;
    audio.muted = false;
    audio.onended = hideCorrectCelebration;
    audio.ontimeupdate = () => {
      if (audio.currentTime >= 20) hideCorrectCelebration();
    };
    const playPromise = audio.play();
    if (playPromise !== undefined) {
      playPromise.catch(err => {
        console.warn('[AUDIO] Browser autoplay policy deferred playback:', err);
      });
    }
  }
  correctCelebrationTimer = window.setTimeout(hideCorrectCelebration, 22000);
}

function handleSubmissionFeedbackEvent(event) {
  if (event?.type !== 'submission_feedback' || !event.event_id) return;
  if (state.handledSubmissionEvents.has(event.event_id)) return;
  state.handledSubmissionEvents.add(event.event_id);
  if (event.verdict === 'correct') {
    for (const [keyframeId, verdict] of state.submissionFeedback) {
      if (verdict === 'wrong') state.submissionFeedback.delete(keyframeId);
    }
  }
  const hasCorrect = [...state.submissionFeedback.values()].includes('correct');
  (event.keyframe_ids || []).forEach(keyframeId => {
    if (event.verdict === 'clear') state.submissionFeedback.delete(String(keyframeId));
    else if (event.verdict !== 'wrong' || !hasCorrect) state.submissionFeedback.set(String(keyframeId), event.verdict);
  });
  renderResults();
  renderSelection();
  if (event.verdict === 'correct') showCorrectCelebration();
  if (event.verdict === 'clear' && ![...state.submissionFeedback.values()].includes('correct')) hideCorrectCelebration();
}

function publishSubmissionFeedback(verdict, submittedItems) {
  const keyframeIds = submittedItems.map(item => String(item?.keyframe_id || '')).filter(Boolean);
  if (!keyframeIds.length) return;
  const event = {
    type: 'submission_feedback',
    event_id: makeClientId(),
    verdict,
    name: state.memberName || state.dresUsername || 'Thành viên',
    keyframe_ids: keyframeIds
  };
  handleSubmissionFeedbackEvent(event);
  fetch('/team/submission-feedback', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(event)
  }).catch(() => {
    // DRES submission has already completed; realtime feedback is best-effort.
  });
}

function clearSubmissionFeedback() {
  const keyframeIds = [...state.submissionFeedback.keys()];
  state.submissionFeedback.clear();
  state.handledSubmissionEvents.clear();
  for (let offset = 0; offset < keyframeIds.length; offset += 100) {
    const event = {
      type: 'submission_feedback',
      event_id: makeClientId(),
      verdict: 'clear',
      name: state.memberName || state.dresUsername || 'Thành viên',
      keyframe_ids: keyframeIds.slice(offset, offset + 100)
    };
    fetch('/team/submission-feedback', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(event)
    }).catch(() => {
      // The local reset should still complete if realtime cleanup is unavailable.
    });
  }
}

async function clearCorrectSubmissionFeedback() {
  const keyframeIds = [...state.submissionFeedback]
    .filter(([, verdict]) => verdict === 'correct')
    .map(([keyframeId]) => keyframeId);
  for (let offset = 0; offset < keyframeIds.length; offset += 100) {
    const event = {
      type: 'submission_feedback',
      event_id: makeClientId(),
      verdict: 'clear',
      name: state.memberName || state.dresUsername || 'Thành viên',
      keyframe_ids: keyframeIds.slice(offset, offset + 100)
    };
    const resp = await fetch('/team/submission-feedback', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(event)
    });
    const payload = await resp.json();
    if (!resp.ok) throw new Error(payload.detail || 'Không đồng bộ được trạng thái CORRECT.');
    handleSubmissionFeedbackEvent(payload);
  }
}

function openLogModal() {
  const currentSummary = state.lastStatusSummary || 'Ready';
  const currentMode = state.lastStatusMode || 'ok';
  
  let content = `=== TRẠNG THÁI HIỆN TẠI: ${currentSummary.toUpperCase()} ===\n`;
  content += `Thời gian: ${new Date().toLocaleString('vi-VN')}\n\n`;
  
  if (state.lastLog && state.lastLog !== 'Chưa có log.') {
    content += `=== CHI TIẾT GẦN NHẤT (LATEST DETAIL / PAYLOAD / RESPONSE) ===\n`;
    content += `${state.lastLog}\n\n`;
  }
  
  if (state.logs && state.logs.length > 0) {
    content += `=== LỊCH SỬ SỰ KIỆN GẦN ĐÂY (EVENT TIMELINE) ===\n`;
    content += state.logs.slice(-40).reverse().join('\n');
  } else {
    content += 'Chưa có lịch sử sự kiện nào.';
  }
  
  if (els.logContent) {
    els.logContent.textContent = content;
  }
  
  const titleEl = document.getElementById('logTitle');
  if (titleEl) {
    titleEl.innerHTML = `📋 Chi tiết Log <span class="badge ${currentMode}" style="margin-left: 8px; font-size: 11px; padding: 2px 7px; text-transform: uppercase;">${escapeHtml(currentSummary)}</span>`;
  }
  
  els.logModal.hidden = false;
}

function closeLogModal() {
  els.logModal.hidden = true;
}

const TIMING_ROWS = [
  ['first_image_total_ms', 'Ảnh đầu tiên phản hồi (End-to-End)', 'Thời gian từ lúc bấm gửi request đến khi ảnh đầu tiên được phản hồi về trình duyệt.'],
  ['text_embedding_ms', 'Mã hóa văn bản (MetaCLIP-2)', 'Trích xuất vector đặc trưng ngữ nghĩa 512 chiều từ câu truy vấn.'],
  ['milvus_search_ms', 'Truy hồi vector (Milvus Database)', 'Tìm kiếm keyframe có độ tương đồng cosine cao nhất trong cơ sở dữ liệu Milvus.'],
  ['text_search_ms', 'Tìm kiếm văn bản (OCR / ASR)', 'Tìm kiếm từ khóa xuất hiện trên màn hình (OCR) hoặc trong giọng nói (ASR).'],
  ['fusion_ranking_ms', 'Hợp nhất đa phương thức & Xếp hạng', 'Tính điểm Harmonic Mean, lọc trùng lặp và sắp xếp Top-K kết quả.'],
  ['transit_ms', 'Truyền tải mạng & Giao vận (Network)', 'Độ trễ truyền nhận HTTP giữa trình duyệt và backend qua mạng.'],
  ['frontend_render_ms', 'Frontend dựng kết quả (DOM)', 'Thời gian tạo cấu trúc DOM và đưa các thẻ kết quả vào giao diện web.'],
  ['first_thumbnail_ms', 'Tải ảnh đầu tiên (Render)', 'Thời gian từ lúc DOM yêu cầu ảnh đến khi ảnh thumbnail đầu tiên vẽ xong.']
];

function formatMilliseconds(value) {
  if (value === null || value === undefined || value === '') return '—';
  const ms = Number(value);
  if (!Number.isFinite(ms)) return '—';
  return `${new Intl.NumberFormat('vi-VN', {
    minimumFractionDigits: 3,
    maximumFractionDigits: 4
  }).format(ms / 1000)} giây`;
}

function resetSearchTiming() {
  state.lastSearchTiming = null;
  els.searchTimingBtn.textContent = 'Tổng thời gian: chưa có';
  els.searchTimingBtn.disabled = true;
  els.searchTimingBtn.hidden = false;
}

function trackThumbnailTimings(clientStarted, renderStarted) {
  const images = [...els.results.querySelectorAll('img')];
  if (!state.lastSearchTiming || images.length === 0) return;
  let completed = 0;
  let firstRecorded = false;
  const record = () => {
    if (!state.lastSearchTiming) return;
    const now = performance.now();
    const elapsedFromSend = now - clientStarted;
    const elapsedFromRender = now - renderStarted;
    if (!firstRecorded) {
      firstRecorded = true;
      state.lastSearchTiming.timings.first_image_total_ms = elapsedFromSend;
      state.lastSearchTiming.timings.first_thumbnail_ms = elapsedFromRender;
      state.lastSearchTiming.clientTotalMs = elapsedFromSend;
      els.searchTimingBtn.textContent = `Tổng thời gian: ${formatMilliseconds(elapsedFromSend)}`;
      if (els.timingModal && !els.timingModal.hidden) {
        renderSearchTiming();
      }
    }
    completed += 1;
    if (completed === images.length) {
      state.lastSearchTiming.timings.all_visible_thumbnails_ms = elapsedFromRender;
      state.lastSearchTiming.timings.all_images_total_ms = elapsedFromSend;
      if (els.timingModal && !els.timingModal.hidden) {
        renderSearchTiming();
      }
    }
  };
  images.forEach(image => {
    if (image.complete && image.naturalWidth > 0) record();
    else {
      image.addEventListener('load', record, {once: true});
      image.addEventListener('error', record, {once: true});
    }
  });
}

function backendMethodLabel(method) {
  if (method === 'asr_fts5') return 'tìm kiếm lời nói bằng ASR';
  if (method && method.endsWith('+asr_fts5')) {
    return `${backendMethodLabel(method.slice(0, -9))} + ASR`;
  }
  if (method === 'ocr_fts5') return 'tìm kiếm văn bản bằng OCR';
  if (method && method.endsWith('+ocr_filter_fts5')) {
    return `${backendMethodLabel(method.slice(0, -16))} + lọc OCR`;
  }
  if (method && method.endsWith('+ocr_fts5')) {
    return `${backendMethodLabel(method.slice(0, -9))} + OCR`;
  }
  if (method === 'linear') return 'tìm tuần tự trên toàn bộ kho vector';
  if (method === 'milvus' || method === 'milvus_metaclip2') return 'Milvus (MetaCLIP-2)';
  if (method === 'faiss') return 'tìm kiếm gần đúng bằng FAISS';
  return method || 'Milvus (MetaCLIP-2)';
}

function renderSearchTiming() {
  const report = state.lastSearchTiming;
  if (!report) return;
  const timings = report.timings || {};
  const backendTotal = Number(timings.total_ms);
  const outsideBackend = Number.isFinite(backendTotal)
    ? Math.max(0, report.clientTotalMs - backendTotal)
    : null;

  els.timingClientTotal.textContent = formatMilliseconds(report.clientTotalMs);
  els.timingBackendTotal.textContent = formatMilliseconds(backendTotal);
  els.timingOutsideBackend.textContent = formatMilliseconds(outsideBackend);
  els.timingBackendNote.textContent =
    `Backend đang dùng ${backendMethodLabel(report.searchBackend)} trên ${new Intl.NumberFormat('vi-VN').format(report.totalCandidates || 0)} vector.`;
  els.timingTableBody.innerHTML = '';

  TIMING_ROWS.forEach(([key, label, description]) => {
    const value = Number(timings[key]);
    if (!Number.isFinite(value)) return;
    if (key === 'text_search_ms' && value <= 0.05) return;
    const row = document.createElement('tr');
    row.innerHTML = `
      <th scope="row">${label}</th>
      <td>${formatMilliseconds(value)}</td>
      <td>${description}</td>`;
    els.timingTableBody.appendChild(row);
  });
}

function openTimingModal() {
  if (!state.lastSearchTiming) return;
  renderSearchTiming();
  els.timingModal.hidden = false;
}

function closeTimingModal() {
  els.timingModal.hidden = true;
}

async function openStatsModal() {
  els.statsModal.hidden = false;
  const name = (state.memberName || state.dresUsername || '').trim();
  els.personalStatsList.innerHTML = '<div class="stats-empty">Đang tải dữ liệu...</div>';
  if (els.teamHistoryList) els.teamHistoryList.innerHTML = '<div class="stats-empty">Đang tải dữ liệu...</div>';
  els.leaderboardList.innerHTML = '<div class="stats-empty">Đang tải dữ liệu...</div>';
  try {
    const resp = await fetch(`/team/user/stats?name=${encodeURIComponent(name)}`);
    if (!resp.ok) throw new Error('Không thể tải thống kê');
    const data = await resp.json();

    els.personalSubCount.textContent = String(data.user_submissions_count || 0);
    if (els.teamHistorySubCount) els.teamHistorySubCount.textContent = String(data.total_team_submissions || 0);
    els.teamSubCount.textContent = String(data.total_team_submissions || 0);

    // Render Personal History
    const personal = data.personal_history || [];
    if (personal.length === 0) {
      els.personalStatsList.innerHTML = `<div class="stats-empty">${name ? `User <strong>${escapeHtml(name)}</strong> chưa nộp câu nào.` : 'Chưa có tên user. Hãy đặt tên để theo dõi.'}</div>`;
    } else {
      els.personalStatsList.innerHTML = personal.map(item => {
        const timeStr = item.timestamp ? new Date(item.timestamp * 1000).toLocaleTimeString() : '';
        const summary = item.content_summary || (Array.isArray(item.row) ? item.row.join(', ') : '');
        return `
          <div class="stats-card">
            <div class="stats-card-main">
              <div style="display: flex; align-items: center; gap: 6px;">
                <span class="stats-card-query">${escapeHtml(item.query_filename)}</span>
                <span class="query-chip-viewer" style="background: #ecfdf5; color: #047857; border-color: #a7f3d0;">${escapeHtml((item.task_type || '').toUpperCase())}</span>
              </div>
              <span class="stats-card-answer"><strong>Nội dung nộp:</strong> ${escapeHtml(summary)}</span>
            </div>
            <span class="stats-card-time">${escapeHtml(timeStr)}</span>
          </div>
        `;
      }).join('');
    }

    // Render Team History (Who modified what, which question)
    const teamHistory = data.team_history || [];
    if (els.teamHistoryList) {
      if (teamHistory.length === 0) {
        els.teamHistoryList.innerHTML = '<div class="stats-empty">Chưa có hoạt động nộp bài nào từ đội.</div>';
      } else {
        els.teamHistoryList.innerHTML = teamHistory.map(item => {
          const timeStr = item.timestamp ? new Date(item.timestamp * 1000).toLocaleTimeString() : '';
          const summary = item.content_summary || (Array.isArray(item.row) ? item.row.join(', ') : '');
          const isMe = name && (item.user_name || '').trim().toLowerCase() === name.toLowerCase();
          return `
            <div class="stats-card" style="border-left: 3px solid ${isMe ? 'var(--accent)' : '#9ca3af'};">
              <div class="stats-card-main">
                <div style="display: flex; align-items: center; gap: 6px;">
                  <span class="query-chip-viewer" style="${isMe ? 'background: #fdf2f2; color: var(--accent); border-color: #fca5a5;' : ''}">👤 ${escapeHtml(item.user_name || 'Ẩn danh')}</span>
                  <span class="stats-card-query">${escapeHtml(item.query_filename)}</span>
                  <span style="font-size: 11px; font-weight: 700; color: #6b7280;">[${escapeHtml((item.task_type || '').toUpperCase())}]</span>
                </div>
                <span class="stats-card-answer"><strong>Đã nộp/sửa:</strong> ${escapeHtml(summary)}</span>
              </div>
              <span class="stats-card-time">${escapeHtml(timeStr)}</span>
            </div>
          `;
        }).join('');
      }
    }

    // Render Leaderboard
    const leaderboard = data.leaderboard || [];
    if (leaderboard.length === 0) {
      els.leaderboardList.innerHTML = '<div class="stats-empty">Toàn đội chưa nộp câu nào.</div>';
    } else {
      els.leaderboardList.innerHTML = leaderboard.map((item, idx) => `
        <div class="leaderboard-item">
          <div>
            <span class="leaderboard-rank ${idx === 0 ? 'top-1' : ''}">${idx + 1}</span>
            <span class="leaderboard-name">${escapeHtml(item.name)}</span>
          </div>
          <span class="leaderboard-count">${item.count} câu</span>
        </div>
      `).join('');
    }
  } catch (err) {
    els.personalStatsList.innerHTML = `<div class="stats-empty is-error">${escapeHtml(err.message || String(err))}</div>`;
  }
}

function closeStatsModal() {
  els.statsModal.hidden = true;
}

function openShortcutsModal() {
  if (els.shortcutsModal) {
    els.shortcutsModal.hidden = false;
  }
}

function closeShortcutsModal() {
  if (els.shortcutsModal) els.shortcutsModal.hidden = true;
}

const NOTE_STORAGE_KEY = 'aic_user_quick_note';
let noteSyncTimer = null;

function renderQuickNoteStatus() {
  if (!els.quickNoteStatus) return;
  const note = state.teamNote;
  if (note && note.updated_at) {
    const timeStr = new Date(note.updated_at * 1000).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    });
    const author = note.updated_by || 'Thành viên';
    els.quickNoteStatus.textContent = `Đồng bộ: ${author} (${timeStr})`;
  } else {
    els.quickNoteStatus.textContent = 'Đồng bộ cả đội';
  }
}

function applyTeamNote(note) {
  if (!note || typeof note !== 'object') return;
  state.teamNote = note;
  const isFocused = document.activeElement === els.quickNoteTextarea;
  if (els.quickNoteTextarea && !isFocused) {
    els.quickNoteTextarea.value = note.content || '';
    localStorage.setItem(NOTE_STORAGE_KEY, note.content || '');
  }
  renderQuickNoteStatus();
}

function syncQuickNoteToServer(content) {
  if (els.quickNoteStatus) {
    els.quickNoteStatus.textContent = 'Đang đồng bộ...';
  }
  fetch('/team/note', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      content: content,
      client_id: state.clientId,
      name: state.memberName || state.dresUsername || 'Thành viên'
    })
  }).then(res => {
    if (res.ok) return res.json();
    throw new Error('Sync failed');
  }).then(teamState => {
    if (teamState && teamState.team_note) {
      state.teamNote = teamState.team_note;
      renderQuickNoteStatus();
    }
  }).catch(() => {
    if (els.quickNoteStatus) {
      els.quickNoteStatus.textContent = 'Lưu máy (Lỗi sync)';
    }
  });
}

function openQuickNoteModal() {
  if (!els.quickNoteModal) return;
  els.quickNoteModal.hidden = false;
  els.quickNoteBtn?.classList.add('is-active');
  els.quickNoteBtn?.setAttribute('aria-expanded', 'true');
  if (els.quickNoteTextarea) {
    if (state.teamNote && state.teamNote.updated_at) {
      els.quickNoteTextarea.value = state.teamNote.content || '';
    } else {
      els.quickNoteTextarea.value = localStorage.getItem(NOTE_STORAGE_KEY) || '';
    }
    renderQuickNoteStatus();
    setTimeout(() => els.quickNoteTextarea.focus(), 30);
  }
}

function closeQuickNoteModal() {
  if (!els.quickNoteModal) return;
  els.quickNoteModal.hidden = true;
  els.quickNoteBtn?.classList.remove('is-active');
  els.quickNoteBtn?.setAttribute('aria-expanded', 'false');
}

function toggleQuickNoteModal() {
  if (!els.quickNoteModal) return;
  if (els.quickNoteModal.hidden) {
    openQuickNoteModal();
  } else {
    closeQuickNoteModal();
  }
}

function normalizeOcrPercent(value, fallback = 41) {
  const parsed = Number(value);
  const fallbackValue = Number(fallback);
  const resolved = Number.isFinite(parsed) ? parsed : (Number.isFinite(fallbackValue) ? fallbackValue : 41);
  return Math.round(Math.min(100, Math.max(0, resolved)));
}

function normalizeAsrPercent(value, fallback = 20) {
  const parsed = Number(value);
  const fallbackValue = Number(fallback);
  const resolved = Number.isFinite(parsed) ? parsed : (Number.isFinite(fallbackValue) ? fallbackValue : 20);
  return Math.round(Math.min(100, Math.max(0, resolved)));
}

function syncSingleQuerySource(card) {
  card.querySelectorAll('[data-query-source]').forEach(section => {
    section.classList.toggle('is-active', section.dataset.querySource === state.queryMode);
  });
}

function renderStages() {
  els.stageList.innerHTML = '';
  state.stages.forEach((stage, index) => {
    const stageNumber = index + 1;
    const isCompletedTemporalStage = index < state.temporalStage;
    const stageOcrPercent = normalizeOcrPercent(stage.ocrWeight, 41);
    const stageAsrPercent = normalizeAsrPercent(stage.asrWeight, 20);
    const card = document.createElement('section');
    card.className = 'stage-card' + (state.stages.length > 1 ? ' has-remove-btn' : '');
    card.dataset.stageId = stage.id;
    card.innerHTML = `
      <div class="stage-fields" ${isCompletedTemporalStage && stage.temporalExpanded === false ? 'hidden' : ''}>
        <div class="text-query-field">
          <div class="query-field-header">
            <div style="display: flex; align-items: center; gap: 6px;">
              ${isCompletedTemporalStage ? '<span class="badge" style="padding: 2px 6px; font-size: 11px; line-height: 1;">Đã tìm</span>' : ''}
              <span class="query-field-heading"><b class="query-field-icon" aria-hidden="true">${stageLetter(index)}</b>Text Query</span>
            </div>
            ${state.stages.length > 1 ? `<button class="stage-remove" type="button" title="Xóa Query ${stageLetter(index)}" aria-label="Xóa Query ${stageLetter(index)}">${trashIcon()}</button>` : ''}
          </div>
          <textarea class="text-query" placeholder="Mô tả hành động ${stageLetter(index)}..."></textarea>
        </div>

        <label class="ocr-query-field">
          <span class="query-field-heading"><b class="query-field-icon" aria-hidden="true">${ocrQueryIcon()}</b>OCR Query</span>
          <input class="stage-ocr-query" type="text" placeholder="Nhập chữ xuất hiện trong frame..." autocomplete="off" />
        </label>
        <output class="stage-ocr-weight-value" hidden>${stageOcrPercent}%</output>
        <input class="stage-ocr-weight" type="range" min="0" max="100" value="${stageOcrPercent}" step="1" aria-label="Độ chú trọng OCR Query ${stageNumber}" />
        
        <label class="asr-query-field">
          <span class="query-field-heading"><b class="query-field-icon" aria-hidden="true">${asrQueryIcon()}</b>ASR Query</span>
          <input class="stage-asr-query" type="text" placeholder="Nhập lời nói cần tìm trong transcript..." autocomplete="off" />
        </label>
        <output class="stage-asr-weight-value" hidden>${stageAsrPercent}%</output>
        <input class="stage-asr-weight" type="range" min="0" max="100" value="${stageAsrPercent}" step="1" aria-label="Độ chú trọng ASR Query ${stageNumber}" />

        ${isCompletedTemporalStage ? `<button class="stage-re-search-btn" type="button" data-temporal-search-stage="${index}">Tìm lại Query ${stageLetter(index)}</button>` : ''}
      </div>`;

    const textarea = card.querySelector('.text-query');
    if (textarea) {
      textarea.value = stage.query || '';
      textarea.addEventListener('input', () => {
        stage.query = textarea.value;
        updateStageFusionSummary();
      });
      textarea.addEventListener('keydown', event => {
        if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
          event.preventDefault();
          event.stopPropagation();
          state.queryMode = 'text';
          performSearch(state.searchMode === 'temporal' ? index : null);
        }
      });
    }

    if (isCompletedTemporalStage) {
      const stageHead = card.querySelector('.stage-head');
      const toggleCompletedStage = () => {
        stage.temporalExpanded = stage.temporalExpanded === false;
        renderStages();
      };
      stageHead?.addEventListener('click', toggleCompletedStage);
      stageHead?.addEventListener('keydown', event => {
        if (event.key === 'Enter' && !event.isComposing) {
          event.preventDefault();
          performSearch(index);
          return;
        }
        if (event.key === ' ') {
          event.preventDefault();
          toggleCompletedStage();
        }
      });
    }

    const stageOcrInput = card.querySelector('.stage-ocr-weight');
    const stageAsrInput = card.querySelector('.stage-asr-weight');
    const stageOcrQuery = card.querySelector('.stage-ocr-query');
    const stageAsrQuery = card.querySelector('.stage-asr-query');

    const updateStageFusionSummary = () => {
      const summary = card.querySelector('.fusion-weight-summary');
      if (!summary) return;
      if (state.asrOnly) {
        summary.innerHTML = '<span>Hình ảnh 0%</span><span>Text OCR 0%</span><span>ASR 100%</span>';
        return;
      }
      const weights = fusionWeightsForStage(stage, {
        hasSemantic: Boolean(String(stage.query || '').trim()),
        hasOcr: Boolean(String(stage.ocrQuery || '').trim()),
        hasAsr: Boolean(String(stage.asrQuery || '').trim())
      });
      summary.innerHTML = `<span>Hình ảnh ${Math.round(weights.metaclip_weight * 100)}%</span><span>Text OCR ${Math.round(weights.ocr_weight * 100)}%</span><span>ASR ${Math.round(weights.asr_weight * 100)}%</span>`;
    };

    if (stageOcrQuery) {
      stageOcrQuery.value = stage.ocrQuery || '';
      stageOcrQuery.addEventListener('input', () => {
        stage.ocrQuery = stageOcrQuery.value;
        updateStageFusionSummary();
      });
      stageOcrQuery.addEventListener('keydown', event => {
        if (event.key === 'Enter' && !event.isComposing) {
          event.preventDefault();
          performSearch(state.searchMode === 'temporal' ? index : null);
        }
      });
    }

    if (stageAsrQuery) {
      stageAsrQuery.value = stage.asrQuery || '';
      stageAsrQuery.disabled = state.backend?.asr_available !== true;
      stageAsrQuery.title = stageAsrQuery.disabled ? 'Backend ASR chưa sẵn sàng' : '';
      stageAsrQuery.addEventListener('input', () => {
        stage.asrQuery = stageAsrQuery.value;
        updateStageFusionSummary();
      });
      stageAsrQuery.addEventListener('keydown', event => {
        if (event.key === 'Enter' && !event.isComposing) {
          event.preventDefault();
          event.stopPropagation();
          performSearch(state.searchMode === 'temporal' ? index : null);
        }
      });
    }

    if (stageOcrInput) {
      stage.ocrWeight = stageOcrPercent;
      stageOcrInput.addEventListener('input', () => {
        let percent = normalizeOcrPercent(stageOcrInput.value, stageOcrPercent);
        let asr = normalizeAsrPercent(stageAsrInput?.value, stageAsrPercent);
        if (percent + asr > 100) {
          asr = 100 - percent;
          if (stageAsrInput) {
            stageAsrInput.value = asr;
            stage.asrWeight = asr;
            stageAsrInput.setAttribute('aria-valuetext', `ASR ${asr}%`);
            const output = card.querySelector('.stage-asr-weight-value');
            if (output) output.textContent = `${asr}%`;
          }
        }
        stage.ocrWeight = percent;
        stageOcrInput.setAttribute('aria-valuetext', `Text OCR ${percent}%`);
        const output = card.querySelector('.stage-ocr-weight-value');
        if (output) output.textContent = `${percent}%`;
        updateStageFusionSummary();
        state.fusionWeightsTouched = true;
      });
    }

    if (stageAsrInput) {
      stage.asrWeight = stageAsrPercent;
      stageAsrInput.disabled = state.backend?.asr_available !== true;
      stageAsrInput.title = state.backend?.asr_available !== true ? 'Backend ASR chưa sẵn sàng' : '';
      stageAsrInput.addEventListener('input', () => {
        let percent = normalizeAsrPercent(stageAsrInput.value, stageAsrPercent);
        let ocr = normalizeOcrPercent(stageOcrInput?.value, stageOcrPercent);
        if (percent + ocr > 100) {
          ocr = 100 - percent;
          if (stageOcrInput) {
            stageOcrInput.value = ocr;
            stage.ocrWeight = ocr;
            stageOcrInput.setAttribute('aria-valuetext', `Text OCR ${ocr}%`);
            const output = card.querySelector('.stage-ocr-weight-value');
            if (output) output.textContent = `${ocr}%`;
          }
        }
        stage.asrWeight = percent;
        stageAsrInput.setAttribute('aria-valuetext', `ASR ${percent}%`);
        const output = card.querySelector('.stage-asr-weight-value');
        if (output) output.textContent = `${percent}%`;
        updateStageFusionSummary();
        state.fusionWeightsTouched = true;
      });
    }

    updateStageFusionSummary();
    card.querySelector('.stage-remove')?.addEventListener('click', () => removeStage(stage.id));
    card.querySelector('[data-temporal-search-stage]')?.addEventListener('click', () => performSearch(index));

    els.stageList.appendChild(card);
  });
}

function invalidateTemporalResults() {
  state.results = [];
  resetSearchTiming();
  renderResults();
  els.searchMeta.textContent = '';
  showError('');
}

function addTemporalStage() {
  if (state.stages.length >= 5) return;
  
  const textFields = document.querySelectorAll('.text-query');
  const ocrFields = document.querySelectorAll('.stage-ocr-query');
  const asrFields = document.querySelectorAll('.stage-asr-query');
  const currentStageIndex = state.stages.length - 1;
  
  const hasContent = textFields[currentStageIndex]?.value?.trim() 
    || ocrFields[currentStageIndex]?.value?.trim() 
    || asrFields[currentStageIndex]?.value?.trim();

  // Luôn tạo trước stage mới để hệ thống biết đang ở chế độ temporal (cần > 1 stage)
  const nextIndex = state.stages.length;
  state.searchMode = 'temporal';
  state.queryMode = 'text';
  state.stages.push({
    id: `${Date.now()}-${nextIndex}`,
    name: `Hành động ${stageLetter(nextIndex)}`,
    query: '',
    ocrQuery: '',
    asrQuery: '',
    ocrWeight: normalizeOcrPercent(
      state.stages[state.stages.length - 1]?.ocrWeight,
      41
    ),
    asrWeight: normalizeAsrPercent(
      state.stages[state.stages.length - 1]?.asrWeight,
      20
    ),
    temporalExpanded: true
  });

  // Render UI ngay lập tức để người dùng thấy Tab B được thêm vào
  invalidateTemporalResults();
  renderStages();
  syncSearchModeControls();
  els.stageList.querySelector('.stage-card:last-child .text-query')?.focus();

  // Nếu người dùng đang ở một stage chưa search và có nhập liệu, tự động search stage vừa điền
  if (currentStageIndex === state.temporalStage && hasContent) {
    // Gọi search cho stage trước đó. 
    performSearch(state.temporalStage);
  }
}

function removeStage(stageId) {
  if (state.stages.length <= 1) return;
  state.stages = state.stages.filter(stage => stage.id !== stageId);
  state.searchMode = 'temporal';
  invalidateTemporalResults();
  renderStages();
  syncSearchModeControls();
}

function collectQueries() {
  return [...document.querySelectorAll('.stage-card .text-query')]
    .map(textarea => textarea.value.trim());
}

function collectOcrQueries() {
  return state.stages.map(stage => String(stage.ocrQuery || '').trim());
}

function collectAsrQueries() {
  return state.stages.map(stage => String(stage.asrQuery || '').trim());
}

function collectQuery() {
  return collectQueries().filter(Boolean).join(' | ');
}

function setSearchMode(mode) {
  state.searchMode = 'temporal';
  syncSearchModeControls();
}

function syncSearchModeControls() {
  if (els.searchModeToggle) els.searchModeToggle.hidden = true;

}

function getEmbeddingModelLabel(model) {
  if (model === 'beit3') return 'BEiT-3';
  if (model === 'siglip2') return 'SigLIP-2';
  return 'MetaCLIP-2';
}

function syncEmbeddingModelControls() {
  const model = state.embeddingModel;
  const isBeit3 = model === 'beit3';
  const isSiglip2 = model === 'siglip2';
  if (els.embeddingModelToggle) {
    els.embeddingModelToggle.dataset.model = model;
    els.embeddingModelToggle.textContent = getEmbeddingModelLabel(model);
    els.embeddingModelToggle.title = `Đang dùng ${getEmbeddingModelLabel(model)}. Bấm để đổi sang mô hình khác.`;
    els.embeddingModelToggle.setAttribute('aria-label', `Mô hình embedding ${getEmbeddingModelLabel(model)}`);
    els.embeddingModelToggle.classList.toggle('is-beit3', isBeit3);
    els.embeddingModelToggle.classList.toggle('is-siglip2', isSiglip2);
  }
}

async function refreshHealth() {
  try {
    const resp = await fetch('/health');
    const health = await resp.json();
    state.backend = health;

    // Update Milvus status pill in top right corner
    const pill = document.getElementById('milvusStatusPill');
    const text = document.getElementById('milvusStatusText');
    if (health.status === 'ok') {
      const total = health.milvus_stats?.total_entities || health.milvus_stats?.row_count || 37805;
      if (pill) pill.classList.remove('offline');
      if (text) text.textContent = `Milvus: Online (${Number(total).toLocaleString()} moments)`;
    } else {
      if (pill) pill.classList.add('offline');
      if (text) text.textContent = 'Milvus: Disconnected';
    }

    if (health.embedding_models?.[state.embeddingModel]?.available === false) {
      state.embeddingModel = 'metaclip';
    }
    const ocrModels = health.ocr_models || {};
    if (state.ocrModel && ocrModels[state.ocrModel]?.available !== true) {
      if (ocrModels['union']?.available) {
        state.ocrModel = 'union';
      } else if (ocrModels['ppocr']?.available) {
        state.ocrModel = 'ppocr';
      } else if (ocrModels['monkey']?.available) {
        state.ocrModel = 'monkey';
      }
    }
    const defaults = health.default_fusion_weights;
    if (!state.fusionWeightsTouched && defaults && Number(defaults.metaclip) + Number(defaults.ocr) > 0) {
      const ocrPercent = Math.round(
        Number(defaults.ocr) / (Number(defaults.metaclip) + Number(defaults.ocr)) * 100
      );
      if (state.stages[0]) state.stages[0].ocrWeight = ocrPercent;
      state.stages.forEach(stage => {
        stage.ocrWeight = ocrPercent;
      });
      if (Number(defaults.asr) > 0) {
        state.asrWeight = normalizeAsrPercent(Number(defaults.asr) * 100);
        if (state.stages[0]) state.stages[0].asrWeight = state.asrWeight;
      }
    }
    renderStages();
    setStatus('Đã kết nối', 'ok');
  } catch {
    const pill = document.getElementById('milvusStatusPill');
    const text = document.getElementById('milvusStatusText');
    if (pill) pill.classList.add('offline');
    if (text) text.textContent = 'Milvus: Offline';
    setStatus('Mất kết nối', 'error');
  }
}

function sortResults(results) {
  return [...results].sort((a, b) =>
    Number(b.sequence_score ?? b.score ?? 0) - Number(a.sequence_score ?? a.score ?? 0)
  );
}

function groupShotSuggestions(results, limit) {
  const groups = new Map();
  for (const item of sortResults(results)) {
    const key = item.shot_id == null
      ? `frame:${item.keyframe_id}`
      : `shot:${normalizeVideoId(item.video_id)}:${item.shot_id}`;
    if (!groups.has(key)) groups.set(key, []);
    const frames = groups.get(key);
    if (frames.length < 5) frames.push(item);
  }
  return [...groups.values()]
    .sort((left, right) =>
      Math.max(...right.map(item => Number(item.cosine_similarity ?? item.score ?? 0)))
      - Math.max(...left.map(item => Number(item.cosine_similarity ?? item.score ?? 0)))
    )
    .flat()
    .slice(0, limit)
    .map((item, index) => ({...item, rank: index + 1}));
}

function syncFusionWeights() {
  // Fusion weight summary is rendered and synced per stage card in renderStages()
}

function fusionWeightsForStage(stage, {hasSemantic = true, hasOcr = true, hasAsr = true} = {}) {
  const ocrPercent = hasOcr ? normalizeOcrPercent(stage?.ocrWeight, 41) : 0;
  const asrPercent = hasAsr && state.backend?.asr_available === true ? normalizeAsrPercent(stage?.asrWeight, 20) : 0;
  
  let ocrWeight = ocrPercent / 100;
  let asrWeight = asrPercent / 100;
  let metaclipWeight = 1 - ocrWeight - asrWeight;
  
  if (!hasSemantic) {
    metaclipWeight = 0;
  }
  
  const total = metaclipWeight + ocrWeight + asrWeight;
  if (total <= 0) {
    return {
      metaclip_weight: hasSemantic ? 1 : 0,
      ocr_weight: hasOcr && !hasSemantic ? 1 : 0,
      asr_weight: hasAsr && !hasSemantic && !hasOcr ? 1 : 0
    };
  }
  
  return {
    metaclip_weight: metaclipWeight / total,
    ocr_weight: ocrWeight / total,
    asr_weight: asrWeight / total
  };
}

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}

function collectVideoFilter() {
  return els.videoFilter.value.trim();
}



function normalizeVideoId(value) {
  return String(value || '').trim().toUpperCase().replace(/[-_]/g, '_');
}

function applyVideoFilter(results, videoFilter) {
  const normalizedFilter = normalizeVideoId(videoFilter);
  const rankedResults = sortResults(results);
  if (!normalizedFilter) return rankedResults;
  return rankedResults.filter(item => normalizeVideoId(item.video_id) === normalizedFilter);
}

function searchTopK() {
  return 200;
}

function formatVideoTime(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return '0:00';
  const rounded = Math.floor(seconds);
  const mins = Math.floor(rounded / 60);
  const secs = String(rounded % 60).padStart(2, '0');
  return `${mins}:${secs}`;
}

function volumeIcon(volume) {
  if (volume <= 0) {
    return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4Z"></path><path d="m17 9 4 4m0-4-4 4"></path></svg>';
  }
  if (volume < 0.5) {
    return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4Z"></path><path d="M16 9.5c.6.7.9 1.5.9 2.5s-.3 1.8-.9 2.5"></path></svg>';
  }
  return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4Z"></path><path d="M16 8c1.2 1.1 1.8 2.4 1.8 4s-.6 2.9-1.8 4"></path><path d="M19 5c2 1.9 3 4.2 3 7s-1 5.1-3 7"></path></svg>';
}

function playIcon(paused) {
  if (paused) {
    return '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><polygon points="6 3 20 12 6 21 6 3"></polygon></svg>';
  }
  return '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="4" width="4" height="16" rx="1"></rect><rect x="14" y="4" width="4" height="16" rx="1"></rect></svg>';
}

function trashIcon() {
  return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18"></path><path d="M19 6v14H5V6"></path><path d="M8 6V4h8v2"></path><path d="M10 11v5M14 11v5"></path></svg>';
}

function textQueryIcon() {
  return '<svg viewBox="0 0 24 24"><path d="M4 6h16M4 12h13M4 18h9"></path></svg>';
}

function ocrQueryIcon() {
  return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7V4h3"/><path d="M20 7V4h-3"/><path d="M20 17v3h-3"/><path d="M4 17v3h3"/><line x1="9" y1="9" x2="15" y2="9"/><line x1="12" y1="9" x2="12" y2="15"/></svg>';
}

function asrQueryIcon() {
  return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="22"/></svg>';
}

function addToTrayIcon() {
  return '<i data-lucide="circle-plus" aria-hidden="true"></i>';
}

function openVideoIcon() {
  return '<i data-lucide="clapperboard" aria-hidden="true"></i>';
}

function framesGalleryIcon() {
  return '<i data-lucide="images" aria-hidden="true"></i>';
}

function zoomIcon() {
  return '<i data-lucide="zoom-in" aria-hidden="true"></i>';
}

function submitIcon() {
  return '<i data-lucide="send" aria-hidden="true"></i>';
}

function refreshIcons(root = document) {
  window.lucide?.createIcons({root});
}

let lastPausedState = null;
let lastEffectiveVolume = null;
let isDraggingProgress = false;

function updateVideoControls() {
  const duration = Number.isFinite(els.player.duration) ? els.player.duration : 0;
  const current = Number.isFinite(els.player.currentTime) ? els.player.currentTime : 0;
  const effectiveVolume = els.player.muted ? 0 : els.player.volume;

  if (lastPausedState !== els.player.paused) {
    lastPausedState = els.player.paused;
    els.videoPlayBtn.innerHTML = playIcon(els.player.paused);
  }
  if (lastEffectiveVolume !== effectiveVolume) {
    lastEffectiveVolume = effectiveVolume;
    els.videoVolumeBtn.innerHTML = volumeIcon(effectiveVolume);
    els.videoVolumeSlider.value = String(Math.round(effectiveVolume * 100));
    els.videoVolumeValue.textContent = `${Math.round(effectiveVolume * 100)}%`;
  }

  els.videoTime.textContent = `${formatVideoTime(current)} / ${formatVideoTime(duration)}`;
  const progressRatio = duration > 0 ? Math.min(1, Math.max(0, current / duration)) : 0;
  if (!isDraggingProgress) {
    els.videoProgress.value = String(Math.round(progressRatio * 1000));
    const percent = (progressRatio * 100).toFixed(2);
    els.videoProgress.style.background = `linear-gradient(to right, var(--brand) ${percent}%, var(--line) ${percent}%)`;
  }

  // Do not allow premature 0.0s timeupdate during initial load to yank filmstrip back to frame 0
  if (state.isInitialVideoLoad) {
    const targetSeconds = (state.activeVideoItem ? answerTimeMs(state.activeVideoItem) / 1000.0 : 0) || 0;
    if (targetSeconds > 0.5 && current < 0.1) {
      return;
    }
  }

  updateVideoFrameStripActive(true);
}

function setVideoRate(rate) {
  els.player.playbackRate = rate;
  els.videoSpeedBtn.textContent = `x${rate}`;
  document.querySelectorAll('.video-speed-option').forEach(btn => {
    const active = Number(btn.dataset.rate) === rate;
    btn.classList.toggle('is-active', active);
    btn.setAttribute('aria-checked', String(active));
  });
}

function closeVideoControlPopovers() {
  els.videoSpeedMenu.hidden = true;
  els.videoVolumePopover.hidden = true;
  els.videoSpeedBtn.setAttribute('aria-expanded', 'false');
  els.videoVolumeBtn.setAttribute('aria-expanded', 'false');
}

function toggleVideoControlPopover(popover, button) {
  const shouldOpen = popover.hidden;
  closeVideoControlPopovers();
  if (shouldOpen) {
    popover.hidden = false;
    button.setAttribute('aria-expanded', 'true');
  }
}

function seekVideoToSeconds(seconds, shouldPlay = false) {
  const duration = Number.isFinite(els.player.duration) ? els.player.duration : 0;
  const target = Math.max(0, duration > 0 ? Math.min(seconds, duration - 0.1) : seconds);
  els.player.currentTime = target;
  if (shouldPlay) els.player.play().catch(() => {});
  updateVideoControls();
}

function uniqueVideoFrames(videoId, activeItem) {
  const byKey = new Map();
  const addItem = item => {
    if (!item || item.video_id !== videoId || !item.keyframe_id) return;
    byKey.set(item.keyframe_id, item);
  };
  state.results.forEach(item => {
    if (Array.isArray(item.scenes)) {
      item.scenes.forEach(addItem);
    } else {
      addItem(item);
    }
  });
  state.teamVotes.forEach(vote => addItem(vote.item));
  state.trakeFrames.forEach(frame => addItem(frame.item));
  addItem(activeItem);
  return [...byKey.values()].sort((a, b) => answerTimeMs(a) - answerTimeMs(b));
}

let stripScrollRafId = null;

function animateStripScrollTo(targetScrollLeft, duration = 180) {
  if (!els.videoFrameStrip) return;
  if (stripScrollRafId) {
    cancelAnimationFrame(stripScrollRafId);
    stripScrollRafId = null;
  }
  const start = els.videoFrameStrip.scrollLeft;
  const delta = targetScrollLeft - start;
  if (Math.abs(delta) < 2) {
    els.videoFrameStrip.scrollLeft = targetScrollLeft;
    return;
  }
  const startTime = performance.now();
  function step(now) {
    const elapsed = now - startTime;
    const progress = Math.min(1, elapsed / duration);
    // easeOutCubic: 1 - (1 - progress)^3 for butter-smooth gliding
    const ease = 1 - Math.pow(1 - progress, 3);
    els.videoFrameStrip.scrollLeft = start + delta * ease;
    if (progress < 1) {
      stripScrollRafId = requestAnimationFrame(step);
    } else {
      stripScrollRafId = null;
    }
  }
  stripScrollRafId = requestAnimationFrame(step);
}

function centerActiveFrameInStrip(targetThumb = null, smooth = false) {
  if (!els.videoFrameStrip) return;
  const target = targetThumb
    || (lastActiveStripThumb && els.videoFrameStrip.contains(lastActiveStripThumb) ? lastActiveStripThumb : null)
    || els.videoFrameStrip.querySelector('.video-frame-thumb.is-active')
    || els.videoFrameStrip.querySelector('.video-frame-thumb.is-candidate-shot')
    || els.videoFrameStrip.firstElementChild;
  if (!target) return;
  const strip = els.videoFrameStrip;
  const stripWidth = strip.clientWidth;
  if (stripWidth <= 0) {
    window.requestAnimationFrame(() => centerActiveFrameInStrip(target, smooth));
    return;
  }
  // Pure mathematical alignment: target.offsetLeft relative to strip container
  // Completely eliminates getBoundingClientRect() and forced reflow lag
  const targetScrollLeft = target.offsetLeft - (stripWidth / 2) + (target.offsetWidth / 2);
  const clampedScrollLeft = Math.max(0, targetScrollLeft);

  if (smooth) {
    animateStripScrollTo(clampedScrollLeft, els.player.paused ? 220 : 180);
  } else {
    if (stripScrollRafId) {
      cancelAnimationFrame(stripScrollRafId);
      stripScrollRafId = null;
    }
    strip.scrollLeft = clampedScrollLeft;
  }
}

function renderVideoFrameItems(items, activeItem) {
  if (!els.videoFrameStrip) return;
  if (!items || items.length === 0) {
    els.videoFrameStrip.innerHTML = '';
    state.stripThumbLookup = [];
    return;
  }

  // Ensure items are always ordered chronologically
  const sortedItems = [...items].sort((a, b) => {
    const ta = Number.isFinite(a.timestamp_seconds) ? a.timestamp_seconds : (answerTimeMs(a) / 1000);
    const tb = Number.isFinite(b.timestamp_seconds) ? b.timestamp_seconds : (answerTimeMs(b) / 1000);
    return ta - tb;
  });

  const frag = document.createDocumentFragment();
  sortedItems.forEach(item => {
    const seconds = Number.isFinite(item.timestamp_seconds) ? item.timestamp_seconds : (answerTimeMs(item) / 1000);
    const isCurrentFrame = Boolean(item.is_current)
      || (activeItem && item.keyframe_id === activeItem.keyframe_id)
      || (activeItem && item.frame_id !== undefined && activeItem.frame_id !== undefined && Number(item.frame_id) === Number(activeItem.frame_id));
    const btn = document.createElement('button');
    btn.className = `video-frame-thumb${isCurrentFrame ? ' is-candidate-shot' : ''}`;
    btn.type = 'button';
    btn.dataset.seconds = String(seconds);
    btn.dataset.keyframeId = String(item.keyframe_id || '');
    if (item.shot_id !== undefined) btn.dataset.shotId = String(item.shot_id ?? '');
    if (item.frame_id !== undefined) btn.dataset.frameId = String(item.frame_id ?? '');
    const titleText = item.frame_id !== undefined
      ? `Frame ${item.frame_id} · ${formatVideoTime(seconds)}`
      : `Shot ${item.shot_id} · ${formatVideoTime(seconds)}`;
    const labelText = item.frame_id !== undefined
      ? `F${item.frame_id} · ${formatVideoTime(seconds)}`
      : formatVideoTime(seconds);
    btn.title = titleText;
    const thumbnailUrl = item.thumbnail_url || item.image_url || `/thumbnail/${encodeURIComponent(item.keyframe_id)}`;
    btn.innerHTML = `
      <span class="playhead-needle" aria-hidden="true"></span>
      <img src="${escapeHtml(thumbnailUrl)}" alt="${item.video_id} ${item.frame_id !== undefined ? 'frame ' + item.frame_id : 'shot ' + item.shot_id}" loading="lazy" />
      <span>${labelText}</span>`;
    btn.addEventListener('click', () => {
      if (state.hasDraggedStrip) return;
      seekVideoToSeconds(seconds, true);
      centerActiveFrameInStrip(btn, true);
    });
    frag.appendChild(btn);
  });

  // Temporarily hide visually to pre-position scrollLeft without showing frame 0
  els.videoFrameStrip.style.visibility = 'hidden';
  els.videoFrameStrip.innerHTML = '';
  els.videoFrameStrip.appendChild(frag);

  // Cache thumbnail metadata list for fast O(log N) binary search lookup
  state.stripThumbLookup = [];
  const children = els.videoFrameStrip.children;
  for (let i = 0; i < children.length; i++) {
    const el = children[i];
    state.stripThumbLookup.push({
      el,
      seconds: Number(el.dataset.seconds) || 0
    });
  }

  // Synchronously compute and align scroll position immediately via mathematical offset
  const candidateTarget = els.videoFrameStrip.querySelector('.video-frame-thumb.is-candidate-shot')
    || els.videoFrameStrip.firstElementChild;
  if (candidateTarget) {
    lastActiveStripThumb = candidateTarget;
    candidateTarget.classList.add('is-active');
    const stripWidth = els.videoFrameStrip.clientWidth;
    if (stripWidth > 0) {
      const targetScrollLeft = candidateTarget.offsetLeft - (stripWidth / 2) + (candidateTarget.offsetWidth / 2);
      els.videoFrameStrip.scrollLeft = Math.max(0, targetScrollLeft);
    }
  }
  els.videoFrameStrip.style.visibility = '';

  centerActiveFrameInStrip(candidateTarget, false);
  window.requestAnimationFrame(() => centerActiveFrameInStrip(candidateTarget, false));
  window.setTimeout(() => centerActiveFrameInStrip(candidateTarget, false), 40);
  updateVideoFrameStripActive();
}

function renderVideoFrameStrip(activeItem) {
  if (!els.videoFrameStrip) return;
  lastActiveStripThumb = null;
  renderVideoFrameItems(uniqueVideoFrames(activeItem.video_id, activeItem), activeItem);
  state.activeFrameContextFrames = [];
  state.activeShotContextFrames = [];
  if (els.expandShotContextBtn) els.expandShotContextBtn.disabled = true;
  if (els.expandFrameContextBtn) els.expandFrameContextBtn.disabled = false;

  const timestampMs = Math.max(0, Math.round(answerTimeMs(activeItem) || 0));

  // Prefetch shot-context in background so 24-shot overview button is ready if needed
  if (activeItem.shot_id !== null && activeItem.shot_id !== undefined && Number.isInteger(Number(activeItem.shot_id))) {
    const shotCacheKey = `${activeItem.video_id}:${activeItem.shot_id}:${activeItem.keyframe_id}`;
    let shotReq = state.shotContextCache.get(shotCacheKey);
    if (!shotReq) {
      const params = new URLSearchParams({
        keyframe_id: activeItem.keyframe_id,
        timestamp_ms: String(timestampMs)
      });
      const url = `/shot-context/${encodeURIComponent(activeItem.video_id)}/${encodeURIComponent(activeItem.shot_id)}?${params}`;
      shotReq = fetch(url).then(async response => {
        if (!response.ok) return null;
        return response.json();
      }).catch(() => null);
      state.shotContextCache.set(shotCacheKey, shotReq);
    }
    shotReq?.then(payload => {
      if (payload && Array.isArray(payload.frames) && payload.frames.length > 0) {
        state.activeShotContextFrames = payload.frames;
        if (els.expandShotContextBtn) els.expandShotContextBtn.disabled = false;
      }
    });
  }

  // Load all frames of the video into the bottom filmstrip!
  const frameCacheKey = `${activeItem.video_id}:all_frames`;
  let frameReq = state.shotContextCache.get(frameCacheKey);
  if (!frameReq) {
    const params = new URLSearchParams({
      timestamp_ms: String(timestampMs),
      count: '0'
    });
    const url = `/frame-context/${encodeURIComponent(activeItem.video_id)}?${params}`;
    frameReq = fetch(url).then(async response => {
      if (!response.ok) {
        const error = new Error(`frame context HTTP ${response.status}`);
        error.status = response.status;
        throw error;
      }
      return response.json();
    });
    state.shotContextCache.set(frameCacheKey, frameReq);
    frameReq.catch(() => state.shotContextCache.delete(frameCacheKey));
  }

  frameReq.then(payload => {
    const isStillActive = state.activeVideoItem
      && state.activeVideoItem.video_id === activeItem.video_id;
    if (!isStillActive || !Array.isArray(payload.frames) || payload.frames.length === 0) return;
    const mergedFrames = [...payload.frames];
    if (activeItem?.keyframe_id && !mergedFrames.some(frame => frame.keyframe_id === activeItem.keyframe_id)) {
      mergedFrames.push(activeItem);
    }
    mergedFrames.sort((a, b) => {
      const ta = Number.isFinite(a.timestamp_seconds) ? a.timestamp_seconds : (answerTimeMs(a) / 1000);
      const tb = Number.isFinite(b.timestamp_seconds) ? b.timestamp_seconds : (answerTimeMs(b) / 1000);
      return ta - tb;
    });
    state.activeFrameContextFrames = mergedFrames;
    renderVideoFrameItems(mergedFrames, activeItem);

    // Ensure active/candidate frame is centered in view
    centerActiveFrameInStrip(false);
    window.requestAnimationFrame(() => centerActiveFrameInStrip(false));
    window.setTimeout(() => centerActiveFrameInStrip(false), 80);
    window.setTimeout(() => centerActiveFrameInStrip(false), 200);
  }).catch(error => {
    // If frame-context fails or 503, fallback to shot-context or retry
    if (state.activeShotContextFrames && state.activeShotContextFrames.length > 0) {
      renderVideoFrameItems(state.activeShotContextFrames, activeItem);
    } else if (error.status === 503 && state.activeVideoItem?.keyframe_id === activeItem.keyframe_id) {
      window.setTimeout(() => renderVideoFrameStrip(activeItem), 750);
    }
  });
}

let lastActiveStripThumb = null;
let lastStripScrollTime = 0;
let stripTrailingScrollTimer = null;

function findActiveStripThumb(currentSeconds) {
  const lookup = state.stripThumbLookup;
  if (lookup && lookup.length > 0) {
    const targetTime = currentSeconds + 0.15;
    let low = 0;
    let high = lookup.length - 1;
    let result = 0;
    while (low <= high) {
      const mid = (low + high) >> 1;
      if (lookup[mid].seconds <= targetTime) {
        result = mid;
        low = mid + 1;
      } else {
        high = mid - 1;
      }
    }
    return lookup[result]?.el || null;
  }
  // Fallback to DOM children if lookup not populated
  const thumbs = els.videoFrameStrip?.children;
  if (!thumbs || thumbs.length === 0) return null;
  let active = thumbs[0];
  for (let i = 0; i < thumbs.length; i++) {
    const seconds = Number(thumbs[i].dataset.seconds);
    if (Number.isFinite(seconds)) {
      if (seconds <= currentSeconds + 0.15) {
        active = thumbs[i];
      } else {
        break;
      }
    }
  }
  return active;
}

function updateVideoFrameStripActive(autoScroll = false) {
  if (!els.videoFrameStrip) return;
  const current = Number.isFinite(els.player.currentTime) ? els.player.currentTime : 0;
  const active = findActiveStripThumb(current);
  if (!active) return;

  const thumbChanged = (active !== lastActiveStripThumb);
  if (thumbChanged) {
    if (lastActiveStripThumb && lastActiveStripThumb !== active) {
      lastActiveStripThumb.classList.remove('is-active');
    }
    active.classList.add('is-active');
    lastActiveStripThumb = active;
    updateVideoFrameText(active);

    if (autoScroll && !state.isScrubbingStrip) {
      const now = performance.now();
      const stripWidth = els.videoFrameStrip.clientWidth || 1000;
      const targetScrollLeft = active.offsetLeft - (stripWidth / 2) + (active.offsetWidth / 2);
      const drift = Math.abs(targetScrollLeft - els.videoFrameStrip.scrollLeft);

      // During active playback, only scroll if the active frame drifted noticeably (>90px)
      // or if paused/seeking. Throttling to >= 380ms eliminates dropped frames and UI thread stutter.
      if (els.player.paused || (now - lastStripScrollTime >= 380 && drift > 90)) {
        lastStripScrollTime = now;
        centerActiveFrameInStrip(active, true);
      } else if (!els.player.paused && drift > 140) {
        clearTimeout(stripTrailingScrollTimer);
        stripTrailingScrollTimer = setTimeout(() => {
          if (!state.isScrubbingStrip && lastActiveStripThumb) {
            lastStripScrollTime = performance.now();
            centerActiveFrameInStrip(lastActiveStripThumb, true);
          }
        }, 350);
      }
    }
  }
}

let scrubHudTimer = null;
function showScrubHud(text, icon = '⏩') {
  if (!els.videoScrubHud) return;
  els.videoScrubHud.innerHTML = `<span class="hud-icon">${icon}</span><span>${text}</span>`;
  els.videoScrubHud.hidden = false;
  els.videoScrubHud.classList.add('is-visible');
  if (scrubHudTimer) clearTimeout(scrubHudTimer);
  scrubHudTimer = setTimeout(() => {
    els.videoScrubHud.classList.remove('is-visible');
    setTimeout(() => {
      if (!els.videoScrubHud.classList.contains('is-visible')) {
        els.videoScrubHud.hidden = true;
      }
    }, 200);
  }, 750);
}

function getStripThumbAtClientX(clientX) {
  if (!els.videoFrameStrip) return null;
  const thumbs = Array.from(els.videoFrameStrip.querySelectorAll('.video-frame-thumb'));
  if (thumbs.length === 0) return null;

  for (const thumb of thumbs) {
    const rect = thumb.getBoundingClientRect();
    if (clientX >= rect.left && clientX <= rect.right) {
      return thumb;
    }
  }

  let nearest = thumbs[0];
  let minDist = Infinity;
  for (const thumb of thumbs) {
    const rect = thumb.getBoundingClientRect();
    const midX = rect.left + rect.width / 2;
    const dist = Math.abs(clientX - midX);
    if (dist < minDist) {
      minDist = dist;
      nearest = thumb;
    }
  }
  return nearest;
}

let stripDragStartX = 0;

function setupFilmstripScrubbing() {
  if (!els.videoFrameStrip) return;

  const handlePointerDown = (e) => {
    if (e.button !== 0 && e.pointerType === 'mouse') return;
    state.isScrubbingStrip = true;
    state.hasDraggedStrip = false;
    stripDragStartX = e.clientX;
    els.videoFrameStrip.classList.add('is-scrubbing');
    try {
      els.videoFrameStrip.setPointerCapture(e.pointerId);
    } catch (_) {}

    const thumb = getStripThumbAtClientX(e.clientX);
    if (thumb) {
      const seconds = Number(thumb.dataset.seconds);
      if (Number.isFinite(seconds)) {
        seekVideoToSeconds(seconds, false);
        updateVideoControls();
      }
    }
  };

  const handlePointerMove = (e) => {
    if (!state.isScrubbingStrip) return;
    if (Math.abs(e.clientX - stripDragStartX) > 4) {
      state.hasDraggedStrip = true;
    }

    const stripRect = els.videoFrameStrip.getBoundingClientRect();
    const edgeMargin = 45;
    if (e.clientX < stripRect.left + edgeMargin) {
      els.videoFrameStrip.scrollLeft -= 16;
    } else if (e.clientX > stripRect.right - edgeMargin) {
      els.videoFrameStrip.scrollLeft += 16;
    }

    if (state.stripRafId) return;
    state.stripRafId = requestAnimationFrame(() => {
      state.stripRafId = null;
      if (!state.isScrubbingStrip) return;
      const thumb = getStripThumbAtClientX(e.clientX);
      if (thumb) {
        const seconds = Number(thumb.dataset.seconds);
        if (Number.isFinite(seconds)) {
          seekVideoToSeconds(seconds, false);
          updateVideoControls();
        }
      }
    });
  };

  const handlePointerUp = (e) => {
    if (!state.isScrubbingStrip) return;
    state.isScrubbingStrip = false;
    els.videoFrameStrip.classList.remove('is-scrubbing');
    try {
      els.videoFrameStrip.releasePointerCapture(e.pointerId);
    } catch (_) {}

    if (state.stripRafId) {
      cancelAnimationFrame(state.stripRafId);
      state.stripRafId = null;
    }

    centerActiveFrameInStrip(true);
    setTimeout(() => {
      state.hasDraggedStrip = false;
    }, 50);
  };

  els.videoFrameStrip.addEventListener('pointerdown', handlePointerDown);
  els.videoFrameStrip.addEventListener('pointermove', handlePointerMove);
  els.videoFrameStrip.addEventListener('pointerup', handlePointerUp);
  els.videoFrameStrip.addEventListener('pointercancel', handlePointerUp);
}

function handleVideoScrubWheel(e) {
  if (!els.player) return;
  e.preventDefault();

  const duration = Number.isFinite(els.player.duration) ? els.player.duration : 0;
  if (duration <= 0 && (!els.videoFrameStrip || els.videoFrameStrip.children.length === 0)) return;

  // Lướt lên (deltaY < 0): Tua tiến về phía trước
  // Lướt xuống (deltaY > 0): Tua lùi về phía sau
  const isForward = e.deltaY < 0;

  const absDelta = Math.abs(e.deltaY);
  let step = 0.08;
  if (absDelta > 150) {
    step = 1.0;
  } else if (absDelta > 60) {
    step = 0.4;
  } else if (absDelta > 25) {
    step = 0.15;
  } else {
    step = 0.05;
  }

  if (e.shiftKey) step *= 4;

  const current = Number.isFinite(els.player.currentTime) ? els.player.currentTime : 0;
  const target = Math.max(0, Math.min(duration > 0 ? duration - 0.05 : current + step, current + (isForward ? step : -step)));

  seekVideoToSeconds(target, false);
  updateVideoControls();
  centerActiveFrameInStrip(false);

  const icon = isForward ? '⏩' : '⏪';
  const sign = isForward ? '+' : '-';
  const activeBtn = els.videoFrameStrip?.querySelector('.video-frame-thumb.is-active');
  const frameInfo = activeBtn?.dataset.frameId ? ` · Frame ${activeBtn.dataset.frameId}` : '';
  showScrubHud(`${sign}${step.toFixed(2)}s (${formatVideoTime(target)})${frameInfo}`, icon);
}

let expandBufferHandler = null;

function destroyActiveHls() {
  if (expandBufferHandler) {
    els.player.removeEventListener('timeupdate', expandBufferHandler);
    els.player.removeEventListener('seeking', expandBufferHandler);
    expandBufferHandler = null;
  }
  if (!activeHls) return;
  activeHls.destroy();
  activeHls = null;
}

function loadVideoSource(videoId, startSeconds = 0) {
  const hlsUrl = `/hls/${encodeURIComponent(videoId)}/playlist.m3u8`;
  const mp4Url = `/videos/${encodeURIComponent(videoId)}.mp4`;
  destroyActiveHls();
  els.player.removeAttribute('src');
  showError('');

  const fallbackToMp4 = () => {
    destroyActiveHls();
    els.player.src = mp4Url;
    els.player.load();
  };

  if (els.player.canPlayType('application/vnd.apple.mpegurl')) {
    els.player.src = hlsUrl;
    els.player.load();
    return;
  }

  if (window.Hls && window.Hls.isSupported()) {
    const targetStart = Math.max(0, startSeconds);
    let isBufferExpanded = false;

    // Khởi tạo micro-buffering ~3 giây quanh frame mục tiêu (tiết kiệm băng thông, zero lag)
    activeHls = new window.Hls({
      startPosition: Math.max(0, targetStart - 1.0),
      maxBufferLength: 3,             // Chỉ buffer 3 giây phía trước
      maxMaxBufferLength: 5,          // Ngưỡng tối đa ban đầu 5 giây
      backBufferLength: 3,            // Giữ lại 3 giây phía sau
      maxBufferSize: 5 * 1024 * 1024, // Bộ đệm ban đầu tối đa 5MB
      enableWorker: true,
      lowLatencyMode: false,
    });

    const initialWindowStart = Math.max(0, targetStart - 3.0);
    const initialWindowEnd = targetStart + 3.0;

    // Khi người dùng tua ra ngoài vùng 3s hoặc xem tiếp vượt qua 3s, tự động mở rộng buffer để stream mượt mà
    expandBufferHandler = () => {
      if (isBufferExpanded || !activeHls) return;
      const cur = Number(els.player.currentTime) || 0;
      if (cur < initialWindowStart || cur > initialWindowEnd) {
        isBufferExpanded = true;
        activeHls.config.maxBufferLength = 10;
        activeHls.config.maxMaxBufferLength = 20;
        activeHls.config.backBufferLength = 10;
        activeHls.config.maxBufferSize = 20 * 1024 * 1024;
      }
    };

    els.player.addEventListener('timeupdate', expandBufferHandler);
    els.player.addEventListener('seeking', expandBufferHandler);

    activeHls.on(window.Hls.Events.ERROR, function(event, data) {
      if (data.fatal) {
        console.warn('[HLS] Lỗi đường truyền HLS, tự động chuyển sang phát trực tiếp MP4:', data);
        fallbackToMp4();
      }
    });

    activeHls.loadSource(hlsUrl);
    activeHls.attachMedia(els.player);
    return;
  }

  fallbackToMp4();
}

function openResult(item) {
  const startSeconds = answerTimeMs(item) / 1000.0;
  let hasPlayed = false;
  state.activeVideoItem = item;
  state.isInitialVideoLoad = true;
  els.modalTitle.textContent = item.video_id;
  els.videoModal.hidden = false;
  renderActiveQuery();
  els.player.pause();
  els.player.poster = `/thumbnail/${item.keyframe_id}`;
  els.player.preload = 'metadata';
  els.player.autoplay = true;
  setVideoRate(els.player.playbackRate || 1);
  renderTaskControls();
  renderVideoFrameStrip(item);
  renderTrakeTray();
  refreshIcons(els.videoModal);
  updateVideoControls();
  setVideoFrameTextVisible(true);
  const playVideo = () => {
    state.isInitialVideoLoad = false;
    if (hasPlayed) return;
    hasPlayed = true;
    els.player.play().catch(() => {});
  };
  els.player.addEventListener('loadedmetadata', function seekOnce() {
    els.player.removeEventListener('loadedmetadata', seekOnce);
    const target = Math.min(startSeconds, Number.isFinite(els.player.duration) ? Math.max(0, els.player.duration - 0.1) : startSeconds);
    if (target <= 0) {
      playVideo();
      return;
    }
    els.player.currentTime = target;
    window.setTimeout(playVideo, 600);
  });
  els.player.addEventListener('seeked', function playOnce() {
    els.player.removeEventListener('seeked', playOnce);
    state.isInitialVideoLoad = false;
    updateVideoControls();
    centerActiveFrameInStrip(false);
    playVideo();
  });
  loadVideoSource(item.video_id, startSeconds);
}

function closeVideo() {
  state.isInitialVideoLoad = false;
  lastPausedState = null;
  lastEffectiveVolume = null;
  lastActiveStripThumb = null;
  setVideoFrameTextVisible(false);
  els.player.pause();
  closeVideoControlPopovers();
  destroyActiveHls();
  els.player.removeAttribute('src');
  els.player.removeAttribute('poster');
  els.player.load();
  if (els.videoFrameStrip) els.videoFrameStrip.innerHTML = '';
  closeShotOverview();
  closeFrameOverview();
  state.activeShotContextFrames = [];
  els.expandShotContextBtn.disabled = true;
  state.activeVideoItem = null;
  updateVideoControls();
  els.videoModal.hidden = true;
}

function fpsForVideo(videoId) {
  const override = Number(state.videoFps.overrides?.[videoId]);
  const fallback = Number(state.videoFps.default_fps);
  return Number.isFinite(override) && override > 0 ? override : fallback;
}

function captureDisplayedFrame() {
  const item = state.activeVideoItem;
  if (!state.memberName) {
    showError('Nhập tên gọi trước khi thêm frame vào khay.');
    openDresModal();
    return;
  }
  if (!item || els.player.readyState < HTMLMediaElement.HAVE_CURRENT_DATA || !els.player.videoWidth) {
    showError('Video chưa sẵn sàng để lấy frame.');
    return;
  }
  els.player.pause();
  const mediaTime = Math.max(0, Number(els.player.currentTime) || 0);
  const fps = fpsForVideo(item.video_id);
  if (!Number.isFinite(fps) || fps <= 0) {
    showError(`Không tìm thấy FPS của video ${item.video_id}.`);
    return;
  }
  const canvas = document.createElement('canvas');
  canvas.width = els.player.videoWidth;
  canvas.height = els.player.videoHeight;
  const context = canvas.getContext('2d');
  if (!context) {
    showError('Trình duyệt không tạo được canvas để lấy frame.');
    return;
  }
  context.drawImage(els.player, 0, 0, canvas.width, canvas.height);
  canvas.toBlob(async blob => {
    if (!blob) {
      showError('Không thêm được frame đang hiển thị vào khay.');
      return;
    }
    const frameId = Math.max(0, Math.floor(mediaTime * fps + 1e-6));
    const existsInTeamTray = state.teamVotes.some(vote =>
      vote.client_id === state.clientId
      && vote.item?.video_id === item.video_id
      && Number(vote.item?.frame_id) === frameId
    );
    const existsInMyTrakeTray = (state.trakeUsers?.[state.clientId]?.frames || []).some(frame =>
      frame.item?.video_id === item.video_id
      && Number(frame.item?.frame_id) === frameId
    );
    const targets = [];
    if (!existsInTeamTray) targets.push('team');
    if (!existsInMyTrakeTray) targets.push('trake_user');
    if (targets.length === 0) {
      showError('Frame này đã có trong cả hai khay.');
      return;
    }
    try {
      for (const target of targets) {
        const params = new URLSearchParams({
          client_id: state.clientId,
          name: state.memberName,
          video_id: item.video_id,
          shot_id: item.shot_id ?? '',
          frame_id: String(frameId),
          timestamp_ms: String(Math.round(mediaTime * 1000)),
          fps: String(fps),
          target,
          event: String(state.myTrakeEvent || 1)
        });
        const resp = await fetch(`/team/capture?${params}`, {
          method: 'POST',
          headers: {'Content-Type': blob.type || 'image/jpeg'},
          body: blob
        });
        const teamState = await resp.json();
        if (!resp.ok) throw new Error(teamState.detail || 'Không thêm được frame vào khay.');
        applyTeamState(teamState);
      }
      showError('');
    } catch (error) {
      showError(error.message || String(error));
    }
  }, 'image/jpeg', 0.9);
}

function getDisplayedVideoFrameItem() {
  const item = state.activeVideoItem;
  if (!item) {
    showError('Chưa mở video để lấy frame.');
    return null;
  }
  if (els.player.readyState < HTMLMediaElement.HAVE_METADATA) {
    showError('Video chưa sẵn sàng để lấy frame hiện tại.');
    return null;
  }
  els.player.pause();
  const mediaTime = Math.max(0, Number(els.player.currentTime) || 0);
  const fps = fpsForVideo(item.video_id);
  return {
    ...item,
    timestamp_ms: Math.round(mediaTime * 1000),
    timestamp_seconds: mediaTime,
    frame_id: Number.isFinite(fps) && fps > 0
      ? Math.max(0, Math.floor(mediaTime * fps + 1e-6))
      : item.frame_id
  };
}

function isMyVote(vote) {
  if (!vote) return false;
  const myName = (state.memberName || '').trim().toLowerCase();
  const vName = (vote.name || '').trim().toLowerCase();
  const vKey = (vote.user_key || '').trim().toLowerCase();
  if (myName && (vName === myName || vKey === myName)) return true;
  if (state.clientId && vote.client_id === state.clientId) return true;
  return false;
}

function keyframeTrayId(item) {
  const explicitFrameId = Number(item.frame_id ?? item.frame_idx);
  if (Number.isInteger(explicitFrameId) && explicitFrameId >= 0) return explicitFrameId;
  const fps = fpsForVideo(item.video_id);
  return Math.max(0, Math.floor((answerTimeMs(item) / 1000) * fps + 1e-6));
}

function isKeyframeInBothTrays(item) {
  const targetFrameId = keyframeTrayId(item);
  const existsInTeamTray = state.teamVotes.some(vote =>
    vote.client_id === state.clientId
    && vote.item?.video_id === item.video_id
    && (vote.item?.keyframe_id === item.keyframe_id || Number(vote.item?.frame_id) === targetFrameId)
  );
  const existsInMyTray = (state.trakeUsers?.[state.clientId]?.frames || []).some(frame =>
    frame.item?.video_id === item.video_id
    && (frame.item?.keyframe_id === item.keyframe_id || Number(frame.item?.frame_id) === targetFrameId)
  );
  return existsInTeamTray && existsInMyTray;
}

async function addKeyframeToTray(item) {
  if (!item?.video_id || !item?.keyframe_id) return false;
  const fps = fpsForVideo(item.video_id);
  if (!Number.isFinite(fps) || fps <= 0) {
    showError(`Không tìm thấy FPS của video ${item.video_id}.`);
    return false;
  }
  const targetFrameId = keyframeTrayId(item);
  const timestampMs = answerTimeMs(item);
  const sharedItem = {
    ...item,
    video_id: item.video_id,
    keyframe_id: item.keyframe_id,
    shot_id: item.shot_id,
    frame_id: targetFrameId,
    timestamp_ms: timestampMs,
    timestamp_seconds: timestampMs / 1000,
    fps
  };
  return addFrameToBothTrays(sharedItem);
}

function openShotOverview() {
  const frames = state.activeShotContextFrames;
  const activeItem = state.activeVideoItem;
  if (!activeItem || frames.length === 0) return;
  els.shotOverviewTitle.textContent = `${activeItem.video_id} · ${frames.length} shot lân cận`;
  els.shotOverviewGrid.innerHTML = frames.map((frame, index) => {
    return `
    <article class="shot-overview-card ${frame.is_candidate ? 'is-current' : ''}" data-shot-index="${index}" title="Bấm để phát video tại shot ${escapeHtml(frame.shot_id)}">
      <img src="/thumbnail/${encodeURIComponent(frame.keyframe_id)}" alt="${escapeHtml(frame.video_id)} shot ${escapeHtml(frame.shot_id)}" loading="lazy" />
      <div class="shot-overview-caption">
        <strong>Shot ${escapeHtml(frame.shot_id)}</strong>
        <span>${formatVideoTime(answerTimeMs(frame) / 1000)}</span>
      </div>
      ${frame.is_candidate ? '<span class="current-frame-label">Frame hiện tại</span>' : ''}
    </article>`;
  }).join('');
  els.shotOverviewGrid.querySelectorAll('.shot-overview-card').forEach(card => {
    const frame = frames[Number(card.dataset.shotIndex)];
    card.addEventListener('click', () => {
      const seconds = answerTimeMs(frame) / 1000.0;
      seekVideoToSeconds(seconds, false);
      closeShotOverview();
    });
    card.querySelector('img')?.addEventListener('error', event => {
      event.currentTarget.closest('.shot-overview-card')?.classList.add('thumb-error');
    });
  });
  refreshIcons(els.shotOverviewGrid);
  els.shotOverviewModal.hidden = false;
  window.requestAnimationFrame(() => {
    els.shotOverviewGrid.querySelector('.shot-overview-card.is-current')?.scrollIntoView({block: 'center', inline: 'center'});
  });
}

function closeShotOverview() {
  els.shotOverviewModal.hidden = true;
  els.shotOverviewGrid.innerHTML = '';
}

async function openFrameOverview() {
  const activeItem = state.activeVideoItem;
  const fps = activeItem ? fpsForVideo(activeItem.video_id) : 0;
  if (!activeItem || !Number.isFinite(fps) || fps <= 0) {
    showError('Không xác định được FPS của video đang mở.');
    return;
  }
  const timestampMs = Math.max(0, Math.round((Number(els.player.currentTime) || 0) * 1000));
  els.expandFrameContextBtn.disabled = true;
  els.frameOverviewTitle.textContent = `${activeItem.video_id} · đang tải 48 frame lân cận`;
  els.frameOverviewGrid.classList.remove('is-video-gallery');
  els.frameOverviewGrid.innerHTML = '<div class="frame-overview-loading">Đang trích xuất frame…</div>';
  els.frameOverviewModal.hidden = false;
  try {
    const params = new URLSearchParams({timestamp_ms: String(timestampMs), count: '49'});
    const response = await fetch(`/frame-context/${encodeURIComponent(activeItem.video_id)}?${params}`);
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || 'Không tải được frame lân cận.');
    state.frameOverviewFrames = payload.frames || [];
    els.frameOverviewTitle.textContent = `${activeItem.video_id} · ${state.frameOverviewFrames.length} frame lân cận`;
    els.frameOverviewGrid.innerHTML = state.frameOverviewFrames.map((frame, index) => {
      const feedback = submissionFeedbackFor(frame);
      return `
      <article class="shot-overview-card frame-overview-card ${frame.is_current ? 'is-current' : ''}" data-frame-index="${index}">
        <img src="/thumbnail/${encodeURIComponent(frame.keyframe_id)}" alt="${escapeHtml(frame.video_id)} frame ${frame.frame_id}" loading="lazy" />
        <div class="shot-overview-caption">
          <strong>Frame ${frame.frame_id}</strong>
          <span>${formatVideoTime(frame.timestamp_seconds)}</span>
        </div>
        <div class="shot-overview-actions">
          <button class="frame-hover-action" type="button" data-frame-action="add" title="Thêm vào khay" aria-label="Thêm frame ${frame.frame_id} vào khay">${addToTrayIcon()}</button>
          <button class="frame-hover-action" type="button" data-frame-action="zoom" title="Phóng to và xem thông tin" aria-label="Phóng to frame ${frame.frame_id}">${zoomIcon()}</button>
          <button class="frame-hover-action result-overlay-submit" type="button" data-frame-action="submit" title="Submit frame này" aria-label="Submit frame này">${submitIcon()}</button>
        </div>
        ${frame.is_current ? '<span class="current-frame-label">Frame hiện tại</span>' : ''}
        ${submissionFeedbackMarkup(feedback)}
      </article>`;
    }).join('');
    els.frameOverviewGrid.querySelectorAll('.frame-overview-card').forEach(card => {
      const frame = state.frameOverviewFrames[Number(card.dataset.frameIndex)];
      card.addEventListener('click', () => {
        const seconds = Number.isFinite(frame.timestamp_seconds) ? frame.timestamp_seconds : (answerTimeMs(frame) / 1000.0);
        seekVideoToSeconds(seconds, false);
        closeFrameOverview();
      });
      card.querySelector('[data-frame-action="add"]').addEventListener('click', async event => {
        event.stopPropagation();
        if (await addKeyframeToTray(frame)) event.currentTarget.classList.add('is-added');
      });
      card.querySelector('[data-frame-action="zoom"]').addEventListener('click', event => {
        event.stopPropagation();
        openFrameImage(frame);
      });
      card.querySelector('[data-frame-action="submit"]').addEventListener('click', async event => {
        event.stopPropagation();
        await submit(frame);
      });
    });
    refreshIcons(els.frameOverviewGrid);
    window.requestAnimationFrame(() => els.frameOverviewGrid.querySelector('.is-current')?.scrollIntoView({block: 'center', inline: 'center'}));
  } catch (error) {
    els.frameOverviewGrid.innerHTML = `<div class="frame-overview-loading is-error">${escapeHtml(error.message || String(error))}</div>`;
  } finally {
    els.expandFrameContextBtn.disabled = false;
  }
}

async function openVideoFrameGallery(item) {
  if (!item?.video_id) return;
  const timestampMs = Math.max(0, Math.round(answerTimeMs(item) || 0));
  els.frameOverviewTitle.textContent = `${item.video_id} · đang tải danh sách frame`;
  els.frameOverviewGrid.classList.add('is-video-gallery');
  els.frameOverviewGrid.innerHTML = '<div class="frame-overview-loading">Đang tải frame của toàn bộ video…</div>';
  els.frameOverviewModal.hidden = false;
  try {
    const params = new URLSearchParams({timestamp_ms: String(timestampMs), count: '0'});
    const response = await fetch(`/frame-context/${encodeURIComponent(item.video_id)}?${params}`);
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || 'Không tải được frame của video.');
    const allFrames = Array.isArray(payload.frames) ? payload.frames : [];
    state.frameOverviewFrames = allFrames;
    let originIndex = allFrames.findIndex(frame => (
      item.keyframe_id && String(frame.keyframe_id) === String(item.keyframe_id)
    ));
    if (originIndex < 0 && item.frame_id !== undefined && item.frame_id !== null) {
      originIndex = allFrames.findIndex(frame => String(frame.frame_id) === String(item.frame_id));
    }
    if (originIndex < 0 && allFrames.length) {
      originIndex = allFrames.reduce((nearestIndex, frame, index) => {
        const frameTimeMs = Number.isFinite(Number(frame.timestamp_ms))
          ? Number(frame.timestamp_ms)
          : answerTimeMs(frame);
        const nearestTimeMs = Number.isFinite(Number(allFrames[nearestIndex]?.timestamp_ms))
          ? Number(allFrames[nearestIndex].timestamp_ms)
          : answerTimeMs(allFrames[nearestIndex]);
        return Math.abs(frameTimeMs - timestampMs) < Math.abs(nearestTimeMs - timestampMs)
          ? index
          : nearestIndex;
      }, 0);
    }
    els.frameOverviewTitle.textContent = `${item.video_id} · ${state.frameOverviewFrames.length} frame`;
    els.frameOverviewGrid.innerHTML = state.frameOverviewFrames.map((frame, index) => {
      const seconds = Number.isFinite(Number(frame.timestamp_seconds))
        ? Number(frame.timestamp_seconds)
        : answerTimeMs(frame) / 1000;
      return `
        <article class="shot-overview-card frame-overview-card video-frame-gallery-card ${index === originIndex ? 'is-origin' : ''}" data-frame-index="${index}" title="Bấm để phát video tại ${formatVideoTime(seconds)} (Frame ${escapeHtml(frame.frame_id ?? frame.keyframe_id)})">
          <img src="/thumbnail/${encodeURIComponent(frame.keyframe_id)}" alt="${escapeHtml(frame.video_id)} tại ${formatVideoTime(seconds)}" loading="lazy" />
          <div class="shot-overview-caption video-frame-gallery-caption">
            <strong>${formatVideoTime(seconds)}</strong>
            <span>Frame ${escapeHtml(frame.frame_id ?? frame.keyframe_id)}</span>
          </div>
          ${index === originIndex ? '<span class="current-frame-label origin-frame-label">Frame gốc</span>' : ''}
        </article>`;
    }).join('') || '<div class="frame-overview-loading">Video này chưa có frame metadata.</div>';
    els.frameOverviewGrid.querySelectorAll('.video-frame-gallery-card').forEach(card => {
      const frame = state.frameOverviewFrames[Number(card.dataset.frameIndex)];
      if (!frame) return;
      card.addEventListener('click', () => {
        const seconds = Number.isFinite(Number(frame.timestamp_seconds))
          ? Number(frame.timestamp_seconds)
          : (Number.isFinite(Number(frame.timestamp_ms)) ? Number(frame.timestamp_ms) / 1000 : answerTimeMs(frame) / 1000);
        closeFrameOverview();
        if (state.activeVideoItem && state.activeVideoItem.video_id === frame.video_id && !els.videoModal.hidden) {
          seekVideoToSeconds(seconds, true);
          centerActiveFrameInStrip(true);
        } else {
          openResult(frame);
        }
      });
      card.addEventListener('mouseenter', () => { state.hoveredCardItem = frame; });
      card.addEventListener('mouseleave', () => { if (state.hoveredCardItem === frame) state.hoveredCardItem = null; });
      card.querySelector('img')?.addEventListener('error', event => {
        event.currentTarget.closest('.video-frame-gallery-card')?.classList.add('thumb-error');
      });
    });
    refreshIcons(els.frameOverviewGrid);
    window.requestAnimationFrame(() => {
      const originCard = els.frameOverviewGrid.querySelector('.video-frame-gallery-card.is-origin');
      if (!originCard) return;
      const gridRect = els.frameOverviewGrid.getBoundingClientRect();
      const cardRect = originCard.getBoundingClientRect();
      const centeredTop = els.frameOverviewGrid.scrollTop
        + (cardRect.top - gridRect.top)
        - ((els.frameOverviewGrid.clientHeight - cardRect.height) / 2);
      els.frameOverviewGrid.scrollTo({top: Math.max(0, centeredTop), behavior: 'auto'});
    });
  } catch (error) {
    els.frameOverviewGrid.innerHTML = `<div class="frame-overview-loading is-error">${escapeHtml(error.message || String(error))}</div>`;
  }
}

function closeFrameOverview() {
  els.frameOverviewModal.hidden = true;
  els.frameOverviewGrid.classList.remove('is-video-gallery');
  els.frameOverviewGrid.innerHTML = '';
  state.frameOverviewFrames = [];
}

function scrollFrameOverview(direction) {
  const firstCard = els.frameOverviewGrid.querySelector('.video-frame-gallery-card');
  const rowGap = Number.parseFloat(getComputedStyle(els.frameOverviewGrid).rowGap) || 0;
  const rowHeight = firstCard
    ? firstCard.getBoundingClientRect().height + rowGap
    : els.frameOverviewGrid.clientHeight * 0.75;
  els.frameOverviewGrid.scrollBy({top: direction * rowHeight, behavior: 'smooth'});
}

function setImageAddTrayState(isAdded) {
  if (!els.imageAddTrayBtn) return;
  els.imageAddTrayBtn.disabled = isAdded;
  els.imageAddTrayBtn.innerHTML = `${addToTrayIcon()}${isAdded ? 'Đã có trong khay' : 'Thêm vào khay'}`;
  refreshIcons(els.imageAddTrayBtn);
}

function keyframeInfoHtml(item, options = {}) {
  const stage = options.stage ?? item.stage;
  const rank = options.rank ?? item.rank;
  const score = Number(item.score);
  const details = [];
  if (stage !== null && stage !== undefined) details.push(`<span><strong>Giai đoạn</strong> ${escapeHtml(stage)}</span>`);
  if (rank !== null && rank !== undefined) details.push(`<span><strong>Hạng</strong> ${escapeHtml(rank)}</span>`);
  details.push(
    `<span><strong>Video</strong> ${escapeHtml(item.video_id)}</span>`,
    `<span><strong>Shot</strong> ${escapeHtml(item.shot_id)}</span>`,
    `<span><strong>Thời điểm</strong> ${formatVideoTime(answerTimeMs(item) / 1000)}</span>`,
    `<span class="keyframe-info-id"><strong>Keyframe</strong> ${escapeHtml(item.keyframe_id)}</span>`
  );
  if (item.score !== null && item.score !== undefined && Number.isFinite(score)) {
    details.push(`<span><strong>Điểm</strong> ${score.toFixed(4)}</span>`);
  }
  if (Array.isArray(item.match_source) && item.match_source.length > 0) {
    details.push(`<span class="keyframe-info-wide"><strong>Nguồn</strong> ${escapeHtml(item.match_source.join(' + '))}</span>`);
  }
  return details.join('');
}

const frameTextCache = new Map();
let videoTextRequestVersion = 0;
let videoAsrReturnTimer = 0;

async function fetchFrameText(keyframeId) {
  if (!keyframeId) return null;
  const cached = frameTextCache.get(keyframeId);
  if (cached) return cached;
  try {
    const res = await fetch(`/frame-text/${encodeURIComponent(keyframeId)}`);
    if (!res.ok) return null;
    const data = await res.json();
    frameTextCache.set(keyframeId, data);
    return data;
  } catch (err) {
    console.warn('Không lấy được frame-text:', err);
    return null;
  }
}

function renderFrameTextDetails(container, data, item, isLoading = false, options = {}) {
  if (!container) return;
  const showOcr = options.showOcr !== false;
  const showAsr = options.showAsr !== false;
  const ocrText = (data?.ocr_text ?? data?.ocr?.text ?? item?.ocr_text ?? '').trim();
  const asrText = (data?.asr_text ?? data?.asr?.text ?? item?.asr_text ?? '').trim();
  const asrStart = data && Object.hasOwn(data, 'asr_start_ms') ? data.asr_start_ms : item?.asr_start_ms;
  const asrEnd = data && Object.hasOwn(data, 'asr_end_ms') ? data.asr_end_ms : item?.asr_end_ms;
  const hasAsrTime = asrStart !== null && asrStart !== undefined && asrEnd !== null && asrEnd !== undefined;
  const asrTimeStr = hasAsrTime ? `[${formatVideoTime(Number(asrStart) / 1000)} – ${formatVideoTime(Number(asrEnd) / 1000)}]` : '';

  const ocrEmptyText = isLoading ? 'Đang tải dữ liệu OCR...' : 'Không phát hiện chữ trong frame này';
  const asrEmptyText = isLoading ? 'Đang tải dữ liệu ASR...' : 'Không có lời thoại tại đoạn này';

  const ocrHtml = `
    <div class="frame-text-card ocr-card">
      <div class="frame-text-card-head">
        <div class="frame-text-badge-wrap">
          <span class="frame-text-badge ocr-badge"><i data-lucide="scan-text"></i> OCR TEXT</span>
        </div>
        ${ocrText ? `<button class="text-copy-btn" type="button" data-copy-text="${escapeHtml(ocrText)}"><i data-lucide="copy"></i> Copy</button>` : ''}
      </div>
      <div class="frame-text-content ${ocrText ? '' : 'frame-text-empty'}">
        ${ocrText ? escapeHtml(ocrText) : ocrEmptyText}
      </div>
    </div>
  `;

  const asrHtml = `
    <div class="frame-text-card asr-card">
      <div class="frame-text-card-head">
        <div class="frame-text-badge-wrap">
          <span class="frame-text-badge asr-badge"><i data-lucide="mic"></i> ASR LỜI THOẠI</span>
          ${asrTimeStr ? `<span class="frame-text-time">${escapeHtml(asrTimeStr)}</span>` : ''}
        </div>
        ${asrText ? `<button class="text-copy-btn" type="button" data-copy-text="${escapeHtml(asrText)}"><i data-lucide="copy"></i> Copy</button>` : ''}
      </div>
      <div class="frame-text-content ${asrText ? '' : 'frame-text-empty'}">
        ${asrText ? escapeHtml(asrText) : asrEmptyText}
      </div>
    </div>
  `;

  container.innerHTML = `${showOcr ? ocrHtml : ''}${showAsr ? asrHtml : ''}`;
  container.querySelectorAll('.text-copy-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const text = btn.getAttribute('data-copy-text');
      if (text) {
        navigator.clipboard.writeText(text).then(() => {
          const originalHtml = btn.innerHTML;
          btn.classList.add('copied');
          btn.innerHTML = '<i data-lucide="check"></i> Đã chép!';
          refreshIcons(btn);
          setTimeout(() => {
            btn.classList.remove('copied');
            btn.innerHTML = originalHtml;
            refreshIcons(btn);
          }, 1500);
        }).catch(() => {});
      }
    });
  });
  refreshIcons(container);
}

function videoFrameItemFromThumb(thumb) {
  if (!thumb || !state.activeVideoItem) return null;
  const keyframeId = thumb.dataset.keyframeId || '';
  const candidates = [
    ...state.activeFrameContextFrames,
    ...state.activeShotContextFrames,
    ...uniqueVideoFrames(state.activeVideoItem.video_id, state.activeVideoItem)
  ];
  const match = candidates.find(frame => frame?.keyframe_id === keyframeId);
  if (match) return match;
  const seconds = Number(thumb.dataset.seconds) || 0;
  return {
    ...state.activeVideoItem,
    keyframe_id: keyframeId || state.activeVideoItem.keyframe_id,
    frame_id: thumb.dataset.frameId || state.activeVideoItem.frame_id,
    timestamp_seconds: seconds,
    timestamp_ms: Math.round(seconds * 1000)
  };
}

function updateVideoAsrFrameLabel(item) {
  if (!item || !els.videoFrameTextLabel) return;
  const currentSeconds = Math.max(0, Number(els.player.currentTime) || 0);
  const fps = fpsForVideo(state.activeVideoItem?.video_id || item.video_id);
  const displayedFrameId = Number.isFinite(fps) && fps > 0
    ? Math.max(0, Math.floor(currentSeconds * fps + 1e-6))
    : item.frame_id;
  els.videoFrameTextLabel.textContent = `Frame ${displayedFrameId} · ${formatVideoTime(currentSeconds)}`;
}

function centerCurrentVideoAsr(behavior = 'auto') {
  if (!els.videoFrameTextDetails) return;
  const activeSegment = els.videoFrameTextDetails.querySelector('.video-asr-segment.is-current');
  if (!activeSegment) return;
  const container = els.videoFrameTextDetails;
  const targetTop = activeSegment.offsetTop - (container.clientHeight / 2) + (activeSegment.offsetHeight / 2);
  container.scrollTo({
    top: Math.max(0, targetTop),
    behavior: (behavior === 'smooth' && els.player.paused) ? 'smooth' : 'auto'
  });
}

function scheduleVideoAsrReturn() {
  window.clearTimeout(videoAsrReturnTimer);
  videoAsrReturnTimer = window.setTimeout(() => {
    if (state.showVideoFrameText) centerCurrentVideoAsr('smooth');
  }, 1200);
}

function updateVideoAsrHighlight(item) {
  if (!state.showVideoFrameText || !els.videoFrameTextDetails) return;
  updateVideoAsrFrameLabel(item);
  const currentMs = Math.round(Math.max(0, Number(els.player.currentTime) || 0) * 1000);
  let activeEntry = null;
  for (let i = 0; i < state.activeVideoAsrEntries.length; i++) {
    const entry = state.activeVideoAsrEntries[i];
    if (currentMs >= entry.startMs && currentMs <= entry.endMs) {
      if (!activeEntry || (entry.endMs - entry.startMs) < (activeEntry.endMs - activeEntry.startMs)) {
        activeEntry = entry;
      }
    }
  }
  const highlightKey = activeEntry?.key || '';
  if (highlightKey === state.activeVideoAsrHighlightKey) return;

  state.activeVideoAsrHighlightKey = highlightKey;
  const prevActive = els.videoFrameTextDetails.querySelector('.video-asr-segment.is-current');
  if (prevActive) prevActive.classList.remove('is-current');
  if (highlightKey) {
    const nextActive = els.videoFrameTextDetails.querySelector(`.video-asr-segment[data-asr-key="${CSS.escape(highlightKey)}"]`);
    if (nextActive) nextActive.classList.add('is-current');
    centerCurrentVideoAsr(els.player.paused ? 'smooth' : 'auto');
  }
}

function renderVideoAsrTranscript(item, isLoading = false) {
  if (!item || !els.videoFrameTextDetails) return;
  updateVideoAsrFrameLabel(item);

  if (isLoading && state.activeVideoAsrEntries.length === 0) {
    els.videoFrameTextDetails.innerHTML = '<div class="video-asr-empty">Đang tải toàn bộ lời thoại của video...</div>';
    return;
  }

  if (state.activeVideoAsrEntries.length === 0) {
    els.videoFrameTextDetails.innerHTML = '<div class="video-asr-empty">Video này không có lời thoại ASR.</div>';
    return;
  }

  els.videoFrameTextDetails.innerHTML = `
    <div class="video-asr-transcript" aria-label="Toàn bộ lời thoại ASR của video">
      ${state.activeVideoAsrEntries.map(entry => `
        <button class="video-asr-segment" type="button" data-asr-key="${escapeHtml(entry.key)}" data-asr-start="${entry.startMs}" title="Phát từ ${formatVideoTime(entry.startMs / 1000)}">
          <span class="asr-time">${formatVideoTime(entry.startMs / 1000)}</span>
          <span class="asr-text">${escapeHtml(entry.text)}</span>
        </button>`).join('')}
    </div>`;
  els.videoFrameTextDetails.querySelectorAll('.video-asr-segment').forEach(segment => {
    segment.addEventListener('click', event => {
      event.stopPropagation();
      seekVideoToSeconds(Number(segment.dataset.asrStart) / 1000, true);
    });
  });
  const transcript = els.videoFrameTextDetails.querySelector('.video-asr-transcript');
  transcript?.addEventListener('scroll', scheduleVideoAsrReturn, {passive: true});
  transcript?.addEventListener('wheel', scheduleVideoAsrReturn, {passive: true});
  transcript?.addEventListener('pointerup', scheduleVideoAsrReturn);
  transcript?.addEventListener('touchend', scheduleVideoAsrReturn, {passive: true});
  updateVideoAsrHighlight(item);
}

async function loadVideoAsrContext(item, force = false) {
  const currentContext = state.activeVideoAsrContext;
  if (!force && currentContext?.videoId === item.video_id) {
    updateVideoAsrHighlight(item);
    return;
  }

  const requestVersion = ++videoTextRequestVersion;
  renderVideoAsrTranscript(item, true);
  const response = await fetch(`/video-asr/${encodeURIComponent(item.video_id)}`);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || `HTTP ${response.status}`);
  if (requestVersion !== videoTextRequestVersion || !state.showVideoFrameText) return;

  state.activeVideoAsrEntries = (Array.isArray(payload.segments) ? payload.segments : [])
    .map((segment, index) => {
      const text = String(segment.text || segment.text_raw || '').trim();
      const startMs = Number(segment.startMs ?? segment.start_ms ?? (segment.start !== undefined ? segment.start * 1000 : NaN));
      const endMs = Number(segment.endMs ?? segment.end_ms ?? (segment.end !== undefined ? segment.end * 1000 : startMs + 2000));
      return {
        key: segment.key || `${item.video_id}_${segment.segment_id ?? index}_${startMs}`,
        text,
        startMs: Number.isFinite(startMs) ? startMs : 0,
        endMs: Number.isFinite(endMs) ? endMs : 0
      };
    })
    .filter(entry => entry.text.length > 0)
    .sort((left, right) => left.startMs - right.startMs || left.endMs - right.endMs);
  state.activeVideoAsrContext = {
    videoId: item.video_id,
    segmentCount: state.activeVideoAsrEntries.length
  };
  state.activeVideoAsrHighlightKey = '';
  renderVideoAsrTranscript(item, false);
}

async function updateVideoFrameText(activeThumb = null, force = false) {
  if (!state.showVideoFrameText || !els.videoFrameTextPanel || els.videoModal.hidden) return;
  const thumb = activeThumb || els.videoFrameStrip?.querySelector('.video-frame-thumb.is-active');
  const item = videoFrameItemFromThumb(thumb);
  if (!item?.keyframe_id) {
    els.videoFrameTextLabel.textContent = 'Chưa xác định frame';
    els.videoFrameTextDetails.innerHTML = '';
    return;
  }
  const keyframeChanged = state.activeVideoTextKeyframeId !== item.keyframe_id;
  state.activeVideoTextKeyframeId = item.keyframe_id;
  state.activeVideoTextItem = item;
  updateVideoAsrHighlight(item);
  if (force || keyframeChanged || !state.activeVideoAsrContext) {
    loadVideoAsrContext(item, force).catch(error => {
      if (state.showVideoFrameText) {
        els.videoFrameTextDetails.innerHTML = `<div class="video-asr-empty">Không tải được ASR: ${escapeHtml(error.message || String(error))}</div>`;
      }
    });
  }
}

function syncVideoAsrPanelHeight() {
  if (!els.videoShell || !els.videoFrameTextPanel || els.videoFrameTextPanel.hidden) return;
  const videoHeight = Math.round(els.videoShell.getBoundingClientRect().height);
  if (videoHeight > 0) els.videoFrameTextPanel.style.height = `${videoHeight}px`;
}

function setVideoFrameTextVisible(visible) {
  window.clearTimeout(videoAsrReturnTimer);
  state.showVideoFrameText = Boolean(visible);
  state.activeVideoTextKeyframeId = '';
  state.activeVideoTextItem = null;
  state.activeVideoAsrEntries = [];
  state.activeVideoAsrContext = null;
  state.activeVideoAsrHighlightKey = '';
  videoTextRequestVersion += 1;
  els.videoTextToggleBtn.setAttribute('aria-pressed', String(state.showVideoFrameText));
  els.videoTextToggleBtn.classList.toggle('is-active', state.showVideoFrameText);
  els.videoFrameTextPanel.hidden = !state.showVideoFrameText;
  if (state.showVideoFrameText) {
    window.requestAnimationFrame(() => {
      syncVideoAsrPanelHeight();
      window.requestAnimationFrame(syncVideoAsrPanelHeight);
    });
    updateVideoFrameText(null, true);
  } else {
    els.videoFrameTextPanel.style.removeProperty('height');
    els.videoFrameTextDetails.innerHTML = '';
  }
}

function openFrameImage(item) {
  if (!item) return;
  state.imageItem = item;
  if (els.imageTitle) {
    els.imageTitle.textContent = `${item.video_id || ''} · Cảnh ${item.shot_id || ''} · ${formatVideoTime(answerTimeMs(item) / 1000)}`;
  }
  if (els.imagePreview) {
    els.imagePreview.src = item.image_url || `/keyframe/${item.keyframe_id}`;
    els.imagePreview.alt = `${item.video_id || ''} cảnh ${item.shot_id || ''}`;
  }
  if (els.imageMeta) {
    els.imageMeta.innerHTML = keyframeInfoHtml(item);
  }
  if (els.imageAddTrayBtn) {
    setImageAddTrayState(isKeyframeInBothTrays(item));
  }
  if (els.imageTextDetails) {
    const detailsContainer = els.imageTextDetails.closest('.image-details');
    const hasExistingText = Boolean((item.ocr_text || '').trim() || (item.asr_text || '').trim());
    if (detailsContainer) {
      detailsContainer.hidden = !hasExistingText;
    }
    renderFrameTextDetails(els.imageTextDetails, null, item, !hasExistingText);
    fetchFrameText(item.keyframe_id).then(data => {
      if (state.imageItem?.keyframe_id === item.keyframe_id) {
        renderFrameTextDetails(els.imageTextDetails, data, item, false);
        const resolvedOcr = (data?.ocr_text || data?.ocr?.text || item.ocr_text || '').trim();
        const resolvedAsr = (data?.asr_text || data?.asr?.text || item.asr_text || '').trim();
        const hasText = Boolean(resolvedOcr || resolvedAsr);
        if (detailsContainer) {
          detailsContainer.hidden = !hasText;
        }
      }
    }).catch(err => {
      console.warn('fetchFrameText error:', err);
    });
  }
  if (els.imageModal) {
    els.imageModal.hidden = false;
  }
}

function closeFrameImage() {
  if (els.imagePreview) {
    els.imagePreview.removeAttribute('src');
    els.imagePreview.removeAttribute('alt');
  }
  if (els.imageMeta) {
    els.imageMeta.innerHTML = '';
  }
  if (els.imageTextDetails) {
    els.imageTextDetails.innerHTML = '';
    const detailsContainer = els.imageTextDetails.closest('.image-details');
    if (detailsContainer) detailsContainer.hidden = false;
  }
  state.imageItem = null;
  if (els.imageModal) {
    els.imageModal.hidden = true;
  }
}

function selectResult(item) {
  void addFrameToBothTrays(item);
}

function renderShotContext(item) {
  const context = item.shot_context || {};
  const groups = [
    {label: '4 shot trước', frames: Array.isArray(context.previous) ? context.previous : []},
    {label: '4 shot sau', frames: Array.isArray(context.next) ? context.next : []}
  ].filter(group => group.frames.length > 0);
  if (groups.length === 0) return '';
  return `
    <section class="shot-context" aria-label="Shot liền kề của ${escapeHtml(item.video_id)}">
      ${groups.map(group => `
        <div class="shot-context-group">
          <span class="shot-context-label">${group.label}</span>
          <div class="shot-context-frames">
            ${group.frames.map(frame => `
              <button class="shot-context-frame" type="button" data-keyframe-id="${escapeHtml(frame.keyframe_id)}" title="Mở cảnh ${escapeHtml(frame.shot_id)} tại ${Number(frame.timestamp_seconds || 0).toFixed(3)} giây">
                <img src="/thumbnail/${encodeURIComponent(frame.keyframe_id)}" alt="Cảnh ${escapeHtml(frame.shot_id)}" loading="lazy" />
              </button>`).join('')}
          </div>
        </div>`).join('')}
    </section>`;
}

function renderTemporalResults() {
  const canSubmit = Boolean(
    (state.submissionMode === 'csv' && activeQuery())
    || (state.submissionMode === 'dres' && state.dresSessionId && state.dresSelectedEvaluationId)
  );
  sortResults(state.results).forEach((sequence, index) => {
    const scenes = Array.isArray(sequence.scenes) ? sequence.scenes : [];
    if (scenes.length < 2) return;
    const spanShots = Number(sequence.span_shots || 0);
    const spanSeconds = Number(sequence.span_seconds || 0);
    const sequenceSummary = `${scenes.length} hành động · ${spanShots} shot · ${spanSeconds.toFixed(3)}s`;
    const card = document.createElement('article');
    card.className = 'card temporal-card';
    card.innerHTML = `
      <header class="temporal-card-head">
        <div><span class="badge">Chuỗi</span> Hạng ${index + 1}</div>
        <strong>${escapeHtml(sequence.video_id)}</strong>
        <span class="small">điểm ${Number(sequence.sequence_score || 0).toFixed(3)} · ${escapeHtml(sequenceSummary)}</span>
      </header>
      <div class="temporal-scenes">
        ${scenes.map((scene, sceneIndex) => `
          <section class="temporal-scene">
            <div class="temporal-stage-label">${sceneIndex + 1}</div>
            <button class="temporal-thumb" type="button" data-action="open" data-scene-index="${sceneIndex}" title="Mở video tại cảnh ${escapeHtml(scene.shot_id)}">
              <img src="/thumbnail/${encodeURIComponent(scene.keyframe_id)}" alt="${escapeHtml(scene.video_id)} cảnh ${escapeHtml(scene.shot_id)}" loading="lazy" />
            </button>
            <div class="temporal-query">${escapeHtml(scene.query)}</div>
            <div class="small">shot ${escapeHtml(scene.shot_id)} · ${Number(scene.timestamp_seconds || 0).toFixed(3)}s · hạng ${escapeHtml(scene.rank)}</div>
            <div class="temporal-scene-actions">
              <button class="ghost" type="button" data-action="open" data-scene-index="${sceneIndex}">Mở video</button>
            </div>
          </section>`).join('')}
      </div>`;
    card.querySelectorAll('[data-scene-index]').forEach(button => {
      const scene = scenes[Number(button.dataset.sceneIndex)];
      if (!scene) return;
      button.addEventListener('click', event => {
        event.stopPropagation();
        if (button.dataset.action === 'open') openResult(scene);
        if (button.dataset.action === 'select') selectResult(scene);
        if (button.dataset.action === 'submit') submit(scene);
      });
    });
    card.querySelectorAll('.temporal-thumb img').forEach(image => {
      image.addEventListener('error', () => image.closest('.temporal-thumb').classList.add('thumb-error'));
    });
    els.results.appendChild(card);
  });
  els.resultCount.textContent = `${state.results.length} chuỗi`;
}

function renderResults() {
  els.results.innerHTML = '';
  els.results.classList.remove('temporal-results');
  els.results.classList.toggle('multi-results', state.searchMode === 'multi');
  (state.searchMode === 'multi' ? sortResults(state.results) : state.results).forEach((item, index) => {
    const canSubmit = Boolean(
      (state.submissionMode === 'csv' && activeQuery())
      || (state.submissionMode === 'dres' && state.dresSessionId && state.dresSelectedEvaluationId)
    );
    const submissionFeedback = submissionFeedbackFor(item);
    const card = document.createElement('article');
    card.className = `card${submissionFeedback ? ` submission-${submissionFeedback}` : ''}`;
    card.draggable = true;
    const resultFrames = state.searchMode === 'multi' && Array.isArray(item.query_frames)
      ? item.query_frames
      : [item];
    const centerFrameIndex = Math.floor(resultFrames.length / 2);
    const centerFrame = resultFrames[centerFrameIndex];
    const secondaryFrames = resultFrames
      .map((frame, frameIndex) => ({frame, frameIndex}))
      .filter(({frameIndex}) => frameIndex !== centerFrameIndex);
    card.innerHTML = `
      <div class="thumb-frame ${state.searchMode === 'multi' ? 'multi-frame-preview' : ''}">
        ${state.searchMode === 'multi' ? `
          <button class="result-frame multi-frame-main" type="button" data-result-frame="${centerFrameIndex}" title="${escapeHtml(centerFrame.query || '')} · Mở frame ${escapeHtml(centerFrame.shot_id)}">
            <img src="/thumbnail/${encodeURIComponent(centerFrame.keyframe_id)}" alt="${escapeHtml(centerFrame.video_id)} cảnh ${escapeHtml(centerFrame.shot_id)}" loading="lazy" />
          </button>
          <div class="multi-frame-secondary" style="--secondary-count: ${secondaryFrames.length}">
            ${secondaryFrames.map(({frame, frameIndex}) => `
              <button class="result-frame multi-frame-small" type="button" data-result-frame="${frameIndex}" title="${escapeHtml(frame.query || '')} · Mở frame ${escapeHtml(frame.shot_id)}">
                <img src="/thumbnail/${encodeURIComponent(frame.keyframe_id)}" alt="${escapeHtml(frame.video_id)} cảnh ${escapeHtml(frame.shot_id)}" loading="lazy" />
              </button>`).join('')}
          </div>` : `
          <button class="result-frame" type="button" data-result-frame="0" title="Mở frame ${escapeHtml(item.shot_id)}">
            <img src="/thumbnail/${encodeURIComponent(item.keyframe_id)}" alt="${escapeHtml(item.video_id)} cảnh ${escapeHtml(item.shot_id)}" loading="lazy" />
          </button>`}
        <div class="result-overlay-actions">
          <button data-card-action="open" type="button" title="Mở video tại thời điểm này" aria-label="Mở video tại thời điểm này">${openVideoIcon()}</button>
        </div>
      </div>
      <div class="meta">
        <div class="compact-result-meta"><strong>${escapeHtml(item.video_id)}</strong><span>·</span><span>${formatVideoTime(answerTimeMs(item) / 1000)}</span></div>
      </div>
      ${submissionFeedbackMarkup(submissionFeedback)}`;
    const img = card.querySelector('.multi-frame-main img, .result-frame img');
    img?.addEventListener('error', () => {
      card.querySelector('.thumb-frame').classList.add('thumb-error');
    });
    const thumb = card.querySelector('.thumb-frame');
    const openBtn = card.querySelector('[data-card-action="open"]');
    const framesBtn = card.querySelector('[data-card-action="frames"]');
    card.addEventListener('mouseenter', () => { state.hoveredCardItem = item; });
    card.addEventListener('mouseleave', () => { if (state.hoveredCardItem === item) state.hoveredCardItem = null; });
    card.addEventListener('dragstart', event => {
      event.dataTransfer.effectAllowed = 'copy';
      event.dataTransfer.setData('application/x-aic-keyframe', JSON.stringify(item));
      card.classList.add('is-dragging');
    });
    card.addEventListener('dragend', () => card.classList.remove('is-dragging'));
    card.addEventListener('contextmenu', event => {
      event.preventDefault();
      event.stopPropagation();
      openVideoFrameGallery(item);
    });
    const handleCardOpen = event => {
      if (event.button !== 0) return;
      if (event.target.closest('[data-card-action="open"]')) return;
      if (event.target.closest('.shot-context-frame')) return;
      event.stopPropagation();
      const fallbackIndex = state.searchMode === 'multi' ? centerFrameIndex : 0;
      const frameIndex = Number(event.target.closest('[data-result-frame]')?.dataset.resultFrame ?? fallbackIndex);
      openFrameImage(resultFrames[frameIndex] || item);
    };
    card.addEventListener('click', handleCardOpen);
    thumb?.addEventListener('click', handleCardOpen);
    openBtn.addEventListener('click', event => {
      event.stopPropagation();
      openResult(item);
    });
    if (framesBtn) {
      framesBtn.addEventListener('click', event => {
        event.stopPropagation();
        openVideoFrameGallery(item);
      });
    }
    /* tray selection removed */
    /* submission removed */
    const contextFrames = new Map([
      ...((item.shot_context && item.shot_context.previous) || []),
      ...((item.shot_context && item.shot_context.next) || [])
    ].map(frame => [String(frame.keyframe_id), frame]));
    card.querySelectorAll('.shot-context-frame').forEach(button => {
      button.addEventListener('click', event => {
        event.stopPropagation();
        const frame = contextFrames.get(button.dataset.keyframeId);
        if (frame) openResult(frame);
      });
    });
    refreshIcons(card);
    els.results.appendChild(card);
  });
  els.resultCount.textContent = `${state.results.length} kết quả`;
}

function getVoteKey(vote) {
  const kfId = vote?.item?.keyframe_id || vote?.item?.frame_id || '';
  const vidId = vote?.item?.video_id || '';
  const cId = vote?.client_id || '';
  return `${cId}:${vidId}:${kfId}`;
}

function createSelectedFrameElement(vote, index, sharedFrames) {
  const item = vote.item;
  const submissionFeedback = submissionFeedbackFor(item);
  const imageUrl = item.thumbnail_url || `/thumbnail/${encodeURIComponent(item.keyframe_id)}`;
  const frame = document.createElement('div');
  frame.className = `selected-frame${submissionFeedback ? ` submission-${submissionFeedback}` : ''}`;
  frame.dataset.selectionKey = getVoteKey(vote);
  frame.dataset.trayIndex = String(index);
  frame.draggable = true;
  frame.addEventListener('dragstart', event => {
    event.dataTransfer.effectAllowed = 'copyMove';
    event.dataTransfer.setData('application/x-aic-keyframe', JSON.stringify(item));
    event.dataTransfer.setData('application/x-aic-tray-index', frame.dataset.trayIndex || index.toString());
    frame.style.opacity = '0.5';
  });
  frame.addEventListener('dragend', () => {
    frame.style.opacity = '1';
  });
  frame.addEventListener('dragover', event => {
    event.preventDefault();
    event.stopPropagation();
    event.dataTransfer.dropEffect = 'move';
    frame.style.transform = 'scale(1.02)';
    frame.style.zIndex = '10';
  });
  frame.addEventListener('dragleave', event => {
    event.stopPropagation();
    frame.style.transform = '';
    frame.style.zIndex = '';
  });
  frame.addEventListener('drop', event => {
    event.preventDefault();
    event.stopPropagation();
    frame.style.transform = '';
    frame.style.zIndex = '';
    const fromIndex = parseInt(event.dataTransfer.getData('application/x-aic-tray-index'), 10);
    const currentIndex = parseInt(frame.dataset.trayIndex, 10);
    if (!isNaN(fromIndex) && !isNaN(currentIndex) && fromIndex !== currentIndex) {
      const itemToMove = sharedFrames.splice(fromIndex, 1)[0];
      sharedFrames.splice(currentIndex, 0, itemToMove);
      renderSelection(true);
    }
  });
  frame.innerHTML = `
    <button class="selected-frame-view" type="button" title="Mở video tại frame đã chọn">
      <img src="${escapeHtml(imageUrl)}" alt="${escapeHtml(item.video_id)} frame ${escapeHtml(frameId(item))}" />
      <em>${escapeHtml(vote.name)}</em>
    </button>
    <button class="selected-frame-remove" type="button" title="Xóa frame khỏi khay chung" aria-label="Xóa frame khỏi khay chung">&times;</button>
    <div class="selected-frame-actions">
      <button class="selected-frame-open-video" type="button" title="Xem video" aria-label="Xem video">${openVideoIcon()}</button>
      <button class="selected-frame-open-gallery" type="button" title="Xem toàn bộ frame của video" aria-label="Xem toàn bộ frame của video">${framesGalleryIcon()}</button>
      <button class="selected-frame-zoom" type="button" title="Phóng to và xem thông tin" aria-label="Phóng to frame">${zoomIcon()}</button>
      <button class="selected-frame-submit" type="button" title="Submit frame này" aria-label="Submit frame này">${submitIcon()}</button>
    </div>
    ${submissionFeedbackMarkup(submissionFeedback)}`;

  frame.querySelector('.selected-frame-view').addEventListener('click', () => openResult(item));
  frame.querySelector('.selected-frame-open-video').addEventListener('click', event => {
    event.stopPropagation();
    openResult(item);
  });
  frame.querySelector('.selected-frame-open-gallery').addEventListener('click', event => {
    event.stopPropagation();
    openVideoFrameGallery(item);
  });
  frame.querySelector('.selected-frame-zoom').addEventListener('click', event => {
    event.stopPropagation();
    openFrameImage(item);
  });

  frame.querySelector('.selected-frame-submit')?.addEventListener('click', event => {
    event.stopPropagation();
    submit(item);
  });
  frame.querySelector('.selected-frame-remove').addEventListener('click', event => {
    event.stopPropagation();
    removeTeamSelection(vote);
  });

  // Giải pháp 2: Chỉ parse icons Lucide cho frame vừa tạo, KHÔNG quét toàn bộ khay!
  refreshIcons(frame);
  return frame;
}

// ==========================================================================
// Time & Frame Identification Helpers
// ==========================================================================
function answerTimeMs(item) {
  if (!item) return 0;
  return Math.max(0, Math.round(item.asr_start_ms ?? item.timestamp_ms ?? (item.timestamp_seconds || 0) * 1000));
}

function frameId(item) {
  if (!item) return '';
  return String(item.frame_id ?? item.frame_idx ?? item.shot_id ?? answerTimeMs(item));
}

function renderTrakeTray() {}
function applyTeamState() {}
function removeTeamSelection() {}

// ==========================================================================
// Stubs for removed features (Submissions, DRES, TRAKE, Selection Tray)
// ==========================================================================
function renderSelection() {}
function clearMyVotes() {}
function voteForItem() {}
function addFrameToBothTrays() {}
function toggleTrakeDrawer() {}
function submit() {}
function submitCsv() {}
function submitItemToDres() {}
function submitSharedTrakeToDres() {}
function submitQaAnswerToDres() {}
function submitDisplayedFrameToDres() {}
function submitPayloadToDres() {}
function openDresModal() {}
function closeDresModal() {}
function setDresStatus() {}
function renderDresSession() {}
function renderEvaluations() {}
function renderTaskControls() {}
function renderSubmissionMode() {}
function setTaskType() {}
function cycleTaskType() {}
function loadDresCache() {}
function loadMemberCache() {}
function saveMemberCache() {}
function saveDresCache() {}
function chooseEvaluation() {}
function saveMemberName() {}
function loginDres() {}
function logoutDres() {}
function addTrakeFrame() {}
function removeTrakeFrame() {}
function clearTrakeFrames() {}
function openStatsModal() {}
function closeStatsModal() {}
function loadSubmissionQueries() {}
function connectTeamSocket() {}
function initTrakeDrawerEvents() {}
function setMyTrakeEvent() {}
function refreshTeamState() {}
function syncUserProfile() {}
function sendViewingStatus() {}

async function loadVideoFps() {
  try {
    const resp = await fetch('/video_fps.json', {cache: 'no-store'});
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const config = await resp.json();
    if (!Number.isFinite(Number(config.default_fps)) || typeof config.overrides !== 'object') {
      throw new Error('metadata FPS không hợp lệ');
    }
    state.videoFps = config;
  } catch (error) {
    setLog(`Không tải được video_fps.json: ${error.message || error}`);
  }
}

function fuseMultiQueryResults(payloads, queries, topK) {
  const bestByQuery = payloads.map((payload, queryIndex) => {
    const bestByVideo = new Map();
    (payload.results || []).forEach(item => {
      const videoId = String(item.video_id || '');
      const current = bestByVideo.get(videoId);
      if (!current || Number(item.score || 0) > Number(current.score || 0)) {
        bestByVideo.set(videoId, {...item, query: queries[queryIndex], query_index: queryIndex});
      }
    });
    return bestByVideo;
  });
  if (!bestByQuery.length) return [];
  return [...bestByQuery[0].keys()]
    .filter(videoId => bestByQuery.every(group => group.has(videoId)))
    .map(videoId => {
      const queryFrames = bestByQuery.map(group => group.get(videoId));
      const score = queryFrames.reduce((sum, frame) => sum + Number(frame.score || 0), 0);
      const center = queryFrames[Math.floor(queryFrames.length / 2)];
      return {...center, video_id: videoId, score, query_frames: queryFrames, stage: 1};
    })
    .sort((a, b) => Number(b.score) - Number(a.score))
    .slice(0, topK)
    .map((item, index) => ({...item, rank: index + 1}));
}

async function performSearch(requestedTemporalStageIndex = null) {
  const originalQueries = collectQueries();
  const ocrQueries = collectOcrQueries();
  const asrQueries = collectAsrQueries();
  const temporal = state.stages.length > 1;
  const multi = !temporal && state.searchMode === 'multi';
  const temporalStageIndex = temporal && Number.isInteger(requestedTemporalStageIndex)
    ? requestedTemporalStageIndex
    : state.temporalStage;
  if (temporal && !Number.isInteger(requestedTemporalStageIndex) && temporalStageIndex >= 3) {
    showError('Hãy sửa Query A, B hoặc C rồi bấm nút tìm lại của stage đó.');
    return;
  }
  const queries = originalQueries;
  const temporalQuery = temporal ? (originalQueries[temporalStageIndex] || '') : '';
  const temporalOcrQuery = temporal ? (ocrQueries[temporalStageIndex] || '') : '';
  const temporalAsrQuery = temporal ? (asrQueries[temporalStageIndex] || '') : '';
  const enteredQuery = queries[0] || '';
  const query = !temporal && !multi && !/[\p{L}\p{N}]/u.test(enteredQuery) ? '' : enteredQuery;
  const ocrQuery = !temporal && !multi ? ocrQueries[0] : '';
  const asrQuery = !temporal && !multi ? asrQueries[0] : '';
  const asrOnly = !temporal && state.asrOnly && state.backend?.asr_available === true;
  if (!temporal && !multi) {
    state.queryMode = 'text';
  }
  const videoFilter = collectVideoFilter();
  const top_k = searchTopK();
  const requestTopK = !temporal && !multi ? top_k * 3 : top_k;
  const invalidMultiQuery = multi && (
    queries.length < 2
    || queries.length > 5
    || (asrOnly ? asrQueries.some(item => !item) : queries.some((item, index) => !item && !ocrQueries[index] && !asrQueries[index]))
  );
  if (temporal && temporalStageIndex > state.temporalStage) {
    showError(`Cần tìm Query ${stageLetter(state.temporalStage)} trước.`);
    return;
  }
  if ((!temporal && !multi && (asrOnly ? !asrQuery : !query && !ocrQuery && !asrQuery)) || (temporal && !temporalQuery && !temporalOcrQuery && !temporalAsrQuery) || invalidMultiQuery) {
    showError(temporal
      ? `Nhập Query ${stageLetter(temporalStageIndex)} trước khi tìm kiếm.`
      : multi ? 'Mỗi Query cần nhập Text Query, OCR Query hoặc ASR Query.'
      : asrOnly ? 'Nhập ASR Query trước khi tìm kiếm.'
      : 'Nhập ít nhất một Text Query, OCR Query hoặc ASR Query.');
    return;
  }
  showError('');
  setStatus('Đang tìm kiếm...', 'searching', 'Searching');
  setLog(`[SEARCH REQUEST] Bắt đầu tìm kiếm với Query: ${temporalQuery || query || 'all'}\nMode: ${temporal ? 'Temporal' : 'Normal'}`);
  try {
    await clearCorrectSubmissionFeedback();
    const clientStarted = performance.now();
    const clientSendEpoch = Date.now();
    const temporalWeights = temporal ? fusionWeightsForStage(state.stages[temporalStageIndex], {
      hasSemantic: Boolean(temporalQuery),
      hasOcr: Boolean(temporalOcrQuery),
      hasAsr: Boolean(temporalAsrQuery)
    }) : null;
    const requestBody = temporal
      ? {
          action: temporalStageIndex === 0
            ? 'start'
            : temporalStageIndex < state.temporalStage ? 'replace' : 'continue',
          session_id: state.temporalSessionId || undefined,
          query: temporalQuery,
          ocr_query: temporalOcrQuery,
          asr_query: temporalAsrQuery,
          embedding_model: state.embeddingModel,
          search_mode: temporalOcrQuery || temporalAsrQuery ? 'hybrid' : 'visual',
          ...temporalWeights,
          stage: temporalStageIndex + 1,
          video_id: temporalStageIndex === 0 ? (videoFilter || undefined) : undefined
        }
      : asrOnly && !multi ? {
          query: '',
          asr_query: asrQuery,
          top_k: requestTopK,
          video_id: videoFilter || undefined,
          search_mode: 'hybrid',
          embedding_model: state.embeddingModel,
          ocr_model: state.ocrModel,
          metaclip_weight: 0,
          ocr_weight: 0,
          asr_weight: 1
        } : {
          query: multi ? queries.join(' ; ') : query,
          ocr_query: multi ? undefined : ocrQuery,
          asr_query: multi ? undefined : asrQuery,
          queries: multi ? queries : undefined,
          top_k: requestTopK,
          video_id: videoFilter || undefined,
          search_mode: 'hybrid',
          embedding_model: state.embeddingModel,
          ocr_model: state.ocrModel,
          ...fusionWeightsForStage(state.stages[0], {
            hasSemantic: Boolean(query),
            hasOcr: Boolean(ocrQuery),
            hasAsr: Boolean(asrQuery)
          })
        };
    let payload;
    if (multi) {
      const responses = await Promise.all(queries.map((item, index) => {
        const stageOcrQuery = ocrQueries[index];
        const stageAsrQuery = asrQueries[index];
        const fusionWeights = fusionWeightsForStage(state.stages[index], {
          hasSemantic: Boolean(item),
          hasOcr: Boolean(stageOcrQuery),
          hasAsr: Boolean(stageAsrQuery)
        });
        return fetch('/search', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({
            query: item,
            ocr_query: stageOcrQuery,
            asr_query: stageAsrQuery,
            top_k,
            video_id: videoFilter || undefined,
            search_mode: 'hybrid',
            embedding_model: state.embeddingModel,
            ocr_model: state.ocrModel,
            ...fusionWeights,
            ...(asrOnly ? {query: '', asr_query: stageAsrQuery, ocr_query: undefined} : {})
          })
        });
      }));
      const payloads = await Promise.all(responses.map(response => response.json()));
      const failedIndex = responses.findIndex(response => !response.ok);
      if (failedIndex >= 0) throw new Error(payloads[failedIndex].detail || 'Tìm kiếm thất bại.');
      const fusedResults = fuseMultiQueryResults(
        payloads,
        queries.map((item, index) => item || (ocrQueries[index] ? `OCR: ${ocrQueries[index]}` : `ASR: ${asrQueries[index]}`)),
        top_k
      );
      payload = {
        results: fusedResults,
        returned: fusedResults.length,
        search_backend: payloads[0]?.search_backend,
        embedding_model: state.embeddingModel,
        total_candidates: payloads[0]?.total_candidates,
        filtered_candidates: payloads[0]?.filtered_candidates,
        query_count: queries.length,
        timings_ms: {
          total_ms: payloads.reduce((sum, item) => sum + Number(item.timings_ms?.total_ms || 0), 0),
          text_embedding_ms: payloads.reduce((sum, item) => sum + Number(item.timings_ms?.text_embedding_ms || 0), 0),
          milvus_search_ms: payloads.reduce((sum, item) => sum + Number(item.timings_ms?.milvus_search_ms || 0), 0),
          text_search_ms: payloads.reduce((sum, item) => sum + Number(item.timings_ms?.text_search_ms || 0), 0),
          fusion_ranking_ms: payloads.reduce((sum, item) => sum + Number(item.timings_ms?.fusion_ranking_ms || 0), 0),
        }
      };
    } else {
      const resp = await fetch(temporal ? '/temporal-search' : '/search', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(requestBody)
      });
      payload = await resp.json();
      if (!resp.ok) throw new Error(payload.detail || 'Tìm kiếm thất bại.');
    }
    const responseReceivedMs = performance.now() - clientStarted;
    if (temporal) {
      state.temporalSessionId = payload.session_id;
      state.temporalStage = Number(payload.stage || 0);
      if (state.stages[temporalStageIndex]) {
        state.stages[temporalStageIndex].temporalExpanded = true;
      }
      if (state.temporalStage < 3 && state.stages.length === state.temporalStage) {
        const nextIndex = state.temporalStage;
        state.stages.push({
          id: `${Date.now()}-${nextIndex}`,
          name: `Hành động ${stageLetter(nextIndex)}`,
          query: '',
          ocrQuery: '',
          asrQuery: '',
          ocrWeight: 0,
          asrWeight: 0,
          temporalExpanded: true
        });
      }
    }
    const backendResults = temporal
      ? (payload.results || []).map(item => {
          const scenes = Array.isArray(item.scenes) ? item.scenes : [];
          if (!scenes.length) return item;
          const frame = scenes[scenes.length - 1];
          const temporalScore = Number(item.temporal_score ?? item.sequence_score ?? frame.normalized_score ?? frame.score ?? 0);
          return {
            ...frame,
            rank: item.rank ?? frame.rank,
            score: temporalScore,
            normalized_score: temporalScore,
            temporal_score: temporalScore,
            sequence_score: temporalScore,
            temporal_scenes: scenes
          };
        })
      : (payload.results || []).map(item => ({...item, stage: 1}));
    const filteredResults = applyVideoFilter(backendResults, videoFilter);
    state.results = temporal
      ? filteredResults.slice(0, 200)
      : multi ? filteredResults.slice(0, top_k)
      : groupShotSuggestions(filteredResults, top_k);
    const renderStarted = performance.now();
    renderStages();
    syncSearchModeControls();
    renderResults();
    const frontendRenderMs = performance.now() - renderStarted;
    const clientTotalMs = performance.now() - clientStarted;
    const backendTotalMs = Number(payload.timings_ms?.total_ms || 0);
    const transitMs = Math.max(0, responseReceivedMs - backendTotalMs);
    state.lastSearchTiming = {
      clientTotalMs,
      timings: {
        ...(payload.timings_ms || {}),
        first_image_total_ms: clientTotalMs,
        transit_ms: transitMs,
        frontend_response_ms: responseReceivedMs,
        frontend_render_ms: frontendRenderMs
      },
      searchBackend: payload.search_backend,
      totalCandidates: payload.total_candidates
    };
    console.log(
      `%c[SEARCH LATENCY]%c ` +
      `🌐 Mạng: ${transitMs.toFixed(1)}ms | ` +
      `⚙️ Backend: ${backendTotalMs.toFixed(1)}ms | ` +
      `🖼️ DOM: ${frontendRenderMs.toFixed(1)}ms | ` +
      `🔄 Phản hồi JSON: ${responseReceivedMs.toFixed(1)}ms`,
      'color: #06b6d4; font-weight: bold;',
      'color: inherit;'
    );
    fetch('/api/log-latency', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        user: state.memberName || state.dresUsername || 'Ẩn danh',
        path: temporal ? '/temporal-search' : '/search',
        transit_ms: transitMs,
        server_ms: backendTotalMs,
        rtt_ms: responseReceivedMs,
        client_epoch: clientSendEpoch
      })
    }).catch(() => {});
    trackThumbnailTimings(clientStarted, renderStarted);
    const filterMeta = videoFilter ? ` - lọc ${normalizeVideoId(videoFilter)} trong ${payload.filtered_candidates ?? backendResults.length} frame` : '';
    els.searchTimingBtn.textContent = `Tổng thời gian: ${formatMilliseconds(clientTotalMs)}`;
    els.searchTimingBtn.disabled = false;
    els.searchTimingBtn.hidden = false;

    // Hiển thị tối giản và tối thiểu
    const modelLabel = getEmbeddingModelLabel(payload.embedding_model || state.embeddingModel);
    const ocrWeight = Math.round(Number(requestBody.ocr_weight || 0) * 100);
    const asrWeight = Math.round(Number(requestBody.asr_weight || 0) * 100);
    const hasOcr = ocrWeight > 0 || Boolean(ocrQuery);
    const hasAsr = asrWeight > 0 || Boolean(asrQuery);

    const metaParts = [modelLabel];
    if (temporal) {
      metaParts.push(`Temporal (${payload.stage_count || queries.length})`);
    } else if (multi) {
      metaParts.push(`Multi (${queries.length})`);
    } else {
      if (hasOcr) metaParts.push(`OCR ${ocrWeight}%`);
      if (hasAsr) metaParts.push(`ASR ${asrWeight}%`);
    }

    const backendRaw = (payload.search_backend || '').toLowerCase();
    const backendClean = backendRaw.includes('milvus') ? 'Milvus' : (backendRaw.includes('faiss') ? 'FAISS' : (payload.search_backend || 'Milvus'));
    metaParts.push(backendClean);

    if (videoFilter) {
      metaParts.push(`Lọc: ${normalizeVideoId(videoFilter)}`);
    }

    els.searchMeta.textContent = metaParts.join(' · ');
    els.results.scrollTo({top: 0, left: 0, behavior: 'smooth'});
    setStatus('Tìm kiếm hoàn tất', 'ok', 'Done');
    setLog(`[SEARCH DONE] Hoàn thành tìm kiếm trong ${Math.round(clientTotalMs)}ms (Server: ${Math.round(backendTotalMs)}ms).\nKết quả: ${payload.results?.length || 0} frames.\nModel: ${modelLabel}\nBackend: ${payload.search_backend || 'Faiss'}`);
  } catch (error) {
    showError(error.message || String(error));
    setStatus(error.message || 'Lỗi tìm kiếm', 'error', 'Error');
    setLog(`[SEARCH ERROR] Thất bại:\n` + (error.stack || error.message || String(error)));
  }
}

function resetWorkspace() {
  const hasData = state.results.length || state.selected.length || collectQuery() || collectVideoFilter();
  if (hasData && !window.confirm('Đặt lại truy vấn, kết quả và các frame đã chọn?')) return;
  state.searchMode = 'temporal';
  state.embeddingModel = 'metaclip';
  state.queryMode = 'text';
  state.asrWeight = 20;
  state.asrOnly = false;
  state.temporalSessionId = null;
  state.temporalStage = 0;
  state.stages = [{id: Date.now(), name: 'Hành động A', query: '', ocrQuery: '', asrQuery: '', ocrWeight: 41, asrWeight: 20}];
  state.results = [];
  hideCorrectCelebration();
  clearSubmissionFeedback();
  state.selected.forEach(item => {
    if (item.trayUrl?.startsWith('blob:')) URL.revokeObjectURL(item.trayUrl);
  });
  state.selected = [];
  resetSearchTiming();
  state.fusionWeightsTouched = false;
  renderStages();
  syncSearchModeControls();
  syncEmbeddingModelControls();
  if (els.videoFilter) els.videoFilter.value = '';
  syncFusionWeights();
  renderResults();
  renderSelection();
  showError('');
  els.searchMeta.textContent = '';
  setStatus(state.backend ? 'Đã kết nối' : 'Sẵn sàng.', state.backend ? 'ok' : 'neutral');
}

async function resetTemporalSearch() {
  if (state.searchMode !== 'temporal') return;
  const sessionId = state.temporalSessionId;
  els.resetTemporalBtn.disabled = true;
  try {
    if (sessionId) {
      const response = await fetch('/temporal-search', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({action: 'reset', session_id: sessionId})
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || `HTTP ${response.status}`);
    }
    state.temporalSessionId = null;
    state.temporalStage = 0;
    state.stages = state.stages.slice(0, 1);
    state.stages[0].temporalExpanded = true;
    invalidateTemporalResults();
    renderStages();
    syncSearchModeControls();
    setLog('Đã reset temporal; sẵn sàng tìm lại từ Query A.');
    setStatus(state.backend ? 'Đã kết nối' : 'Sẵn sàng.', state.backend ? 'ok' : 'neutral');
    els.stageList.querySelector('.stage-card:first-child .text-query')?.focus();
  } catch (error) {
    showError(`Reset temporal thất bại: ${error.message}`);
    setStatus('Mất kết nối', 'error');
    syncSearchModeControls();
  }
}


document.addEventListener('pointerdown', unlockCorrectSound, {once: true});
document.addEventListener('keydown', unlockCorrectSound, {once: true});

if (els.correctCelebration) {
  els.correctCelebration.addEventListener('click', hideCorrectCelebration);
}
const testAudioBtn = document.getElementById('testAudioBtn');
if (testAudioBtn) {
  testAudioBtn.addEventListener('click', () => {
    showCorrectCelebration();
  });
}
window.testCorrectSound = showCorrectCelebration;

const savedTheme = localStorage.getItem('theme') || 'light';
if (savedTheme === 'dark') {
  document.documentElement.setAttribute('data-theme', 'dark');
}
if (els.themeToggleBtn) {
  els.themeToggleBtn.addEventListener('click', () => {
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const newTheme = isDark ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', newTheme);
    localStorage.setItem('theme', newTheme);
  });
}
/* embeddingModelToggle listener removed */


els.stageList.addEventListener('keydown', event => {
  if (event.target.matches('.text-query, .stage-asr-query') && event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    const card = event.target.closest('.stage-card');
    const stageIndex = state.stages.findIndex(stage => String(stage.id) === String(card?.dataset.stageId));
    performSearch(state.searchMode === 'temporal' ? stageIndex : null);
  }
});
els.videoFilter.addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.isComposing) {
    event.preventDefault();
    performSearch();
  }
});
/* removed dead tray, clear, reset, taskType listeners */

/* removed dead listener */

/* removed dead listener */
/* removed dead listener */
els.connectionStatus.addEventListener('click', openLogModal);
document.getElementById('copyLogBtn')?.addEventListener('click', () => {
  if (els.logContent) {
    navigator.clipboard.writeText(els.logContent.textContent).then(() => {
      if (window.seappToast) {
        window.seappToast('Đã sao chép log', 'info');
      }
    }).catch(() => {});
  }
});
els.closeLogBtn.addEventListener('click', closeLogModal);
document.querySelector('[data-close-log]').addEventListener('click', closeLogModal);
els.searchTimingBtn.addEventListener('click', openTimingModal);
els.closeTimingBtn.addEventListener('click', closeTimingModal);
document.querySelector('[data-close-timing]').addEventListener('click', closeTimingModal);
if (els.shortcutsBtn) els.shortcutsBtn.addEventListener('click', openShortcutsModal);
if (els.closeShortcutsBtn) els.closeShortcutsBtn.addEventListener('click', closeShortcutsModal);
document.querySelector('[data-close-shortcuts]')?.addEventListener('click', closeShortcutsModal);
if (els.quickNoteBtn) els.quickNoteBtn.addEventListener('click', toggleQuickNoteModal);
if (els.closeQuickNoteBtn) els.closeQuickNoteBtn.addEventListener('click', closeQuickNoteModal);
if (els.quickNoteModal) {
  els.quickNoteModal.querySelector('[data-close-note]')?.addEventListener('click', closeQuickNoteModal);
}
if (els.closeVideoBtn) els.closeVideoBtn.addEventListener('click', closeVideo);
document.querySelector('[data-close-video]')?.addEventListener('click', closeVideo);
if (els.closeShotOverviewBtn) els.closeShotOverviewBtn.addEventListener('click', closeShotOverview);
document.querySelector('[data-close-shot-overview]')?.addEventListener('click', closeShotOverview);
if (els.closeFrameOverviewBtn) els.closeFrameOverviewBtn.addEventListener('click', closeFrameOverview);
document.querySelector('[data-close-frame-overview]')?.addEventListener('click', closeFrameOverview);
if (els.closeImageBtn) els.closeImageBtn.addEventListener('click', closeFrameImage);
document.querySelector('[data-close-image]')?.addEventListener('click', closeFrameImage);
if (els.quickNoteTextarea) {
  els.quickNoteTextarea.value = localStorage.getItem(NOTE_STORAGE_KEY) || '';
  els.quickNoteTextarea.addEventListener('input', () => {
    const val = els.quickNoteTextarea.value;
    localStorage.setItem(NOTE_STORAGE_KEY, val);
    if (els.quickNoteStatus) {
      els.quickNoteStatus.textContent = 'Đang gõ...';
    }
    clearTimeout(noteSyncTimer);
    noteSyncTimer = setTimeout(() => {
      syncQuickNoteToServer(val);
    }, 400);
  });
  els.quickNoteTextarea.addEventListener('blur', () => {
    clearTimeout(noteSyncTimer);
    syncQuickNoteToServer(els.quickNoteTextarea.value);
  });
}
if (els.clearQuickNoteBtn) {
  els.clearQuickNoteBtn.addEventListener('click', () => {
    if (confirm('Bạn có chắc muốn xóa toàn bộ ghi chú của cả đội không?')) {
      localStorage.removeItem(NOTE_STORAGE_KEY);
      if (els.quickNoteTextarea) els.quickNoteTextarea.value = '';
      clearTimeout(noteSyncTimer);
      syncQuickNoteToServer('');
    }
  });
}

/* removed dead listener */
els.videoTextToggleBtn.addEventListener('click', () => {
  setVideoFrameTextVisible(!state.showVideoFrameText);
});
if (window.ResizeObserver && els.videoShell) {
  const videoAsrSizeObserver = new ResizeObserver(syncVideoAsrPanelHeight);
  videoAsrSizeObserver.observe(els.videoShell);
}
window.addEventListener('resize', syncVideoAsrPanelHeight);
els.videoBackBtn.addEventListener('click', () => seekVideoToSeconds((els.player.currentTime || 0) - 5, true));
els.videoPlayBtn.addEventListener('click', () => {
  if (els.player.paused) {
    els.player.play().catch(() => {});
  } else {
    els.player.pause();
  }
});
els.videoForwardBtn.addEventListener('click', () => seekVideoToSeconds((els.player.currentTime || 0) + 5, true));
els.player.addEventListener('click', () => {
  if (els.player.paused) {
    els.player.play().catch(() => {});
  } else {
    els.player.pause();
  }
});
els.videoVolumeBtn.addEventListener('click', () => {
  toggleVideoControlPopover(els.videoVolumePopover, els.videoVolumeBtn);
});
els.videoVolumeSlider.addEventListener('input', () => {
  const volume = Math.min(1, Math.max(0, Number(els.videoVolumeSlider.value) / 100));
  els.player.volume = volume;
  els.player.muted = volume === 0;
  updateVideoControls();
});
els.videoProgress.addEventListener('pointerdown', () => {
  isDraggingProgress = true;
});
window.addEventListener('pointerup', () => {
  if (isDraggingProgress) {
    isDraggingProgress = false;
    updateVideoControls();
  }
});
els.videoProgress.addEventListener('input', () => {
  const duration = Number.isFinite(els.player.duration) ? els.player.duration : 0;
  if (duration <= 0) return;
  const ratio = Math.min(1, Math.max(0, Number(els.videoProgress.value) / 1000));
  els.player.currentTime = ratio * duration;
  const percent = (ratio * 100).toFixed(2);
  els.videoProgress.style.background = `linear-gradient(to right, var(--brand) ${percent}%, var(--line) ${percent}%)`;
  els.videoTime.textContent = `${formatVideoTime(els.player.currentTime)} / ${formatVideoTime(duration)}`;
  updateVideoFrameStripActive(true);
  centerActiveFrameInStrip(false);
});
els.videoProgress.addEventListener('change', () => {
  isDraggingProgress = false;
  updateVideoControls();
  centerActiveFrameInStrip(true);
});
els.videoSpeedBtn.addEventListener('click', () => {
  toggleVideoControlPopover(els.videoSpeedMenu, els.videoSpeedBtn);
});
document.querySelectorAll('.video-speed-option').forEach(btn => {
  btn.addEventListener('click', () => {
    setVideoRate(Number(btn.dataset.rate));
    closeVideoControlPopovers();
  });
});
document.addEventListener('click', event => {
  if (!els.videoSpeedControl.contains(event.target) && !els.videoVolumeControl.contains(event.target)) {
    closeVideoControlPopovers();
  }
});
els.videoFullscreenBtn.addEventListener('click', () => {
  if (document.fullscreenElement) {
    document.exitFullscreen().catch(() => {});
    return;
  }
  els.videoShell.requestFullscreen?.().catch(() => {});
});
els.player.addEventListener('loadedmetadata', updateVideoControls);
els.player.addEventListener('timeupdate', updateVideoControls);
els.player.addEventListener('seeking', updateVideoControls);
els.player.addEventListener('seeked', updateVideoControls);
els.player.addEventListener('play', updateVideoControls);
els.player.addEventListener('pause', updateVideoControls);
els.player.addEventListener('volumechange', updateVideoControls);

// Mouse Wheel & Trackpad scrubbing on video and filmstrip
if (els.videoShell) {
  els.videoShell.addEventListener('wheel', handleVideoScrubWheel, { passive: false });
}
if (els.videoFrameStrip) {
  els.videoFrameStrip.addEventListener('wheel', handleVideoScrubWheel, { passive: false });
}
setupFilmstripScrubbing();
document.addEventListener('keydown', event => {
  const inInput = event.target.matches('input, textarea');
  const key = event.key.toLowerCase();

  // Escape key globally closes any open popup, dialog, or modal window
  if (event.key === 'Escape') {
    // 1. Celebration feedback overlay
    if (els.correctCelebration && !els.correctCelebration.hidden) {
      event.preventDefault();
      event.stopPropagation();
      hideCorrectCelebration();
      return;
    }

    // 2. Video player popovers (speed menu, volume popover)
    if ((els.videoSpeedMenu && !els.videoSpeedMenu.hidden) || (els.videoVolumePopover && !els.videoVolumePopover.hidden)) {
      event.preventDefault();
      event.stopPropagation();
      closeVideoControlPopovers();
      return;
    }

    // 3. Upload Video Modal
    const uploadModal = document.getElementById('uploadVideoModal');
    if (uploadModal && uploadModal.classList.contains('is-open')) {
      event.preventDefault();
      event.stopPropagation();
      const closeUploadBtn = document.getElementById('closeUploadModalBtn');
      if (closeUploadBtn) {
        closeUploadBtn.click();
      } else {
        uploadModal.classList.remove('is-open');
        uploadModal.hidden = true;
      }
      return;
    }

    // 4. Floating Utility Modals (top-most z-index: 1200)
    // 4a. Quick Note Modal
    if (els.quickNoteModal && !els.quickNoteModal.hidden) {
      event.preventDefault();
      event.stopPropagation();
      closeQuickNoteModal();
      return;
    }

    // 4b. Shortcuts Modal
    if (els.shortcutsModal && !els.shortcutsModal.hidden) {
      event.preventDefault();
      event.stopPropagation();
      closeShortcutsModal();
      return;
    }

    // 4c. System Log Modal
    if (els.logModal && !els.logModal.hidden) {
      event.preventDefault();
      event.stopPropagation();
      closeLogModal();
      return;
    }

    // 4d. Search Timing Modal
    if (els.timingModal && !els.timingModal.hidden) {
      event.preventDefault();
      event.stopPropagation();
      closeTimingModal();
      return;
    }

    // 5. Image Preview Modal (z-index: 1100, sits on top of frame overview or video player)
    if (els.imageModal && !els.imageModal.hidden) {
      event.preventDefault();
      event.stopPropagation();
      closeFrameImage();
      return;
    }

    // 6. Frame Overview Gallery Modal (z-index: 1050, sits on top of video player or search results)
    if (els.frameOverviewModal && !els.frameOverviewModal.hidden) {
      event.preventDefault();
      event.stopPropagation();
      closeFrameOverview();
      return;
    }

    // 7. Shot Overview Modal (z-index: 1050, sits on top of video player)
    if (els.shotOverviewModal && !els.shotOverviewModal.hidden) {
      event.preventDefault();
      event.stopPropagation();
      closeShotOverview();
      return;
    }

    // 8. Main Video Player Modal (z-index: 1000)
    if (els.videoModal && !els.videoModal.hidden) {
      event.preventDefault();
      event.stopPropagation();
      closeVideo();
      return;
    }

    // 9. Generic fallback for any other modal dialogs/overlays that may be open
    const openModal = document.querySelector('.video-modal:not([hidden]), .seapp-modal-backdrop.is-open');
    if (openModal) {
      event.preventDefault();
      event.stopPropagation();
      const closeBtn = openModal.querySelector('.modal-close-btn, .modal-close, .close-btn, .seapp-modal-close-btn, [data-close-video], [data-close-note], [data-close-shot-overview], [data-close-frame-overview], [data-close-image], [data-close-log], [data-close-timing], [data-close-shortcuts]');
      if (closeBtn) {
        closeBtn.click();
      } else {
        openModal.hidden = true;
        openModal.classList.remove('is-open');
      }
      return;
    }

    // If no modal was open but an input is focused, blur it
    if (inInput) {
      event.target.blur();
      return;
    }
    return;
  }

  // Tab key toggles Quick Note (works globally when not in another input, and inside note to close)
  if (event.key === 'Tab' && !event.altKey && !event.ctrlKey && !event.metaKey) {
    if (els.quickNoteModal && !els.quickNoteModal.hidden) {
      event.preventDefault();
      event.stopPropagation();
      closeQuickNoteModal();
      return;
    }
    if (!inInput) {
      event.preventDefault();
      event.stopPropagation();
      openQuickNoteModal();
      return;
    }
  }

  // Alt-key combinations work even when typing inside an input field
  if (event.altKey && !event.ctrlKey && !event.metaKey) {
    if (key === 'a') {
      event.preventDefault();
      addTemporalStage();
      setStatus('Đã thêm Stage (Alt+A)', 'ok');
      return;
    }
    if (key === 'd') {
      event.preventDefault();
      if (state.stages.length > 1) {
        removeStage(state.stages[state.stages.length - 1].id);
        setStatus('Đã xóa Stage cuối (Alt+D)', 'ok');
      }
      return;
    }
  }

  if (inInput) return;

  if (
    !els.frameOverviewModal.hidden
    && els.imageModal.hidden
    && els.frameOverviewGrid.classList.contains('is-video-gallery')
    && ['ArrowUp', 'ArrowDown'].includes(event.key)
  ) {
    event.preventDefault();
    event.stopPropagation();
    scrollFrameOverview(event.key === 'ArrowUp' ? -1 : 1);
    return;
  }

  if (event.key === '?' || (event.key === '/' && event.shiftKey)) {
    event.preventDefault();
    if (els.shortcutsModal && !els.shortcutsModal.hidden) {
      closeShortcutsModal();
    } else {
      openShortcutsModal();
    }
    return;
  }

  if (!els.videoModal.hidden && [' ', 'ArrowLeft', 'ArrowRight'].includes(event.key)) {
    event.preventDefault();
    if (event.key === ' ') {
      if (els.player.paused) {
        els.player.play().catch(() => {});
      } else {
        els.player.pause();
      }
    } else if (event.key === 'ArrowLeft') {
      seekVideoToSeconds((els.player.currentTime || 0) - (event.shiftKey ? 10 : 1), true);
    } else if (event.key === 'ArrowRight') {
      seekVideoToSeconds((els.player.currentTime || 0) + (event.shiftKey ? 10 : 1), true);
    }
    return;
  }
}, true);

renderStages();
syncSearchModeControls();
syncFusionWeights();
renderResults();
loadVideoFps();
refreshHealth();
refreshIcons();

// End of SEAPP 2026 Core Frontend Script
