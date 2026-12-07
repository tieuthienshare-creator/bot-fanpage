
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
    hist = HISTORY.get(psid, [])
    hist.append({"role":"user","parts":[{"text":user_text}]})
    hist = hist[-10:]
    HISTORY[psid] = hist
    # CHI DUNG GEMINI - KHONG DUNG CAU SAN CO, KHONG DUNG SHEET
    try:
        if not GEMINI_API_KEY:
            log("GEMINI_API_KEY TRONG - CHUA CO KEY")
            return "Em chưa kết nối được Gemini, anh kiểm tra lại Key Gemini trong Render giúp em ạ."
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {"system_instruction":{"parts":[{"text":SYSTEM_PROMPT + "\nQUAN TRONG: Tra loi bang Gemini, dua tren lich su tro chuyen, khong dung cau mau. Hoi tung cau mot."}]}, "contents": hist}
        r = requests.post(url, json=payload, timeout=25)
        log(f"Gemini {r.status_code} {r.text[:800]}")
        if r.status_code == 200:
            ans = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            HISTORY[psid].append({"role":"model","parts":[{"text":ans}]})
            return ans
        else:
            # Bao loi that, khong dung cau san co
            return f"Gemini đang lỗi (mã {r.status_code}), anh kiểm tra lại Key Gemini trong Render giúp em ạ. Lỗi: {r.text[:200]}"
    except Exception as e:
        log(f"Gemini error {e}")
        return f"Gemini đang lỗi: {e}. Anh kiểm tra lại Key Gemini giúp em ạ."


