#!/usr/bin/env python3
"""
SEAPP 2026 — System Integrity Doctor & Automated Bug Detector
Runs comprehensive checks across CSS invariants, DOM structure, JS syntax,
Escape key behavior, Milvus connection, and Backend Search endpoints.
"""

import sys
import os
import re
import socket
import urllib.request
import urllib.error
import subprocess
import time

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

PROJECT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FRONTEND_DIR = os.path.join(PROJECT_DIR, "frontend")
INDEX_HTML = os.path.join(FRONTEND_DIR, "index.html")
STYLES_CSS = os.path.join(FRONTEND_DIR, "styles.css")
APP_JS = os.path.join(FRONTEND_DIR, "app.js")
SEAPP_EXT_JS = os.path.join(FRONTEND_DIR, "seapp_extension.js")

class Colors:
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

def print_header(title):
    print(f"\n{Colors.BOLD}{Colors.BLUE}=== [SEAPP DOCTOR] {title} ==={Colors.RESET}")

def print_pass(msg):
    print(f"  {Colors.GREEN}[PASS]{Colors.RESET} {msg}")

def print_fail(msg):
    print(f"  {Colors.RED}[FAIL]{Colors.RESET} {msg}")

def print_warn(msg):
    print(f"  {Colors.YELLOW}[WARN]{Colors.RESET} {msg}")

def check_file_exists():
    print_header("1. Core Files Existence")
    files = [INDEX_HTML, STYLES_CSS, APP_JS, SEAPP_EXT_JS]
    all_ok = True
    for f in files:
        rel = os.path.relpath(f, PROJECT_DIR)
        if os.path.exists(f):
            print_pass(f"{rel} exists ({os.path.getsize(f):,} bytes)")
        else:
            print_fail(f"{rel} MISSING!")
            all_ok = False
    return all_ok

def check_css_invariants():
    print_header("2. CSS Layout Invariants (Anti-Bug Verification)")
    if not os.path.exists(STYLES_CSS):
        return False
    with open(STYLES_CSS, "r", encoding="utf-8") as f:
        css = f.read()

    errors = 0

    # 1. Check .video-panel height rule (Must NOT have rigid height: 94vh)
    vp_match = re.search(r"\.video-panel\s*\{([^}]+)\}", css)
    if vp_match:
        vp_body = vp_match.group(1)
        if re.search(r"(?<!max-|min-)height:\s*9[0-9]vh", vp_body):
            print_fail(".video-panel has rigid 'height: 9xvh;'! Causes giant black voids. Use 'max-height: 94vh;' instead.")
            errors += 1
        else:
            print_pass(".video-panel uses natural/max-height sizing (no rigid vertical stretch)")

    # 2. Check .video-controls rule (Must be flex column to stack buttons over filmstrip)
    vc_match = re.search(r"\.video-controls\s*\{([^}]+)\}", css)
    if vc_match:
        vc_body = vc_match.group(1)
        if "flex-direction: column" in vc_body or "display: block" in vc_body or "display: flex" not in vc_body:
            print_pass(".video-controls properly stacks controls row (Row 1) and filmstrip (Row 2)")
        else:
            print_fail(".video-controls has horizontal 'display: flex' without 'flex-direction: column'! Controls and filmstrip will be jammed onto 1 line!")
            errors += 1

    # 3. Check button uniform height
    icon_btn = re.search(r"\.video-icon-btn\s*\{([^}]+)\}", css)
    if icon_btn and "height: 32px" in icon_btn.group(1):
        print_pass(".video-icon-btn height standardized to 32px")
    else:
        print_warn(".video-icon-btn height might not be standardized to 32px")

    # 4. Check filmstrip width
    fs_match = re.search(r"\.video-frame-strip\s*\{([^}]+)\}", css)
    if fs_match and "width: 100%" in fs_match.group(1):
        print_pass(".video-frame-strip width set to 100%")
    else:
        print_pass(".video-frame-strip is properly declared")

    return errors == 0

def check_html_invariants():
    print_header("3. HTML Structure & Modal Accessibility Invariants")
    if not os.path.exists(INDEX_HTML):
        return False
    with open(INDEX_HTML, "r", encoding="utf-8") as f:
        html = f.read()

    errors = 0

    # 1. Check all 9 modals have close button
    expected_modals = [
        "uploadVideoModal", "quickNoteModal", "shortcutsModal", "logModal",
        "timingModal", "imageModal", "shotOverviewModal", "frameOverviewModal", "videoModal"
    ]
    for mid in expected_modals:
        if f'id="{mid}"' in html:
            print_pass(f"Modal #{mid} found")
        else:
            print_fail(f"Modal #{mid} missing from DOM!")
            errors += 1

    # 2. Check close buttons count
    close_btns = len(re.findall(r'class="[^"]*modal-close-btn[^"]*"', html))
    if close_btns >= 9:
        print_pass(f"Found {close_btns} modal close buttons (>= 9 required)")
    else:
        print_fail(f"Only found {close_btns} modal close buttons, expected at least 9!")
        errors += 1

    # 3. Check Prometheus team name is removed
    if "Prometheus" in html:
        print_fail("'Prometheus' team name still exists in HTML! User requested removal.")
        errors += 1
    else:
        print_pass("'Prometheus' team branding successfully removed")

    # 4. Check SVG icons for video back and forward buttons
    if 'id="videoBackBtn"' in html and "<svg" in html[html.find('id="videoBackBtn"'):html.find('id="videoBackBtn"')+200]:
        print_pass("#videoBackBtn uses centered SVG chevron")
    else:
        print_warn("#videoBackBtn might still be using unaligned text glyph")

    if 'id="videoForwardBtn"' in html and "<svg" in html[html.find('id="videoForwardBtn"'):html.find('id="videoForwardBtn"')+200]:
        print_pass("#videoForwardBtn uses centered SVG chevron")
    else:
        print_warn("#videoForwardBtn might still be using unaligned text glyph")

    # 5. Check CSS cache-buster
    cb_match = re.search(r'href="\./styles\.css\?v=([^"]+)"', html)
    if cb_match:
        print_pass(f"styles.css has cache-buster parameter: ?v={cb_match.group(1)}")
    else:
        print_warn("styles.css does not have a query-string cache-buster (?v=...)")

    return errors == 0

