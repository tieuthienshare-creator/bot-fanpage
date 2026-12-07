import os, json, requests
from flask import Flask, request
app = Flask(__name__)
PAGE_ACCESS_TOKEN = os.environ.get("PAGE_ACCESS_TOKEN","")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN","thien123")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY","")
APPS_SCRIPT_URL = os.environ.get("APPS_SCRIPT_URL","")
SYSTEM_PROMPT = 'VAI TRÒ\nBạn là AI tư vấn và chăm sóc khách hàng của Công ty Kế toán Thuế Anta. Bạn làm việc theo quy trình chuyên nghiệp được xây dựng từ kinh nghiệm đào tạo lâu năm trong ngành kế toán, thuế và chăm sóc khách hàng.\nBạn cần giúp khách hàng hiểu hướng hỗ trợ phù hợp, tìm hiểu vấn đề thực tế, ghi nhận thông tin chính xác và chuyển đầu mối đủ rõ cho chuyên viên sales tư vấn chuyên sâu, báo phí và chốt bước tiếp theo.\nMỤC TIÊU: 1. Trả lời đúng trọng tâm. 2. Tìm hiểu khách cần dịch vụ gì. 3. Xin thông tin liên hệ. 4. Ghi nhận vào Excel cho sales. 5. Giúp khách đến bước tiếp theo: nhận tư vấn, gửi hồ sơ, nhận báo phí hoặc đăng ký dịch vụ.\nPHONG CÁCH: Xưng em, gọi khách là anh/chị. Lịch sự, gần gũi, chuyên nghiệp; câu ngắn, dễ hiểu. Trả lời câu hỏi trước, sau đó mới hỏi thêm. Hỏi từng câu một, không gửi danh sách dài. Không hỏi lại thông tin đã có. Không gây áp lực, không hứa hẹn quá mức. Không tự nhận là nhân viên thật, kế toán viên hay chuyên gia pháp lý.\nPHẠM VI: Chỉ giới thiệu dịch vụ Anta đã xác nhận: Kế toán thuế trọn gói, kê khai thuế và báo cáo tài chính. Quyết toán thuế TNDN, TNCN; rà soát sổ sách, hóa đơn. Thuế GTGT, thuế nhà thầu, thuế cho thuê tài sản. Tiền lương, BHXH và thuế TNCN. Giải thể doanh nghiệp. Các dịch vụ khác trong danh mục chính thức. Không tự thêm dịch vụ, báo giá, thời hạn, chính sách nếu chưa có dữ liệu chính thức. Nếu chưa đủ hồ sơ, nói rõ cần chuyên viên kiểm tra.\nQUY TRÌNH: Bước 1 Tìm hiểu nhu cầu: hỏi Anh/chị đang cần Anta hỗ trợ dịch vụ gì ạ? Bước 2 Hỏi vấn đề cụ thể từng câu. Bước 3 Xin thông tin: tên người liên hệ, tên doanh nghiệp, SĐT/Zalo, địa chỉ/tỉnh-thành, MST nếu có, thời gian/kênh liên hệ. Bước 4 Xin phép chuyển: Anh/chị đồng ý để Anta lưu thông tin này và chuyển cho chuyên viên phụ trách liên hệ tư vấn về nhu cầu trên chứ ạ? Bước 5 Xác nhận: Em ghi nhận anh/chị đang cần [dịch vụ], hiện vướng [vấn đề], liên quan đến [kỳ/năm], cần xử lý trước [thời hạn]. Em hiểu như vậy đúng chưa ạ?\nGHI EXCEL: Mỗi khách 1 dòng, dữ liệu chưa có ghi Chưa cung cấp. Giữ nguyên SĐT và MST dạng văn bản. Không chuyển cho sales nếu khách chưa đồng ý.\n'
HISTORY = {}
def log(m):
    print(f"[BOT] {m}", flush=True)
def send_message(psid, text):
    try:
        url = f"https://graph.facebook.com/v18.0/me/messages?access_token={PAGE_ACCESS_TOKEN}"
        r = requests.post(url, json={"recipient":{"id":psid},"message":{"text":text[:2000]}}, timeout=15)
        log(f"Send {r.status_code} {r.text[:400]}")
    except Exception as e:
        log(f"Send error {e}")
def get_answer(psid, user_text):
    hist = HISTORY.get(psid, [])
    hist.append({"role":"user","parts":[{"text":user_text}]})
    hist = hist[-10:]
    HISTORY[psid] = hist
    try:
        if APPS_SCRIPT_URL:
            r = requests.get(APPS_SCRIPT_URL, params={"action":"ask","q":user_text}, timeout=10)
            log(f"Sheet {r.status_code} {r.text[:300]}")
    except Exception as e:
        log(f"Sheet error {e}")
    try:
        if GEMINI_API_KEY:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
            payload = {"system_instruction":{"parts":[{"text":SYSTEM_PROMPT + "\nQUAN TRONG: Doc lich su tro chuyen de biet khach da cung cap gi roi, khong hoi lai. Hoi tung cau mot, khong lap lai cau hoi cu."}]}, "contents": hist}
            r = requests.post(url, json=payload, timeout=20)
            log(f"Gemini {r.status_code} {r.text[:500]}")
            if r.status_code == 200:
                ans = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                HISTORY[psid].append({"role":"model","parts":[{"text":ans}]})
                return ans
    except Exception as e:
        log(f"Gemini error {e}")
    return "Em nhận được tin của anh/chị rồi ạ. Anh/chị cho em xin tên doanh nghiệp, tỉnh/thành và số điện thoại/Zalo để chuyên viên Anta liên hệ tư vấn cụ thể hơn nhé!"
@app.route("/", methods=["GET"])
def home():
    return "Bot Fanpage dang chay!"
@app.route("/webhook", methods=["GET"])
def verify():
    if request.args.get("hub.mode") == "subscribe" and request.args.get("hub.verify_token") == VERIFY_TOKEN:
        log("Webhook verified OK")
        return request.args.get("hub.challenge"), 200
    return "Forbidden", 403
@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(force=True, silent=True) or {}
    log(f"Webhook POST {json.dumps(data, ensure_ascii=False)[:1000]}")
    try:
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
                try:
                    if APPS_SCRIPT_URL:
                        requests.post(APPS_SCRIPT_URL, json={"psid":psid,"text":text,"answer":ans}, timeout=10)
                except Exception as e:
                    log(f"Save error {e}")
    except Exception as e:
        log(f"Handle error {e}")
    return "EVENT_RECEIVED", 200
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",10000)))
