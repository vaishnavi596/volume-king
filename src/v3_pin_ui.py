"""B290 mobile + PIN login helpers for the MASTER screen (pure text/validation; no UI, no network)."""


def digits(value):
    return "".join(ch for ch in str(value or "") if ch.isdigit())


def mobile_ok(value):
    d = digits(value)
    if len(d) > 10 and d.startswith("91"):
        d = d[2:]
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    return len(d) == 10


def check_inputs(mobile, pin):
    """None when fine, else the Hindi reason shown under the login fields."""
    if not mobile_ok(mobile):
        return "मोबाइल नंबर 10 अंक का डालें"
    p = str(pin or "").strip()
    if len(p) != 6 or not p.isdigit():
        return "पिन ठीक 6 अंक का हो"
    return None


def why(res, setting=False):
    r = str((res or {}).get("reason", ""))
    d = str((res or {}).get("detail", ""))
    if setting and r in ("HTTP_401", "HTTP_403"):
        return "Server access key (SSK) ग़लत या अधूरी है — ऊपर की SSK जाँचें (पिन से जुड़ा हो तो SSK ख़ाली करके फिर डालें)"
    if r == "HTTP_403":
        return "मोबाइल या पिन ग़लत"
    if r == "HTTP_429":
        mins = "".join(ch for ch in d if ch.isdigit())
        return "बहुत ग़लत कोशिशें — %s मिनट बाद फिर कोशिश करें" % mins if mins else "बहुत ग़लत कोशिशें — कुछ देर रुकें"
    if r == "HTTP_422":
        if "easy" in d:
            return "पिन बहुत आसान है (111111, 123456 जैसा नहीं चलेगा)"
        if "limit" in d:
            return "सर्वर पर इतने नंबर पहले से जुड़े हैं (अधिकतम 3)"
        return "मोबाइल 10 अंक और पिन ठीक 6 अंक का हो"
    if r == "DISCONNECTED":
        return "सर्वर का पता नहीं मिला"
    code = (" (कोड: %s%s)" % (r, (" • " + d) if d else "")) if r else ""
    return "सर्वर नहीं मिला — नेटवर्क देखें" + code   # B473: the real reason is shown, no more guessing
