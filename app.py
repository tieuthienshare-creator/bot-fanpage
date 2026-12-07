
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

def get_answer(psid, user_text):
    # Lich su cua khach nay
    hist = HISTORY.get(psid, [])
    hist.append({"role":"user","parts":[{"text":user_text}]})
    # Giu 10 tin gan nhat
    hist = hist[-10:]
    HISTORY[psid] = hist
    # 1. KienThuc - chi khi khop chinh xac, khong khop mo
    try:
        if APPS_SCRIPT_URL:
            r = requests.get(APPS_SCRIPT_URL, params={"action":"ask","q":user_text}, timeout=10)
            log(f"AppsScript ask {r.status_code} {r.text[:400]}")
            d = r.json() if r.text.strip().startswith("{") else {}
            # Chi dung KienThuc neu cau hoi khop gan dung, neu khong thi de Gemini tra loi
            if d.get("answer") and len(d.get("answer",""))>10 and len(user_text)<60:
                # Neu cau tra loi tu Sheet qua ngan hoac trung lap thi bo qua
                pass
    except Exception as e: log(f"AppsScript error {e}")
    # 2. Gemini voi lich su + System Prompt Anta
    try:
        if GEMINI_API_KEY:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
            # Them huong dan nho lich su
            contents = hist.copy()
            payload = {"system_instruction":{"parts":[{"text":SYSTEM_PROMPT + "\n\nQUAN TRONG: Ban dang chat voi 1 khach cu the. Hay doc lich su tro chuyen tren de biet khach da cung cap thong tin gi roi, khong hoi lai thong tin da co. Hoi tung cau mot, khong lap lai cau hoi cu."}]}, "contents":contents}
            r = requests.post(url, json=payload, timeout=20)
            log(f"Gemini {r.status_code} {r.text[:600]}")
            if r.status_code==200:
                ans = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                HISTORY[psid].append({"role":"model","parts":[{"text":ans}]})
                return ans
    except Exception as e: log(f"Gemini error {e}")
    return "Em nhận được tin của anh/chị rồi ạ. Anh/chị cho em xin tên doanh nghiệp, tỉnh/thành và số điện thoại/Zalo để chuyên viên Anta liên hệ tư vấn cụ thể hơn nhé!"


