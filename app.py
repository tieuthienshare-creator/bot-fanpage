import os, json, re, requests
from flask import Flask, request
app = Flask(__name__)
PAGE_ACCESS_TOKEN = os.environ.get("PAGE_ACCESS_TOKEN", "")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "thien123")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
APPS_SCRIPT_URL = os.environ.get("APPS_SCRIPT_URL", "")
MODEL = "gemini-3.5-flash-lite"
SYSTEM_PROMPT = """Ban la AI tu van Cong ty Ke toan Thue Anta. Xung em, goi khach la anh/chi.
Tra loi NGAN GON, co dau tieng Viet day du, lich su, chuyen nghiep.
CHI gioi thieu dich vu Anta: ke toan thue tron goi, ke khai thue, bao cao tai chinh, quyet toan TNDN/TNCN, ra soat so sach/hoa don, GTGT, thue nha thau, thue cho thue tai san, tien luong BHXH thue TNCN, giai the doanh nghiep.
KHONG tu bao gia, KHONG bia thong tin, KHONG hua hen. Neu chua du ho so, noi chuyen vien can kiem tra.
Hoi TUNG CAU MOT, KHONG hoi don dap, KHONG hoi lai thong tin khach da cung cap.
QUAN TRONG NHAT - TU DUY SUA LOI:
- Neu khach noi nham roi sua lai, phai lay thong tin MOI NHAT, bo thong tin cu. Vi du: khach noi 'o hai phong' roi noi 'anh nham, anh o ha noi' -> dia chi la HA NOI, khong phai hai phong.
- Neu khach cung cap nhieu thong tin trong 1 tin (ten, SDT, dia chi), phai tach ra va luu het, KHONG hoi lai nhung cai da co.
- Luon doc lai lich su tro chuyen truoc khi tra loi, dung lap lai cau hoi.
Thu tu hoi: ten nguoi lien he -> ten doanh nghiep -> SDT/Zalo -> dia chi/tinh-thanh -> MST (neu co) -> dich vu can -> van de gap -> ky/nam -> da xu ly den dau -> han gap -> ket qua mong muon -> ho so co -> thoi gian lien he thuan tien -> xin phep chuyen cho sales khi khach dong y.
"""
HISTORY = {}
def log(m): print(f"[BOT] {m}", flush=True)
def send_message(psid, text):
    url = f"https://graph.facebook.com/v18.0/me/messages?access_token={PAGE_ACCESS_TOKEN}"
    r = requests.post(url, json={"recipient":{"id":psid},"message":{"text":text[:2000]}}, timeout=15)
    log(f"Send {r.status_code}")
def gemini_call(contents, system=None):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={GEMINI_API_KEY}"
    payload = {"contents": contents}
    if system: payload["system_instruction"] = {"parts":[{"text":system}]}
    r = requests.post(url, json=payload, timeout=25)
    log(f"Gemini {r.status_code} {r.text[:600]}")
    if r.status_code==200:
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    return None
def get_answer(psid, user_text):
    hist = HISTORY.get(psid, [])
    hist.append({"role":"user","parts":[{"text":user_text}]})
    hist = hist[-12:]
    HISTORY[psid]=hist
    ans = gemini_call(hist, SYSTEM_PROMPT)
    if ans:
        HISTORY[psid].append({"role":"model","parts":[{"text":ans}]})
        return ans
    # KHONG DUNG CAU SAN CO - bao loi that
    return "Gemini dang loi, anh kiem tra Key Gemini giup em a."
def extract_customer(psid):
    try:
        hist = HISTORY.get(psid, [])
        conv = "\n".join([p["parts"][0]["text"] for p in hist])
        prompt = "Tu doan hoi thoai sau, trich xuat JSON, chi tra ve JSON dung dinh dang: {\"ten_nguoi_lien_he\":\"...\",\"ten_doanh_nghiep\":\"...\",\"sdt\":\"...\",\"dia_chi\":\"...\",\"mst\":\"...\",\"dich_vu\":\"...\",\"van_de\":\"...\",\"ky_nam\":\"...\",\"da_xu_ly\":\"...\",\"han_gap\":\"...\",\"ket_qua_mong_muon\":\"...\",\"ho_so\":\"...\",\"thoi_gian_lien_he\":\"...\",\"dong_y_chuyen\":\"...\",\"muc_do_san_sang\":\"...\",\"sales_can_lam\":\"...\",\"ghi_chu\":\"...\"} Neu thieu thi ghi Chua cung cap. QUAN TRONG: neu khach sua loi (vi du noi hai phong roi sua thanh ha noi) thi lay thong tin MOI NHAT, bo cai cu. Doan hoi thoai:\n"+conv
        txt = gemini_call([{"parts":[{"text":prompt}]}])
        if txt:
            m = re.search(r"\{.*\}", txt, re.DOTALL)
            if m: return json.loads(m.group(0))
    except Exception as e: log(f"Extract error {e}")
    return None
@app.route("/", methods=["GET"])
def home(): return "Bot Fanpage dang chay!"
@app.route("/webhook", methods=["GET"])
def verify():
    if request.args.get("hub.mode")=="subscribe" and request.args.get("hub.verify_token")==VERIFY_TOKEN:
        return request.args.get("hub.challenge"),200
    return "Forbidden",403
@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(force=True, silent=True) or {}
    log(f"POST {json.dumps(data, ensure_ascii=False)[:800]}")
    for entry in data.get("entry", []):
        for ev in entry.get("messaging", []):
            psid = ev.get("sender", {}).get("id")
            msg = ev.get("message", {}) or {}
            text = msg.get("text","")
            if not text or msg.get("is_echo"): continue
            log(f"INCOMING {psid} {text}")
            ans = get_answer(psid, text)
            send_message(psid, ans)
            if APPS_SCRIPT_URL:
                try:
                    cust = extract_customer(psid)
                    requests.post(APPS_SCRIPT_URL, json={"psid":psid,"text":text,"answer":ans,"customer":cust}, timeout=10)
                except Exception as e: log(f"Sheet error {e}")
    return "EVENT_RECEIVED",200
if __name__=="__main__": app.run(host="0.0.0.0", port=int(os.environ.get("PORT",10000)))
