import urllib.request
import json
import sys

BASE_URL = "http://127.0.0.1:9090"

def test_endpoint(name, url, method="GET", payload=None):
    try:
        data = json.dumps(payload).encode() if payload else None
        headers = {"Content-Type": "application/json"} if payload else {}
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=10) as res:
            if res.status == 200:
                print(f"[PASS] {name}")
                return True
            else:
                print(f"[FAIL] {name}: status {res.status}")
                return False
    except Exception as e:
        print(f"[FAIL] {name}: {e}")
        return False

def main():
    tests = [
        ("1. Health Endpoint", f"{BASE_URL}/api/health", "GET", None),
        ("2. Videos List Endpoint", f"{BASE_URL}/api/videos", "GET", None),
        ("3. Visual Text Search", f"{BASE_URL}/api/search", "POST", {"query": "computer", "top_k": 5}),
        ("4. OCR Search", f"{BASE_URL}/api/search", "POST", {"ocr_query": "AirPower", "top_k": 5}),
        ("5. ASR Speech Search", f"{BASE_URL}/api/search", "POST", {"asr_query": "desk", "top_k": 5}),
        ("6. Frame Text Endpoint", f"{BASE_URL}/frame-text/DEMO_1_0026", "GET", None),
        ("7. Video ASR Endpoint", f"{BASE_URL}/video-asr/DEMO_1", "GET", None),
    ]

    passed = 0
    for name, url, method, payload in tests:
        if test_endpoint(name, url, method, payload):
            passed += 1

    if passed == len(tests):
        print("All 7 retrieval endpoint tests passed!")
        sys.exit(0)
    else:
        print(f"{passed}/{len(tests)} tests passed.")
        sys.exit(1)

if __name__ == "__main__":
    main()
