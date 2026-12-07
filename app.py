import os, json, requests
from flask import Flask, request
app = Flask(__name__)
PAGE_ACCESS_TOKEN = os.environ.get("PAGE_ACCESS_TOKEN", "")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "thien123")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
SYSTEM_PROMPT = "Ban la AI tu van Cong ty Ke toan Thue 【entity-Anta¦canonical_name=Anta】. Xung em, goi khach la anh/chi. Tra loi ngan gon, co dau tieng Viet day du, lich su, chuyen nghiep. Chi gioi thieu dich vu 【entity-Anta¦canonical_name=Anta】: ke toan thue tron goi, quyet toan TNDN TNCN, GTGT, BHXH, giai the. Khong tu bao gia, khong bia thong tin. Hoi tung cau mot, khong hoi lai thong tin da co. Xin thong tin: ten, ten doanh nghiep, SDT/Zalo, dia chi/tinh-thanh, MST neu co. Xin phep chuyen cho sales khi khach dong y."
HISTORY = {}
def log(m):
    print(f"[BOT] {m}", flush=True)
def send_message(psid, text):
    url = f"https://graph.facebook.com/v18.0/me/messages?access_token={PAGE_ACCESS_TOKEN}"
    r = requests.post(url, json={"recipient": {"id": psid}, "message": {"text": text[:2000]}}, timeout=15)
    log(f"Send {r.status_code}")
def get_answer(psid, user_text):
    hist = HISTORY.get(psid, [])
    hist.append({"role": "user", "parts": [{"text": user_text}]})
    hist = hist[-10:]
    HISTORY[psid] = hist
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"
        payload = {"system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]}, "contents": hist}
        r = requests.post(url, json=payload, timeout=25)
        log(f"Gemini {r.status_code} {r.text[:500]}")
        if r.status_code == 200:
            ans = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            HISTORY[psid].append({"role": "model", "parts": [{"text": ans}]})
            return ans
        return f"Gemini loi {r.status_code}, anh kiem tra Key Gemini giup em."
    except Exception as e:
        log(f"Gemini error {e}")
        return "Gemini dang loi, anh kiem tra Key giup em."
@app.route("/", methods=["GET"])
def home():
    return "Bot Fanpage dang chay!"
@app.route("/webhook", methods=["GET"])
def verify():
    if request.args.get("hub.mode") == "subscribe" and request.args.get("hub.verify_token") == VERIFY_TOKEN:
        return request.args.get("hub.challenge"), 200
    return "Forbidden", 403
@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(force=True, silent=True) or {}
    log(f"POST {json.dumps(data, ensure_ascii=False)[:800]}")
    for entry in data.get("entry", []):
        for ev in entry.get("messaging", []):
            psid = ev.get("sender", {}).get("id")
            msg = ev.get("message", {}) or {}
            text = msg.get("text", "")
            if not text or msg.get("is_echo"):
                continue
            log(f"INCOMING {psid} {text}")
            ans = get_answer(psid, text)
            send_message(psid, ans)
    return "EVENT_RECEIVED", 200
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
