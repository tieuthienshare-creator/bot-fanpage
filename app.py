
import os, json, requests
from flask import Flask, request, jsonify

app = Flask(__name__)
PAGE_ACCESS_TOKEN = os.environ.get("PAGE_ACCESS_TOKEN","")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN","thien123")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY","")
APPS_SCRIPT_URL = os.environ.get("APPS_SCRIPT_URL","")

def log(msg):
    print(f"[BOT] {msg}", flush=True)

def send_message(psid, text):
    if not PAGE_ACCESS_TOKEN:
        log("THIEU PAGE_ACCESS_TOKEN")
        return
    url = f"https://graph.facebook.com/v18.0/me/messages?access_token={PAGE_ACCESS_TOKEN}"
    r = requests.post(url, json={"recipient":{"id":psid},"message":{"text":text[:2000]}}, timeout=15)
    log(f"Send to {psid} status={r.status_code} body={r.text[:500]}")


def extract_customer(psid):
    # Dung Gemini trich xuat thong tin khach tu lich su
    try:
        hist = HISTORY.get(psid, [])
        if not hist: return None
        conv = "\n".join([p["parts"][0]["text"] for p in hist])
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"
        prompt = "Tu doan hoi thoai sau, trich xuat thong tin khach hang thanh JSON, khong giai thich. Chi tra ve JSON dung dinh dang: {\"ten_nguoi_lien_he\":\"...\",\"ten_doanh_nghiep\":\"...\",\"sdt\":\"...\",\"dia_chi\":\"...\",\"mst\":\"...\",\"dich_vu\":\"...\",\"van_de\":\"...\",\"ky_nam\":\"...\",\"da_xu_ly\":\"...\",\"han_gap\":\"...\",\"ket_qua_mong_muon\":\"...\",\"ho_so\":\"...\",\"thoi_gian_lien_he\":\"...\",\"dong_y_chuyen\":\"...\",\"muc_do_san_sang\":\"...\",\"sales_can_lam\":\"...\",\"ghi_chu\":\"...\"} Neu thieu thi ghi Chưa cung cấp. Doan hoi thoai:\n" + conv
        r = requests.post(url, json={"contents":[{"parts":[{"text":prompt}]}]}, timeout=20)
        if r.status_code==200:
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            # Lay JSON trong text
            import re
            m = re.search(r"\{.*\}", txt, re.DOTALL)
            if m: return json.loads(m.group(0))
    except Exception as e:
        log(f"Extract error {e}")
    return None

def get_answer(user_text):
    # 1. Thu lay tu Sheet KienThuc qua Apps Script
    try:
        if APPS_SCRIPT_URL:
            r = requests.get(APPS_SCRIPT_URL, params={"action":"ask","q":user_text}, timeout=10)
            log(f"AppsScript ask status={r.status_code} body={r.text[:500]}")
            data = r.json() if r.text.strip().startswith("{") else {}
            if data.get("answer"):
                return data["answer"]
    except Exception as e:
        log(f"AppsScript ask error: {e}")
    # 2. Thu Gemini
    try:
        if GEMINI_API_KEY:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
            r = requests.post(url, json={"contents":[{"parts":[{"text":f"Ban la tro ly Fanpage, tra loi ngan gon, than thien. Khach hoi: {user_text}"}]}]}, timeout=15)
            log(f"Gemini status={r.status_code} body={r.text[:500]}")
            if r.status_code==200:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        log(f"Gemini error: {e}")
    # 3. Fallback - luon tra loi de khong im lang
    return "Em nhan duoc tin cua anh/chi roi a. Anh/chi cho em xin ten, SDT va dia chi de em luu va tu van ky hon nhe!"

@app.route("/", methods=["GET"])
def home():
    return "Bot Fanpage dang chay!"

@app.route("/webhook", methods=["GET"])
def verify():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if mode=="subscribe" and token==VERIFY_TOKEN:
        log("Webhook verified OK")
        return challenge, 200
    log(f"Webhook verify FAIL mode={mode} token={token}")
    return "Forbidden", 403

@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(force=True, silent=True) or {}
    log(f"Webhook POST: {json.dumps(data, ensure_ascii=False)[:1000]}")
    try:
        for entry in data.get("entry", []):
            for ev in entry.get("messaging", []):
                psid = ev.get("sender", {}).get("id")
                msg = ev.get("message", {})
                text = msg.get("text","") if msg else ""
                if not text or ev.get("message", {}).get("is_echo"):
                    continue
                log(f"INCOMING psid={psid} text={text}")
                answer = get_answer(text)
                send_message(psid, answer)
                # Luu vao Sheet neu co SDT / dia chi
                try:
                    if APPS_SCRIPT_URL and ("0" in text or "dia chi" in text.lower() or "sdt" in text.lower()):
                        requests.post(APPS_SCRIPT_URL, json={"psid":psid,"text":text}, timeout=10)
                except Exception as e:
                    log(f"Save error: {e}")
    except Exception as e:
        log(f"Webhook handle error: {e}")
    return "EVENT_RECEIVED", 200

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",10000)))
