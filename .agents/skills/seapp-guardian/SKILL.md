---
name: seapp-guardian
description: >-
  Specialized QA, bug-fixing, and layout integrity guardian for the SEAPP 2026 Multimodal Retrieval Website.
  Use when designing, editing, debugging, or reviewing frontend HTML/CSS/JS or backend endpoints to prevent regressions.
---

# SEAPP 2026 — Architecture & Layout Guardian

This skill enforces the architecture and design rules of the **SEAPP 2026 Multimodal Retrieval** application.
It prevents common regressions such as:
1. Video modal 0px flex collapse or excessive vertical black voids.
2. Control bar and Filmstrip horizontal squishing.
3. Button misalignment or font baseline shifting.
4. Modal Escape key / close button dismissal failure.
5. Browser CSS/JS cache staleness on localhost.

---

## 1. Golden Layout Invariants

### Video Modal (`.video-panel`)
- **Container**: `width: min(1680px, 97vw); max-width: 97vw; max-height: 94vh; display: flex; flex-direction: column; overflow: hidden;`
- **DO NOT** set a fixed `height: 94vh`. Setting fixed height forces the 16:9 player to stretch vertically, generating massive black voids above and below the video.

### Video Controls & Filmstrip (`.video-controls`, `#videoFrameStrip`)
- `.video-controls` encapsulates two rows:
  - **Row 1**: `.video-control-row` (Back, Play, Forward, Volume, Slider, Time, Rate x1, ASR). All buttons must be `height: 32px;` inline-flex centered with 16x16 SVG icons.
  - **Row 2**: `#videoFrameStrip` (Filmstrip with 16:9 thumbnail pills, full 100% width, min-height 84px).
- **DO NOT** set `.video-controls` to horizontal `display: flex; height: 52px;`. It MUST be `display: flex; flex-direction: column; gap: 8px;`.

### Modals & Esc Key
- All 9 modals MUST include `.modal-close-btn` (&times;) and respond to `Escape`.
- Test using `node scripts/test_esc_behavior.js`.

---

## 2. Diagnostics Protocol

Always run the doctor script before concluding any task:
```bash
python scripts/seapp_doctor.py
```
If CSS was modified, use `--fix` to auto-bump the cache-buster in `index.html`:
```bash
python scripts/seapp_doctor.py --fix
```
