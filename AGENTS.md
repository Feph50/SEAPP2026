# SEAPP 2026 — Project Rules & Architecture Invariants

> **CRITICAL GUIDELINES FOR ANY AI ASSISTANT WORKING ON THIS CODEBASE**
> Read and strictly follow these invariants before modifying any frontend or backend code.

---

## 1. Frontend Layout & Video Player Invariants (DO NOT BREAK)

### A. Video Modal Layout (`#videoModal`, `.video-panel`)
- **NEVER set a rigid `height: 94vh` or fixed pixel height on `.video-panel`**:
  - Setting a fixed height stretches the video container vertically, leaving giant black empty spaces above and below 16:9 video content.
  - `.video-panel` must ALWAYS use `max-height: 94vh; display: flex; flex-direction: column; overflow: hidden;` so it hugs the natural aspect ratio of the video while fitting comfortably inside the viewport.
- **Video Playback Row & ASR Panel**:
  - `.video-shell` must have `min-height: 380px; max-height: min(65vh, calc(94vh - 200px)); overflow: hidden;`.
  - `video.modal-video` must use `max-width: 100%; max-height: min(65vh, calc(94vh - 200px)); object-fit: contain; display: block;`.
  - When ASR panel (`#videoFrameTextPanel`) is visible, `.video-playback-row` splits into video on the left and transcript on the right via CSS grid.

### B. Video Controls & Filmstrip Stacking (`.video-controls`, `#videoFrameStrip`)
- **NEVER set `.video-controls` to horizontal `display: flex; height: 52px;`**:
  - In `index.html`, `.video-controls` contains BOTH `.video-control-row` (Row 1) AND `#videoFrameStrip` (Row 2).
  - Setting horizontal flex causes the control buttons and the filmstrip thumbnails to be crammed side-by-side into a single squeezed line!
  - `.video-controls` MUST ALWAYS be `display: flex; flex-direction: column; gap: 8px; padding: 10px 16px 12px;`.
  - Row 1: `.video-control-row` (full width, 32px height).
  - Row 2: `#videoFrameStrip` (full width, `min-height: 84px;`, with `border-top: 1px solid var(--line);`).

### C. Button Alignment & Icons
- All control buttons (`#videoBackBtn`, `#videoPlayBtn`, `#videoForwardBtn`, `#videoVolumeBtn`, `#videoSpeedBtn`, `#videoTextToggleBtn`):
  - Height: strictly `32px;`
  - Display: `inline-flex; align-items: center; justify-content: center;`
  - Box-sizing: `border-box;`
  - Icons: Use clean inline SVG chevrons (`16x16`). NEVER use unicode text glyphs like `‹` or `›` as font baselines shift on Windows.

---

## 2. Modal & Escape Key Invariants
- All 9 modals in the system (`#uploadVideoModal`, `#quickNoteModal`, `#shortcutsModal`, `#logModal`, `#timingModal`, `#imageModal`, `#shotOverviewModal`, `#frameOverviewModal`, `#videoModal`):
  - Must each contain an accessible close button (`.modal-close-btn` with `&times;`).
  - Must close immediately when the user presses `Esc` or clicks the close button.
  - Must step back hierarchically if multiple modals are nested.

---

## 3. Cache-Busting Rule
- Browsers aggressively cache CSS and JS files on `localhost`.
- **MANDATORY**: Whenever you edit `frontend/styles.css` or `frontend/app.js`, you MUST update the query string version in `frontend/index.html` (e.g. `styles.css?v=YYYYMMDD-...`).

---

## 4. Architecture Separation (Milvus vs Frontend)
- **Milvus** is purely a Vector Database running on port `19530` for vector embeddings (MetaCLIP-2, PP-OCRv6, ChunkFormer ASR).
- Milvus has ZERO influence on HTML/CSS layouts, borders, or button positions.
- Layout issues are ALWAYS 100% frontend CSS/HTML concerns.

---

## 5. Verification Protocol
After making ANY modification to frontend or backend code, you MUST run:
```bash
python scripts/seapp_doctor.py
```
Ensure all diagnostic checks pass before reporting completion to the user.
