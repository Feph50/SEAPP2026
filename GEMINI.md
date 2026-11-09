# SEAPP 2026 — Antigravity Agent Guidelines

See [AGENTS.md](file:///D:/SEAPP_2026_Website/AGENTS.md) for full architecture invariants.

## Quick Guardrails:
1. **No Fixed 94vh Video Modal Height**: Keep `.video-panel` with `max-height: 94vh` to avoid huge black voids.
2. **Video Controls Column Stacking**: `.video-controls` is a column flex (`flex-direction: column`) with control buttons (Row 1) and filmstrip (Row 2). Never collapse them into one horizontal row.
3. **Esc & Close Buttons**: All 9 modals must support Esc and close buttons.
4. **Cache-Busting**: Always bump `?v=...` in `index.html` after CSS/JS changes.
5. **Always Run Doctor**: `python scripts/seapp_doctor.py` must pass with 0 errors.
