/**
 * SEAPP 2026 UI/UX Extension JavaScript
 * Real-time Video Ingestion, Live Stepper, Milvus Status, and Jump-to-Timestamp
 */

(function () {
  'use strict';

  document.addEventListener('DOMContentLoaded', () => {
    initDemoMode();
    initChapters();
    initMilvusHealthCheck();
    initUploadModal();
    initTimestampSync();
    initClipTool();
  });

  // =========================================================================
  // 0. Sleek Toast Notification System (Replaces ugly browser alert dialogs)
  // =========================================================================
  function showToast(message, type = 'info') {
    let container = document.getElementById('seappToastContainer');
    if (!container) {
      container = document.createElement('div');
      container.id = 'seappToastContainer';
      container.className = 'seapp-toast-container';
      document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `seapp-toast ${type}`;

    let iconSvg = '';
    if (type === 'success') {
      iconSvg = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#10b981" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>';
    } else if (type === 'error') {
      iconSvg = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>';
    } else if (type === 'warning') {
      iconSvg = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#f59e0b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>';
    } else {
      iconSvg = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>';
    }

    // Icon is static markup; the message may contain server/user data, so it is set as text only.
    toast.innerHTML = `<span class="seapp-toast-icon">${iconSvg}</span><span class="seapp-toast-msg"></span>`;
    toast.querySelector('.seapp-toast-msg').textContent = String(message ?? '');
    container.appendChild(toast);

    requestAnimationFrame(() => {
      toast.classList.add('is-visible');
    });

    const removeToast = () => {
      toast.classList.remove('is-visible');
      toast.classList.add('is-leaving');
      setTimeout(() => {
        toast.remove();
      }, 220);
    };

    toast.addEventListener('click', removeToast);
    setTimeout(removeToast, 3500);
  }

  window.seappToast = showToast;

  // =========================================================================
  // 1. Milvus Health & Statistics Monitor
  // =========================================================================
  function initMilvusHealthCheck() {
    const pill = document.getElementById('milvusStatusPill');
    const text = document.getElementById('milvusStatusText');

    async function checkHealth() {
      try {
        const res = await fetch('/api/health');
        if (!res.ok) throw new Error('API unreachable');
        const data = await res.json();
        if (data.status === 'ok') {
          const total = data.milvus_stats?.total_entities || 0;
          if (pill) pill.classList.remove('offline');
          if (text) text.textContent = `Milvus: Online (${total.toLocaleString()} moments)`;
        } else {
          if (pill) pill.classList.add('offline');
          if (text) text.textContent = 'Milvus: Disconnected';
        }
      } catch (err) {
        if (pill) pill.classList.add('offline');
        if (text) text.textContent = 'Milvus: Offline';
      }
    }

    window.seappCheckHealth = checkHealth;
    checkHealth();
    setInterval(checkHealth, 15000);
  }

  // =========================================================================
  // 2. Upload Video Modal & Real-time Data Management
  // =========================================================================
  function initUploadModal() {
    const modalBackdrop = document.getElementById('uploadVideoModal');
    const openBtn = document.getElementById('uploadVideoModalBtn');
    const closeBtn = document.getElementById('closeUploadModalBtn');
    const dropzone = document.getElementById('seappDropzone');
    const fileInput = document.getElementById('videoFileInput');
    const fileInfo = document.getElementById('selectedFileInfo');
    const fileNameSpan = document.getElementById('selectedFileName');
    const videoIdInput = document.getElementById('customVideoId');
    const asrLangSelect = document.getElementById('asrLangSelect');
    const submitBtn = document.getElementById('startIngestionBtn');

    // Stepper elements
    const progressPanel = document.getElementById('seappProgressPanel');
    const progressBar = document.getElementById('seappProgressBar');
    const progressPercent = document.getElementById('seappProgressPercent');
    const progressStatusMsg = document.getElementById('seappProgressStatusMsg');

    // Tab & Management elements
    const tabUploadBtn = document.getElementById('tabUploadBtn');
    const tabManageBtn = document.getElementById('tabManageBtn');
    const tabUploadView = document.getElementById('tabUploadView');
    const tabManageView = document.getElementById('tabManageView');
    const customBadge = document.getElementById('customVideoBadge');
    const manageCustomBadge = document.getElementById('manageCustomBadge');
    const manageRefreshBtn = document.getElementById('manageRefreshBtn');
    const manageResetCustomBtn = document.getElementById('manageResetCustomBtn');
    const manageVideosList = document.getElementById('manageVideosList');

    // Delete Confirmation elements
    const deleteConfirmOverlay = document.getElementById('deleteConfirmOverlay');
    const deleteTargetVid = document.getElementById('deleteTargetVid');
    const cancelDeleteBtn = document.getElementById('cancelDeleteBtn');
    const confirmDeleteBtn = document.getElementById('confirmDeleteBtn');

    let selectedFile = null;
    let pollInterval = null;
    let pendingDeleteVideoId = null;

    if (!modalBackdrop || !openBtn) return;

    function escapeHtml(str) {
      if (!str) return '';
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
    }

    // Modal visibility
    const closeModal = () => {
      modalBackdrop.classList.remove('is-open');
      modalBackdrop.hidden = true;
      closeDeleteConfirm();
      if (pollInterval) {
        clearInterval(pollInterval);
        pollInterval = null;
      }
    };

    openBtn.addEventListener('click', () => {
      modalBackdrop.hidden = false;
      modalBackdrop.classList.add('is-open');
      loadVideosList();
    });

    closeBtn.addEventListener('click', closeModal);

    modalBackdrop.addEventListener('click', (e) => {
      if (e.target === modalBackdrop) {
        closeModal();
      }
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && modalBackdrop.classList.contains('is-open')) {
        e.preventDefault();
        e.stopPropagation();
        if (deleteConfirmOverlay && !deleteConfirmOverlay.hidden) {
          closeDeleteConfirm();
          return;
        }
        closeModal();
      }
    }, true);

    // Tab Switching
    function switchTab(tab) {
      if (tab === 'upload') {
        if (tabUploadBtn) tabUploadBtn.classList.add('active');
        if (tabManageBtn) tabManageBtn.classList.remove('active');
        if (tabUploadView) tabUploadView.hidden = false;
        if (tabManageView) tabManageView.hidden = true;
      } else {
        if (tabManageBtn) tabManageBtn.classList.add('active');
        if (tabUploadBtn) tabUploadBtn.classList.remove('active');
        if (tabManageView) tabManageView.hidden = false;
        if (tabUploadView) tabUploadView.hidden = true;
        loadVideosList();
      }
    }

    if (tabUploadBtn) tabUploadBtn.addEventListener('click', () => switchTab('upload'));
    if (tabManageBtn) tabManageBtn.addEventListener('click', () => switchTab('manage'));

    // Video Management & Deletion Logic
    async function loadVideosList() {
      if (!manageVideosList) return;
      manageVideosList.innerHTML = `
        <div class="seapp-empty-state">
          <div class="seapp-empty-state-icon">
            <svg class="seapp-spin" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 12a9 9 0 1 1-6.219-8.56"/>
            </svg>
          </div>
          <span>Đang tải...</span>
        </div>`;
      try {
        const res = await fetch('/api/videos');
        if (!res.ok) throw new Error('Không thể tải danh sách');
        const data = await res.json();
        const customVideos = data.custom_videos || [];
        const customCount = customVideos.length;

        if (customBadge) {
          customBadge.textContent = String(customCount);
          customBadge.style.display = customCount > 0 ? 'inline-flex' : 'none';
        }
        if (manageCustomBadge) {
          manageCustomBadge.innerHTML = `<span class="seapp-status-dot"></span><span>${customCount} tự nạp</span>`;
        }
        if (manageResetCustomBtn) {
          manageResetCustomBtn.style.display = customCount > 0 ? 'inline-flex' : 'none';
        }

        if (customCount === 0) {
          manageVideosList.innerHTML = `
            <div class="seapp-empty-state">
              <div class="seapp-empty-state-icon">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0 2 2v13a2 2 0 0 0 2 2Z"/>
                </svg>
              </div>
              <span>Chưa có video tự nạp</span>
            </div>`;
          return;
        }

        let rowsHtml = '';
        customVideos.forEach(v => {
          const vid = v.video_id || 'UNKNOWN';
          const kfCount = v.keyframes_count ?? v.total_keyframes ?? 0;
          const asrCount = v.asr_segments_count ?? 0;
          const sizeMb = v.file_size_mb ? `${v.file_size_mb} MB` : '—';
          const elapsed = v.elapsed_seconds ? `${v.elapsed_seconds}s` : '—';
          rowsHtml += `
            <tr>
              <td>
                <span class="seapp-vid-chip">${escapeHtml(vid)}</span>
              </td>
              <td>${escapeHtml(sizeMb)} / ${escapeHtml(elapsed)}</td>
              <td>${kfCount.toLocaleString()}</td>
              <td>${asrCount > 0 ? `${asrCount} đoạn` : '<span style="color: #94a3b8;">—</span>'}</td>
              <td>
                <span style="display: inline-flex; align-items: center; gap: 4px; color: #16a34a; font-weight: 600; font-size: 11.5px;">
                  <span style="width: 7px; height: 7px; border-radius: 50%; background: #16a34a;"></span>
                  Sẵn sàng
                </span>
              </td>
              <td>
                <button class="seapp-btn-delete-vid" type="button" data-del-vid="${escapeHtml(vid)}" title="Xóa">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/></svg>
                  <span>Xóa</span>
                </button>
              </td>
            </tr>`;
        });

        manageVideosList.innerHTML = `
          <table class="seapp-videos-table">
            <thead>
              <tr>
                <th>Mã</th>
                <th>Dung lượng</th>
                <th>Frames</th>
                <th>ASR</th>
                <th>Trạng thái</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              ${rowsHtml}
            </tbody>
          </table>`;

        // Bind delete buttons
        manageVideosList.querySelectorAll('[data-del-vid]').forEach(btn => {
          btn.addEventListener('click', () => {
            const targetVid = btn.getAttribute('data-del-vid');
            openDeleteConfirm(targetVid);
          });
        });

      } catch (err) {
        manageVideosList.innerHTML = `
          <div class="seapp-empty-state">
            <div class="seapp-empty-state-icon" style="color: #ef4444; border-color: #fca5a5; background: #fef2f2;">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="10"/>
                <line x1="12" y1="8" x2="12" y2="12"/>
                <line x1="12" y1="16" x2="12.01" y2="16"/>
              </svg>
            </div>
            <span style="color: #ef4444;">Lỗi: ${escapeHtml(err.message)}</span>
          </div>`;
      }
    }

    // Confirmation Modal
    function openDeleteConfirm(vid, label) {
      pendingDeleteVideoId = vid;
      if (deleteTargetVid) deleteTargetVid.textContent = label || vid;
      if (deleteConfirmOverlay) deleteConfirmOverlay.hidden = false;
    }

    function closeDeleteConfirm() {
      pendingDeleteVideoId = null;
      if (deleteConfirmOverlay) deleteConfirmOverlay.hidden = true;
    }

    if (cancelDeleteBtn) {
      cancelDeleteBtn.addEventListener('click', closeDeleteConfirm);
    }

    if (confirmDeleteBtn) {
      confirmDeleteBtn.addEventListener('click', async () => {
        if (!pendingDeleteVideoId) return;
        confirmDeleteBtn.disabled = true;
        confirmDeleteBtn.textContent = 'Đang xóa...';
        try {
          if (pendingDeleteVideoId === '__ALL__') {
            const res = await fetch('/api/videos/reset-custom', { method: 'POST' });
            if (!res.ok) throw new Error('Reset thất bại');
            const data = await res.json();
            closeDeleteConfirm();
            await loadVideosList();
            if (typeof window.seappCheckHealth === 'function') window.seappCheckHealth();
            showToast(`Đã xóa ${data.deleted_count || 0} video`, 'success');
          } else {
            const targetVid = pendingDeleteVideoId;
            const res = await fetch(`/api/videos/${encodeURIComponent(targetVid)}`, {
              method: 'DELETE',
            });
            if (!res.ok) throw new Error('Xóa thất bại');
            closeDeleteConfirm();
            await loadVideosList();
            if (typeof window.seappCheckHealth === 'function') window.seappCheckHealth();
            showToast(`Đã xóa video ${targetVid}`, 'success');
          }
        } catch (e) {
          showToast('Lỗi: ' + e.message, 'error');
        } finally {
          confirmDeleteBtn.disabled = false;
          confirmDeleteBtn.textContent = 'Xóa';
        }
      });
    }

    if (manageResetCustomBtn) {
      manageResetCustomBtn.addEventListener('click', () => {
        openDeleteConfirm('__ALL__', 'tất cả video tự nạp');
      });
    }

    if (manageRefreshBtn) {
      manageRefreshBtn.addEventListener('click', loadVideosList);
    }

    // Load list initially to set badge counter
    loadVideosList();

    // File selection & Drag-and-drop
    dropzone.addEventListener('click', () => fileInput.click());

    ['dragenter', 'dragover'].forEach(name => {
      dropzone.addEventListener(name, (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
      });
    });

    ['dragleave', 'drop'].forEach(name => {
      dropzone.addEventListener(name, (e) => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
      });
    });

    dropzone.addEventListener('drop', (e) => {
      if (e.dataTransfer.files.length > 0) {
        handleFileSelect(e.dataTransfer.files[0]);
      }
    });

    fileInput.addEventListener('change', () => {
      if (fileInput.files.length > 0) {
        handleFileSelect(fileInput.files[0]);
      }
    });

    function handleFileSelect(file) {
      if (!file.name.match(/\.(mp4|mov|mkv|webm|avi)$/i)) {
        showToast('Định dạng hỗ trợ: .mp4, .mov, .mkv, .webm', 'warning');
        return;
      }
      selectedFile = file;
      fileNameSpan.textContent = `${file.name} (${(file.size / (1024 * 1024)).toFixed(1)} MB)`;
      fileInfo.hidden = false;
      submitBtn.disabled = false;
      if (!videoIdInput.value) {
        videoIdInput.value = file.name.replace(/\.[^/.]+$/, '').replace(/\s+/g, '_');
      }
    }

    // Submit and start ingestion
    submitBtn.addEventListener('click', async () => {
      if (!selectedFile) return;

      submitBtn.disabled = true;
      progressPanel.hidden = false;
      updateStepperUI(0, 0, 'Đang gửi video...');

      const formData = new FormData();
      formData.append('file', selectedFile);
      formData.append('video_id', videoIdInput.value.trim());
      formData.append('asr_lang', asrLangSelect.value);

      try {
        const res = await fetch('/api/upload', {
          method: 'POST',
          body: formData,
        });

        if (!res.ok) {
          let detail = '';
          try { detail = (await res.json()).detail || ''; } catch (e) { /* not JSON */ }
          throw new Error(detail || 'Upload thất bại');
        }
        const data = await res.json();
        const jobId = data.job_id;
        let announcedSearchable = false;

        // Poll progress
        pollInterval = setInterval(async () => {
          try {
            const pRes = await fetch(`/api/progress/${jobId}`);
            if (!pRes.ok) return;
            const progress = await pRes.json();

            updateStepperUI(progress.step, progress.percent, progress.message);

            // Layered ingestion: the video is searchable by image before OCR/ASR finish.
            if (progress.searchable && !announcedSearchable && progress.status !== 'completed') {
              announcedSearchable = true;
              showToast(`Đã có thể tìm video ${progress.video_id} bằng hình ảnh. Chữ và lời nói đang được bổ sung...`, 'info');
              if (typeof window.seappInvalidateChapters === 'function') window.seappInvalidateChapters(progress.video_id);
            }

            if (progress.status === 'completed' || progress.percent >= 100) {
              clearInterval(pollInterval);
              submitBtn.disabled = false;
              loadVideosList();
              if (typeof window.seappCheckHealth === 'function') window.seappCheckHealth();
              showToast(`Đã nạp video ${progress.video_id}`, 'success');
              if (typeof window.seappInvalidateChapters === 'function') window.seappInvalidateChapters(progress.video_id);
              if (progressStatusMsg) {
                progressStatusMsg.innerHTML = `<span style="color: #10b981; font-weight: 600;">✓ Đã nạp video ${escapeHtml(progress.video_id)}</span>`;
              }
              setTimeout(() => {
                const tabManageBtn = document.getElementById('tabManageBtn');
                if (tabManageBtn) tabManageBtn.click();
              }, 1200);
            } else if (progress.status === 'failed') {
              clearInterval(pollInterval);
              submitBtn.disabled = false;
              showToast(`Lỗi: ${progress.message}`, 'error');
            }
          } catch (pollErr) {
            console.error('Lỗi tiến trình:', pollErr);
          }
        }, 600);

      } catch (err) {
        showToast(`Lỗi: ${err.message}`, 'error');
        submitBtn.disabled = false;
      }
    });

    initPhoneUpload(tabUploadView, modalBackdrop, loadVideosList);

    function updateStepperUI(currentStep, percent, message) {
      if (progressBar) progressBar.style.width = `${percent}%`;
      if (progressPercent) progressPercent.textContent = `${percent}%`;
      if (progressStatusMsg) progressStatusMsg.textContent = message;

      for (let s = 1; s <= 5; s++) {
        const el = document.getElementById(`stepItem${s}`);
        if (!el) continue;
        el.classList.remove('active', 'done');
        if (s < currentStep) {
          el.classList.add('done');
        } else if (s === currentStep) {
          el.classList.add('active');
        }
      }
    }
  }

  // =========================================================================
  // Demo mode (exhibition): hides competition-only tools and shows sample queries.
  // Full mode: open the page with ?full=1 (remembered); ?full=0 returns to demo mode.
  // =========================================================================
  const DEMO_SAMPLES = [
    { label: 'Xe máy trên phố đông', field: 'text', value: 'nhiều người đi xe máy trên đường phố đông đúc' },
    { label: 'Đám cháy', field: 'text', value: 'đám cháy lớn, lính cứu hỏa phun nước dập lửa' },
    { label: 'Chữ "giá xăng"', field: 'ocr', value: 'giá xăng' },
    { label: 'Lời nói "tai nạn giao thông"', field: 'asr', value: 'tai nạn giao thông' },
  ];

  function readFullModePreference() {
    const param = new URLSearchParams(window.location.search).get('full');
    try {
      if (param === '1') localStorage.setItem('seappFullMode', '1');
      if (param === '0') localStorage.removeItem('seappFullMode');
      return localStorage.getItem('seappFullMode') === '1';
    } catch (e) {
      return param === '1';
    }
  }

  function runSampleQuery(sample) {
    const card = document.querySelector('#stageList .stage-card');
    if (!card) return;
    const fields = {
      text: card.querySelector('.text-query'),
      ocr: card.querySelector('.stage-ocr-query'),
      asr: card.querySelector('.stage-asr-query'),
    };
    // Clear the other fields so each sample shows one modality on its own.
    Object.entries(fields).forEach(([key, el]) => {
      if (!el) return;
      el.value = key === sample.field ? sample.value : '';
      el.dispatchEvent(new Event('input', { bubbles: true }));
    });
    const target = fields[sample.field];
    if (!target || target.disabled) {
      showToast('Chức năng này chưa sẵn sàng trên máy chủ', 'warning');
      return;
    }
    target.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
  }

  function initDemoMode() {
    const isDemo = !readFullModePreference();
    document.body.classList.toggle('seapp-demo-mode', isDemo);
    if (!isDemo) return;

    // Tab opens the team quick note in full mode; in demo mode it keeps normal focus behaviour.
    window.addEventListener('keydown', (event) => {
      if (event.key === 'Tab') event.stopImmediatePropagation();
    }, true);

    const panel = document.querySelector('.query-panel');
    const stageList = document.getElementById('stageList');
    if (!panel || !stageList) return;
    loadDemoConfig().then((config) => {
      applyBranding(config);
      renderSampleChips(panel, stageList, config.samples);
    });
  }

  // Samples and product subtitle come from frontend/demo_config.json so the demo can switch
  // datasets (e.g. lecture videos) without code changes. Built-in samples are the fallback.
  async function loadDemoConfig() {
    try {
      const res = await fetch('./demo_config.json', { cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const samples = (Array.isArray(data.samples) ? data.samples : []).filter(
        (s) => s && typeof s.label === 'string' && typeof s.value === 'string' && ['text', 'ocr', 'asr'].includes(s.field)
      );
      return { ...data, samples: samples.length ? samples : DEMO_SAMPLES };
    } catch (e) {
      return { samples: DEMO_SAMPLES };
    }
  }

  function applyBranding(config) {
    const subtitle = document.querySelector('.brand-subtitle');
    if (subtitle && typeof config.subtitle === 'string' && config.subtitle.trim()) {
      subtitle.textContent = config.subtitle.trim();
    }
    if (typeof config.page_title === 'string' && config.page_title.trim()) {
      document.title = config.page_title.trim();
    }
  }

  function renderSampleChips(panel, stageList, samples) {
    const box = document.createElement('section');
    box.className = 'seapp-demo-samples';
    box.setAttribute('aria-label', 'Câu hỏi mẫu');
    const title = document.createElement('div');
    title.className = 'seapp-demo-samples-title';
    title.textContent = 'Thử ngay';
    box.appendChild(title);
    const list = document.createElement('div');
    list.className = 'seapp-demo-samples-list';
    samples.forEach((sample) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `seapp-demo-chip is-${sample.field}`;
      btn.textContent = sample.label;
      btn.title = sample.value;
      btn.addEventListener('click', () => runSampleQuery(sample));
      list.appendChild(btn);
    });
    box.appendChild(list);
    panel.insertBefore(box, stageList);
  }

  // =========================================================================
  // Automatic table of contents ("Mục lục") inside the video player's side panel.
  // Uses app.js globals: state.activeVideoItem, seekVideoToSeconds, formatVideoTime.
  // =========================================================================
  function initChapters() {
    const head = document.querySelector('#videoFrameTextPanel .video-frame-text-head');
    const details = document.getElementById('videoFrameTextDetails');
    const player = document.getElementById('player');
    const modalTitle = document.getElementById('modalTitle');
    if (!head || !details || !player) return;

    const cache = new Map();
    let mode = 'transcript';
    let loadedFor = '';
    let currentIndex = -1;

    const tabs = document.createElement('div');
    tabs.className = 'seapp-panel-tabs';
    tabs.setAttribute('role', 'tablist');
    const makeTab = (key, label) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'seapp-panel-tab';
      btn.dataset.panelMode = key;
      btn.setAttribute('role', 'tab');
      btn.textContent = label;
      btn.addEventListener('click', () => setMode(key));
      tabs.appendChild(btn);
      return btn;
    };
    const transcriptTab = makeTab('transcript', 'Lời thoại');
    const chaptersTab = makeTab('chapters', 'Mục lục');
    head.prepend(tabs);

    const list = document.createElement('div');
    list.id = 'videoChaptersList';
    list.className = 'video-frame-text-details seapp-chapters';
    list.hidden = true;
    details.after(list);

    function activeVideoId() {
      try {
        return (typeof state !== 'undefined' && state.activeVideoItem && state.activeVideoItem.video_id) || '';
      } catch (e) {
        return '';
      }
    }

    function fmt(ms) {
      const seconds = Math.max(0, ms / 1000);
      if (typeof formatVideoTime === 'function') return formatVideoTime(seconds);
      const m = Math.floor(seconds / 60);
      const sec = Math.floor(seconds % 60);
      return `${m}:${String(sec).padStart(2, '0')}`;
    }

    function setMessage(text) {
      const msg = document.createElement('div');
      msg.className = 'video-asr-empty';
      msg.textContent = text;
      list.replaceChildren(msg);
    }

    function renderChapters(chapters) {
      currentIndex = -1;
      if (!chapters.length) {
        setMessage('Chưa tạo được mục lục cho video này.');
        return;
      }
      const items = chapters.map((ch, idx) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'seapp-chapter';
        btn.dataset.chapterIndex = String(idx);
        btn.dataset.startMs = String(ch.start_ms);
        btn.title = `Phát từ ${fmt(ch.start_ms)}`;
        if (ch.keyframe_id) {
          const img = document.createElement('img');
          img.className = 'seapp-chapter-thumb';
          img.loading = 'lazy';
          img.alt = '';
          img.src = `/thumbnail/${encodeURIComponent(ch.keyframe_id)}`;
          img.addEventListener('error', () => img.remove());
          btn.appendChild(img);
        }
        const body = document.createElement('span');
        body.className = 'seapp-chapter-body';
        const time = document.createElement('span');
        time.className = 'seapp-chapter-time';
        time.textContent = `${ch.index}. ${fmt(ch.start_ms)}`;
        const title = document.createElement('span');
        title.className = 'seapp-chapter-title';
        title.textContent = ch.title;
        if (ch.title_source === 'asr') title.classList.add('is-spoken');
        body.append(time, title);
        btn.appendChild(body);
        btn.addEventListener('click', (event) => {
          event.stopPropagation();
          if (typeof seekVideoToSeconds === 'function') {
            seekVideoToSeconds(ch.start_ms / 1000, true);
          } else {
            player.currentTime = ch.start_ms / 1000;
            player.play().catch(() => {});
          }
        });
        return btn;
      });
      list.replaceChildren(...items);
      highlightCurrent();
    }

    async function loadChapters(force) {
      const vid = activeVideoId();
      if (!vid) {
        setMessage('Chưa mở video.');
        return;
      }
      if (!force && loadedFor === vid) return;
      loadedFor = vid;
      if (cache.has(vid)) {
        renderChapters(cache.get(vid));
        return;
      }
      setMessage('Đang tạo mục lục...');
      try {
        const res = await fetch(`/api/videos/${encodeURIComponent(vid)}/chapters`);
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
        const chapters = Array.isArray(data.chapters) ? data.chapters : [];
        cache.set(vid, chapters);
        if (activeVideoId() === vid) renderChapters(chapters);
      } catch (err) {
        loadedFor = '';
        setMessage(`Không tải được mục lục: ${err.message}`);
      }
    }

    function highlightCurrent() {
      if (mode !== 'chapters' || list.hidden) return;
      const nowMs = (player.currentTime || 0) * 1000;
      const buttons = list.querySelectorAll('.seapp-chapter');
      let idx = -1;
      buttons.forEach((btn, i) => {
        if (nowMs + 250 >= Number(btn.dataset.startMs)) idx = i;
      });
      if (idx === currentIndex) return;
      if (currentIndex >= 0 && buttons[currentIndex]) buttons[currentIndex].classList.remove('is-current');
      currentIndex = idx;
      if (idx >= 0 && buttons[idx]) {
        buttons[idx].classList.add('is-current');
        buttons[idx].scrollIntoView({ block: 'nearest' });
      }
    }

    function setMode(next) {
      mode = next;
      const showChapters = mode === 'chapters';
      details.hidden = showChapters;
      list.hidden = !showChapters;
      transcriptTab.classList.toggle('is-active', !showChapters);
      chaptersTab.classList.toggle('is-active', showChapters);
      transcriptTab.setAttribute('aria-selected', String(!showChapters));
      chaptersTab.setAttribute('aria-selected', String(showChapters));
      if (showChapters) loadChapters(false);
    }

    player.addEventListener('timeupdate', highlightCurrent);
    if (modalTitle) {
      // openResult() sets the modal title to the video id; reload chapters when the video changes.
      new MutationObserver(() => {
        if (mode === 'chapters') loadChapters(false);
      }).observe(modalTitle, { childList: true, characterData: true, subtree: true });
    }
    window.seappInvalidateChapters = (videoId) => {
      if (videoId) cache.delete(videoId); else cache.clear();
      loadedFor = '';
    };
    setMode('transcript');
  }

  // =========================================================================
  // 3. Jump-to-Timestamp in Video Player
  // =========================================================================
  function initTimestampSync() {
    document.addEventListener('click', (e) => {
      const card = e.target.closest('.frame-card') || e.target.closest('[data-timestamp-ms]');
      if (!card) return;

      const tsMs = card.getAttribute('data-timestamp-ms');
      if (tsMs !== null && tsMs !== undefined) {
        const seconds = parseInt(tsMs, 10) / 1000.0;
        const videoEl = document.querySelector('video#videoPlayer') || document.querySelector('video');
        if (videoEl && !isNaN(seconds)) {
          videoEl.currentTime = seconds;
          videoEl.play().catch(() => {});
        }
      }
    });
  }

  // =========================================================================
  // Shared helpers for clips and phone upload
  // =========================================================================
  function fmtClock(seconds) {
    const s = Math.max(0, Math.floor(seconds));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const sec = s % 60;
    const mm = h ? String(m).padStart(2, '0') : String(m);
    return `${h ? h + ':' : ''}${mm}:${String(sec).padStart(2, '0')}`;
  }

  function parseClock(text) {
    const parts = String(text || '').trim().split(':').map(Number);
    if (!parts.length || parts.some(n => !Number.isFinite(n) || n < 0)) return NaN;
    return parts.reduce((acc, n) => acc * 60 + n, 0);
  }

  async function readError(res, fallback) {
    try {
      const data = await res.json();
      return data.detail || fallback;
    } catch (e) {
      return fallback;
    }
  }

  // The QR SVG comes from our own backend (qrcode library), never from user input.
  function renderQr(container, svg, url) {
    container.replaceChildren();
    if (svg) {
      const holder = document.createElement('div');
      holder.className = 'seapp-qr-image';
      holder.innerHTML = svg;
      container.appendChild(holder);
    }
    const link = document.createElement('a');
    link.className = 'seapp-qr-url';
    link.href = url;
    link.target = '_blank';
    link.rel = 'noopener';
    link.textContent = url;
    container.appendChild(link);
  }

  // =========================================================================
  // Clip tool: cut a part of the playing video, download it or send it to a phone by QR.
  // =========================================================================
  function initClipTool() {
    const player = document.getElementById('player');
    const modal = document.getElementById('videoModal');
    const toggle = document.getElementById('videoTextToggleBtn');
    const group = toggle ? toggle.parentElement : null;
    if (!player || !modal || !group) return;

    const wrap = document.createElement('div');
    wrap.className = 'video-popover-control';
    wrap.innerHTML = `
      <button id="videoClipBtn" class="video-context-btn" type="button" title="Cắt đoạn video để tải về hoặc gửi sang điện thoại" aria-expanded="false">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><line x1="20" y1="4" x2="8.12" y2="15.88"/><line x1="14.47" y1="14.48" x2="20" y2="20"/><line x1="8.12" y1="8.12" x2="12" y2="12"/></svg>Cắt clip
      </button>
      <div id="seappClipPopover" class="video-popover seapp-clip-popover" role="dialog" aria-label="Cắt clip" hidden>
        <div class="seapp-clip-title">Cắt đoạn video</div>
        <div class="seapp-clip-row">
          <label for="seappClipStart">Bắt đầu</label>
          <input id="seappClipStart" class="seapp-clip-time" type="text" inputmode="numeric" autocomplete="off" />
          <button type="button" class="seapp-clip-mark" data-mark="start" title="Lấy thời điểm đang phát">Lấy hiện tại</button>
        </div>
        <div class="seapp-clip-row">
          <label for="seappClipEnd">Kết thúc</label>
          <input id="seappClipEnd" class="seapp-clip-time" type="text" inputmode="numeric" autocomplete="off" />
          <button type="button" class="seapp-clip-mark" data-mark="end" title="Lấy thời điểm đang phát">Lấy hiện tại</button>
        </div>
        <div id="seappClipInfo" class="seapp-clip-info"></div>
        <div class="seapp-clip-actions">
          <button id="seappClipDownload" type="button" class="seapp-clip-btn is-primary">Tải về máy</button>
          <button id="seappClipPhone" type="button" class="seapp-clip-btn">Gửi sang điện thoại</button>
        </div>
        <div id="seappClipQr" class="seapp-qr-box" hidden></div>
      </div>`;
    group.prepend(wrap);

    const btn = wrap.querySelector('#videoClipBtn');
    const pop = wrap.querySelector('#seappClipPopover');
    const startInput = wrap.querySelector('#seappClipStart');
    const endInput = wrap.querySelector('#seappClipEnd');
    const info = wrap.querySelector('#seappClipInfo');
    const downloadBtn = wrap.querySelector('#seappClipDownload');
    const phoneBtn = wrap.querySelector('#seappClipPhone');
    const qrBox = wrap.querySelector('#seappClipQr');
    const MAX_SECONDS = 180;
    let busy = false;

    function videoId() {
      try {
        return (typeof state !== 'undefined' && state.activeVideoItem && state.activeVideoItem.video_id) || '';
      } catch (e) {
        return '';
      }
    }

    function duration() {
      return Number.isFinite(player.duration) && player.duration > 0 ? player.duration : Infinity;
    }

    function range() {
      return { start: parseClock(startInput.value), end: parseClock(endInput.value) };
    }

    function validate() {
      const { start, end } = range();
      let msg = '';
      if (!Number.isFinite(start) || !Number.isFinite(end)) msg = 'Nhập thời gian dạng phút:giây, ví dụ 1:05';
      else if (end <= start) msg = 'Điểm kết thúc phải sau điểm bắt đầu';
      else if (end - start > MAX_SECONDS) msg = `Đoạn clip dài tối đa ${MAX_SECONDS / 60} phút`;
      else if (end - start < 1) msg = 'Đoạn clip phải dài ít nhất 1 giây';
      info.classList.toggle('is-error', Boolean(msg));
      info.textContent = msg || `Độ dài ${fmtClock(end - start)} · tối đa ${MAX_SECONDS / 60} phút`;
      downloadBtn.disabled = phoneBtn.disabled = Boolean(msg) || busy;
      return !msg;
    }

    function open() {
      const now = player.currentTime || 0;
      const start = Math.max(0, Math.floor(now - 5));
      const end = Math.min(Math.floor(duration()), start + 30);
      startInput.value = fmtClock(start);
      endInput.value = fmtClock(end > start ? end : start + 30);
      qrBox.hidden = true;
      qrBox.replaceChildren();
      pop.hidden = false;
      btn.setAttribute('aria-expanded', 'true');
      validate();
    }

    function close() {
      pop.hidden = true;
      btn.setAttribute('aria-expanded', 'false');
    }

    async function cut() {
      const vid = videoId();
      if (!vid || !validate()) return null;
      const { start, end } = range();
      busy = true;
      validate();
      info.classList.remove('is-error');
      info.textContent = 'Đang cắt clip...';
      try {
        const res = await fetch('/api/clips', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ video_id: vid, start_ms: Math.round(start * 1000), end_ms: Math.round(end * 1000) }),
        });
        if (!res.ok) throw new Error(await readError(res, 'Không cắt được clip'));
        return await res.json();
      } catch (err) {
        showToast(`Lỗi: ${err.message}`, 'error');
        return null;
      } finally {
        busy = false;
        validate();
      }
    }

    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      if (pop.hidden) open(); else close();
    });
    pop.addEventListener('click', e => e.stopPropagation());
    // Typing times must not trigger the player's keyboard shortcuts (Esc is handled below).
    pop.addEventListener('keydown', e => { if (e.key !== 'Escape') e.stopPropagation(); });
    [startInput, endInput].forEach(el => el.addEventListener('input', validate));
    wrap.querySelectorAll('.seapp-clip-mark').forEach(markBtn => {
      markBtn.addEventListener('click', () => {
        const target = markBtn.dataset.mark === 'start' ? startInput : endInput;
        target.value = fmtClock(player.currentTime || 0);
        validate();
      });
    });

    downloadBtn.addEventListener('click', async () => {
      const clip = await cut();
      if (!clip) return;
      const a = document.createElement('a');
      a.href = clip.download_url;
      a.download = clip.filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      showToast(`Đã cắt ${clip.filename} (${(clip.size_bytes / (1024 * 1024)).toFixed(1)} MB)`, 'success');
    });

    phoneBtn.addEventListener('click', async () => {
      const clip = await cut();
      if (!clip) return;
      renderQr(qrBox, clip.qr_svg, clip.phone_url);
      const note = document.createElement('div');
      note.className = 'seapp-qr-note';
      note.textContent = 'Quét bằng camera điện thoại (cùng mạng Wi-Fi). Link có hiệu lực 1 giờ.';
      qrBox.appendChild(note);
      qrBox.hidden = false;
    });

    document.addEventListener('click', () => { if (!pop.hidden) close(); });
    // Esc closes the clip panel first. app.js listens on document (capture), so this must sit on window.
    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !pop.hidden) {
        e.preventDefault();
        e.stopImmediatePropagation();
        close();
      }
    }, true);
    new MutationObserver(() => { if (modal.hidden) close(); }).observe(modal, { attributes: true, attributeFilter: ['hidden'] });
  }

  // =========================================================================
  // Phone upload: the booth PC shows a QR code; a phone on the same Wi-Fi opens
  // mobile_upload.html and sends a video. Progress of those uploads shows here too.
  // =========================================================================
  function initPhoneUpload(tabUploadView, modalBackdrop, loadVideosList) {
    if (!tabUploadView || !modalBackdrop) return;
    const box = document.createElement('section');
    box.className = 'seapp-phone-upload';
    box.innerHTML = `
      <button id="seappPhoneUploadBtn" type="button" class="seapp-phone-btn">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="2" width="14" height="20" rx="2"/><line x1="12" y1="18" x2="12.01" y2="18"/></svg>
        Tải lên từ điện thoại (quét QR)
      </button>
      <div id="seappPhoneUploadPanel" class="seapp-phone-panel" hidden>
        <div id="seappPhoneQr" class="seapp-qr-box"></div>
        <div id="seappPhoneMeta" class="seapp-qr-note"></div>
        <ul id="seappPhoneJobs" class="seapp-phone-jobs"></ul>
        <button id="seappPhoneStopBtn" type="button" class="seapp-clip-btn">Tắt mã QR</button>
      </div>`;
    tabUploadView.appendChild(box);

    const startBtn = box.querySelector('#seappPhoneUploadBtn');
    const panel = box.querySelector('#seappPhoneUploadPanel');
    const qrBox = box.querySelector('#seappPhoneQr');
    const meta = box.querySelector('#seappPhoneMeta');
    const jobsList = box.querySelector('#seappPhoneJobs');
    const stopBtn = box.querySelector('#seappPhoneStopBtn');
    let token = '';
    let timer = null;
    const jobs = new Map(); // job_id -> {el, done}

    function stopPolling() {
      if (timer) clearInterval(timer);
      timer = null;
    }

    function stop() {
      stopPolling();
      if (token) {
        fetch(`/api/phone-upload/${encodeURIComponent(token)}`, { method: 'DELETE' }).catch(() => {});
      }
      token = '';
      panel.hidden = true;
      startBtn.hidden = false;
    }

    function renderJob(job, progress) {
      let entry = jobs.get(job.job_id);
      if (!entry) {
        const li = document.createElement('li');
        li.className = 'seapp-phone-job';
        jobsList.appendChild(li);
        entry = { el: li, done: false };
        jobs.set(job.job_id, entry);
        showToast(`Điện thoại vừa gửi video ${job.video_id}`, 'info');
      }
      const pct = progress ? progress.percent : 0;
      const msg = progress ? progress.message : 'Đang chờ...';
      entry.el.textContent = `${job.video_id}: ${pct}% · ${msg}`;
      if (progress && !entry.done && (progress.status === 'completed' || progress.status === 'failed')) {
        entry.done = true;
        entry.el.classList.add(progress.status === 'completed' ? 'is-done' : 'is-failed');
        if (progress.status === 'completed') {
          showToast(`Đã nạp video ${job.video_id} từ điện thoại`, 'success');
          loadVideosList();
          if (typeof window.seappCheckHealth === 'function') window.seappCheckHealth();
          if (typeof window.seappInvalidateChapters === 'function') window.seappInvalidateChapters(job.video_id);
        } else {
          showToast(`Lỗi khi nạp ${job.video_id}: ${progress.message}`, 'error');
        }
      }
    }

    async function poll() {
      if (!token) return;
      try {
        const res = await fetch(`/api/phone-upload/${encodeURIComponent(token)}`);
        if (!res.ok) {
          meta.textContent = await readError(res, 'Mã QR đã hết hạn.');
          stopPolling();
          return;
        }
        const status = await res.json();
        const mins = Math.max(0, Math.ceil(status.expires_in / 60));
        meta.textContent = `Còn ${mins} phút · còn ${status.remaining}/${status.max_uploads} lượt · tối đa ${status.max_mb} MB mỗi video. Điện thoại phải dùng chung mạng Wi-Fi với máy này.`;
        for (const job of status.jobs) {
          const known = jobs.get(job.job_id);
          if (known && known.done) continue;
          const pRes = await fetch(`/api/progress/${encodeURIComponent(job.job_id)}`);
          renderJob(job, pRes.ok ? await pRes.json() : null);
        }
      } catch (e) {
        console.error('Phone upload status:', e);
      }
    }

    startBtn.addEventListener('click', async () => {
      startBtn.disabled = true;
      try {
        const res = await fetch('/api/phone-upload/session', { method: 'POST' });
        if (!res.ok) throw new Error(await readError(res, 'Không tạo được mã QR'));
        const session = await res.json();
        token = session.token;
        jobs.clear();
        jobsList.replaceChildren();
        renderQr(qrBox, session.qr_svg, session.url);
        panel.hidden = false;
        startBtn.hidden = true;
        await poll();
        stopPolling();
        timer = setInterval(poll, 2000);
      } catch (err) {
        showToast(`Lỗi: ${err.message}`, 'error');
      } finally {
        startBtn.disabled = false;
      }
    });
    stopBtn.addEventListener('click', stop);

    // Keep tracking phone uploads while the modal is open; pause polling while it is closed.
    new MutationObserver(() => {
      const isOpen = modalBackdrop.classList.contains('is-open') && !modalBackdrop.hidden;
      if (!isOpen) stopPolling();
      else if (token && !timer) timer = setInterval(poll, 2000);
    }).observe(modalBackdrop, { attributes: true, attributeFilter: ['class', 'hidden'] });
  }

})();
