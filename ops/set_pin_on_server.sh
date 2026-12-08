#!/usr/bin/env bash
# B468 (owner 08 Dec): set / reset the mobile + 6-digit PIN directly on the server (the phone's "PIN बनाएँ" call never reached it).
# Run:  curl -fsSL https://raw.githubusercontent.com/vaishnavi596/volume-king/pilot/v1-pure-original-clone-phone-20261120/ops/set_pin_on_server.sh -o /tmp/p.sh && sudo bash /tmp/p.sh
# The mobile and PIN are typed at hidden prompts (never shown, never logged). The SSK is read from the server's private file and only sent to 127.0.0.1.
set -euo pipefail
[[ $(id -u) == 0 ]] || { echo "BLOCKED: run with sudo"; exit 1; }
SSK=/home/opc/botking-clone-v2-private/ssk
[ -r "$SSK" ] || { echo "BLOCKED: SSK file not found"; exit 1; }
PY=/usr/bin/python3.9; [ -x "$PY" ] || PY=$(command -v python3)
SSK_FILE="$SSK" "$PY" - <<'PY'
import getpass, json, os, sys, urllib.request, urllib.error
mobile = getpass.getpass("मोबाइल नंबर (10 अंक, कुछ दिखेगा नहीं): ").strip()
pin = getpass.getpass("नया 6 अंक का PIN (कुछ दिखेगा नहीं): ").strip()
pin2 = getpass.getpass("PIN फिर से: ").strip()
if pin != pin2:
    print("BLOCKED: दोनों PIN अलग हैं"); sys.exit(1)
key = open(os.environ["SSK_FILE"], "rb").read().strip().decode("ascii")
req = urllib.request.Request("http://127.0.0.1:8002/clone-v2/pin/set", data=json.dumps({"mobile": mobile, "pin": pin}).encode(),
                             headers={"Content-Type": "application/json", "X-BotKing-Key": key}, method="POST")
try:
    with urllib.request.urlopen(req, timeout=15) as r:
        out = json.loads(r.read().decode())
    print("PIN_SET_OK • मोबाइल के आख़िरी 4 अंक:", out.get("mobile_tail", "?"))
except urllib.error.HTTPError as e:
    d = ""
    try: d = json.loads(e.read().decode()).get("detail", "")
    except Exception: pass
    print("FAILED: HTTP", e.code, d)
    sys.exit(1)
except Exception as e:
    print("FAILED:", type(e).__name__)
    sys.exit(1)
PY
