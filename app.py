import os, json, re, datetime, requests
from flask import Flask, request
import google.generativeai as genai

app = Flask(__name__)
PAGE_ACCESS_TOKEN = os.environ.get("PAGE_ACCESS_TOKEN")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "thien123")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
APPS_SCRIPT_URL = os.environ.get("APPS_SCRIPT_URL")  # Link /exec cua Apps Script

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-2.0-flash")

def get_knowledge():
    try:
        res = requests.get(APPS_SCRIPT_URL, timeout=10).json()
        text = ""
        for r in res:
            text += f"- Hỏi: {r.get('cau_hoi')} -> Đáp: {r.get('cau_tra_loi')}\n"
        return text
    except:
        return ""

def send_message(psid, text):
    url = f"https://graph.facebook.com/v21.0/me/messages?access_token={PAGE_ACCESS_TOKEN}"
    requests.post(url, json={"recipient": {"id": psid}, "message": {"text": text}})

@app.route("/webhook", methods=["GET"])
def verify():
    if request.args.get("hub.verify_token") == VERIFY_TOKEN:
        return request.args.get("hub.challenge")
    return "Sai Verify Token", 403

@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json()
    if data.get("object") == "page":
        for entry in data.get("entry", []):
            for event in entry.get("messaging", []):
                psid = event["sender"]["id"]
                if "message" in event and "text" in event["message"]:
                    handle_message(psid, event["message"]["text"])
    return "OK", 200

def handle_message(psid, user_text):
    kb = get_knowledge()
    phone_m = re.search(r"(0\d{9,10})", user_text)
    phone = phone_m.group(1) if phone_m else ""
    prompt = f"""
Bạn là nhân viên tư vấn Fanpage, trả lời tiếng Việt, thân thiện, ngắn gọn.
KIẾN THỨC SHOP:
{kb}
TIN NHẮN KHÁCH: {user_text}
NHIỆM VỤ:
1. Trả lời dựa trên KIẾN THỨC SHOP. Nếu không có, nói: "Để em kiểm tra lại và báo anh/chị nhé" - không bịa.
2. Nếu khách chưa cho đủ Tên/SĐT/Địa chỉ, hỏi thêm 1 thông tin còn thiếu.
3. Trả về JSON: {{"reply": "...", "name": "", "phone": "{phone}", "address": "", "need": "", "is_full": true/false}}
Chỉ trả JSON.
"""
    res = model.generate_content(prompt)
    try:
        clean = res.text.replace("```json","").replace("```","").strip()
        result = json.loads(clean)
    except:
        result = {"reply": "Em chưa rõ ý anh/chị, anh/chị nói lại giúp em nhé", "is_full": False}
    if result.get("is_full"):
        now = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
        requests.post(APPS_SCRIPT_URL, json={"thoi_gian": now, "psid": psid, "ten": result.get("name",""), "sdt": result.get("phone",""), "dia_chi": result.get("address",""), "nhu_cau": result.get("need","")})
        send_message(psid, "Em đã lưu thông tin của anh/chị rồi ạ, bên em sẽ liên hệ lại để xác nhận ạ.")
    else:
        send_message(psid, result.get("reply",""))

@app.route("/", methods=["GET"])
def home():
    return "Bot Fanpage dang chay!"

if __name__ == "__main__":
    app.run(port=5000)