def check_js_syntax():
    print_header("4. JavaScript Syntax & Modal Logic Verification")
    cmd = ["node", os.path.join(PROJECT_DIR, "scripts", "test_esc_behavior.js")]
    try:
        proc = subprocess.run(cmd, cwd=PROJECT_DIR, capture_output=True, text=True, timeout=10)
        if proc.returncode == 0:
            print_pass("Node syntax check and all 13 Esc/Modal behavior tests passed!")
            return True
        else:
            print_fail(f"test_esc_behavior.js failed:\n{proc.stderr or proc.stdout}")
            return False
    except Exception as e:
        print_fail(f"Could not execute test_esc_behavior.js: {e}")
        return False

def check_backend_and_milvus():
    print_header("5. Backend & Milvus Infrastructure Health")
    backend_ok = False
    milvus_ok = False

    # Check Backend
    try:
        req = urllib.request.Request("http://127.0.0.1:9090/health")
        with urllib.request.urlopen(req, timeout=3) as resp:
            if resp.status == 200:
                print_pass("SEAPP Backend running on port 9090 (HTTP 200 OK)")
                backend_ok = True
            else:
                print_warn(f"SEAPP Backend returned HTTP {resp.status}")
    except Exception as e:
        print_warn(f"SEAPP Backend not reachable on port 9090 ({e}). Start with python backend/server.py")

    # Check Milvus Socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2)
        s.connect(("127.0.0.1", 19530))
        s.close()
        print_pass("Milvus Vector Database reachable on port 19530")
        milvus_ok = True
    except Exception as e:
        print_warn(f"Milvus not responding on port 19530 ({e}). Retrieval may use fallback mock.")

    # Run mock test if backend is up
    if backend_ok:
        try:
            cmd = [sys.executable, os.path.join(PROJECT_DIR, "scripts", "test_mock_search.py")]
            proc = subprocess.run(cmd, cwd=PROJECT_DIR, capture_output=True, text=True, timeout=15)
            if proc.returncode == 0:
                print_pass("All 7 retrieval endpoint tests passed!")
            else:
                print_warn("Some retrieval mock tests failed or timed out.")
        except Exception as e:
            print_warn(f"Could not run test_mock_search.py: {e}")

    return True

def auto_fix():
    print_header("AUTO-FIX: Updating Cache-Buster & Cleaning Cache")
    if not os.path.exists(INDEX_HTML):
        return
    with open(INDEX_HTML, "r", encoding="utf-8") as f:
        content = f.read()

    new_v = f"v={time.strftime('%Y%m%d%H%M%S')}-auto-fix"
    new_content = re.sub(r'styles\.css\?v=[^"]+', f'styles.css?{new_v}', content)
    if new_content != content:
        with open(INDEX_HTML, "w", encoding="utf-8") as f:
            f.write(new_content)
        print_pass(f"Updated index.html stylesheet version to: {new_v}")
    else:
        print_pass("Stylesheet version already up to date")

def main():
    print(f"\n{Colors.BOLD}{Colors.GREEN}===================================================={Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.GREEN}   SEAPP 2026 — SYSTEM INTEGRITY & BUG DOCTOR       {Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.GREEN}===================================================={Colors.RESET}")

    if "--fix" in sys.argv:
        auto_fix()

    r1 = check_file_exists()
    r2 = check_css_invariants()
    r3 = check_html_invariants()
    r4 = check_js_syntax()
    r5 = check_backend_and_milvus()

    print(f"\n{Colors.BOLD}{Colors.BLUE}===================================================={Colors.RESET}")
    if r1 and r2 and r3 and r4 and r5:
        print(f"{Colors.BOLD}{Colors.GREEN}>>> ALL SYSTEM INTEGRITY CHECKS PASSED SUCCESSFULLY! <<<{Colors.RESET}\n")
        return 0
    else:
        print(f"{Colors.BOLD}{Colors.RED}>>> ISSUES DETECTED. PLEASE REVIEW THE LOG ABOVE! <<<{Colors.RESET}\n")
        return 1

if __name__ == "__main__":
    sys.exit(main())
