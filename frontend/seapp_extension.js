/**
 * SEAPP 2026 UI/UX Extension JavaScript
 * Real-time Video Ingestion, Live Stepper, Milvus Status, and Jump-to-Timestamp
 */

(function () {
  'use strict';

  document.addEventListener('DOMContentLoaded', () => {
    initDemoMode();
    initMilvusHealthCheck();
    initUploadModal();
    initTimestampSync();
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

        if (!res.ok) throw new Error('Upload thất bại');
        const data = await res.json();
        const jobId = data.job_id;

        // Poll progress
        pollInterval = setInterval(async () => {
          try {
            const pRes = await fetch(`/api/progress/${jobId}`);
            if (!pRes.ok) return;
            const progress = await pRes.json();

            updateStepperUI(progress.step, progress.percent, progress.message);

            if (progress.status === 'completed' || progress.percent >= 100) {
              clearInterval(pollInterval);
              submitBtn.disabled = false;
              loadVideosList();
              if (typeof window.seappCheckHealth === 'function') window.seappCheckHealth();
              showToast(`Đã nạp video ${progress.video_id}`, 'success');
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
    const box = document.createElement('section');
    box.className = 'seapp-demo-samples';
    box.setAttribute('aria-label', 'Câu hỏi mẫu');
    const title = document.createElement('div');
    title.className = 'seapp-demo-samples-title';
    title.textContent = 'Thử ngay';
    box.appendChild(title);
    const list = document.createElement('div');
    list.className = 'seapp-demo-samples-list';
    DEMO_SAMPLES.forEach((sample) => {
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

})();
