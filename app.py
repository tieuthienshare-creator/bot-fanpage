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
def is_junk(text):
    t = text.strip().lower()
    # Tin chao hoi / go linh tinh - khong co thong tin khach
    junk = ["hi","hello","hey","hi hi","chao","chào","alo","ok","ok ok","test","test bot","1","2",".","...","kokokokok","haha","kkk", "ahihi"]
    if t in junk: return True
    if len(t) < 3: return True
    # Toan ky tu lap lai nhu kokokokok, aaaaaa
    import re as _re
    if _re.fullmatch(r"(.)\1{3,}", t): return True
    if _re.fullmatch(r"(ko|ha|hi|ok|haha)(\1|\s)*", t): return True
    return False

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
    # Tin rac van phai tra loi, khong duoc im lang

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
def clean_phone(s):
    if not s: return ""
    digits = re.sub(r"\D", "", str(s))
    # Lay so 10 so bat dau 0, hoac 84 + 9 so
    m = re.findall(r"(?:84|0)\d{9}", digits)
    if m: 
        p = m[-1]
        if p.startswith("84"): p = "0"+p[2:]
        return p
    return ""
def clean_mst(s):
    if not s: return ""
    digits = re.sub(r"\D", "", str(s))
    m = re.findall(r"\d{10}(?:-\d{3})?", digits)
    if m: return m[-1]
    return ""
def extract_customer(psid):
    try:
        hist = HISTORY.get(psid, [])
        conv = "\n".join([("Khach: " if p.get("role")=="user" else "Bot: ")+p["parts"][0]["text"] for p in hist])
        prompt = """Ban la chuyen gia trich xuat thong tin khach hang. Tu doan hoi thoai, tra ve CHI JSON, khong giai thich.
Quy tac phan biet, phai tuan thu:
- ten_nguoi_lien_he: ten rieng cua nguoi dang nhan. Vi du: "thien", "anh la Thien", "ten em la Thien" -> "Thien". KHONG lay ten doanh nghiep lam ten nguoi. Neu khach chi noi "milo" ma khong ro la ten nguoi hay ten cong ty thi de vao ten_doanh_nghiep, ten_nguoi_lien_he la Chua cung cap.
- ten_doanh_nghiep: ten cong ty, shop, ho kinh doanh. Vi du: "milo", "cty milo", "doanh nghiep cua anh la milo" -> "milo".
- sdt: CHUOI 10 SO, bat dau bang 0, vi du 0346918630. Tim trong toan bo doan hoi thoai. Neu khach noi "0346918630 118 da nang" thi sdt la 0346918630, KHONG lay 118.
- dia_chi: dia chi / tinh-thanh. Vi du: "118 da nang hai phong", "anh o ha noi", "ha noi" -> lay phan dia chi. QUAN TRONG: neu khach sua loi: "anh nham, khong o hai phong ma o ha noi" -> dia_chi la "ha noi", BO hai phong. Luon lay dia chi MOI NHAT.
- mst: chuoi 10 so hoac 10-3 so, vi du 0102183722020. KHONG nham voi SDT. SDT bat dau 03/04/05/07/08/09, MST thuong bat dau 0 + ma tinh.
- dich_vu: dich vu Anta khach can: ke toan thue tron goi, pha san, giai the, quyet toan, GTGT, BHXH...
- van_de: van de khach gap, vi du "pha san", "moi thanh lap", "muon giai the".
- dong_y_chuyen: "Co" neu khach dong y chuyen cho sales, "Chua xac nhan" neu chua noi.
Dinh dang JSON:
{"ten_nguoi_lien_he":"...","ten_doanh_nghiep":"...","sdt":"...","dia_chi":"...","mst":"...","dich_vu":"...","van_de":"...","ky_nam":"...","da_xu_ly":"...","han_gap":"...","ket_qua_mong_muon":"...","ho_so":"...","thoi_gian_lien_he":"...","dong_y_chuyen":"...","muc_do_san_sang":"...","sales_can_lam":"...","ghi_chu":"..."}
Neu thieu thi ghi Chua cung cap. Vi du: khach noi "thien, 0346918630 118 da nang hai phong" -> ten_nguoi_lien_he=Thien, sdt=0346918630, dia_chi=118 da nang hai phong. Neu sau do khach noi "anh nham, o ha noi" -> dia_chi=ha noi.
Doan hoi thoai:
"""+conv
        txt = gemini_call([{"parts":[{"text":prompt}]}])
        result = None
        if txt:
            m = re.search(r"\{.*\}", txt, re.DOTALL)
            if m: result = json.loads(m.group(0))
        if not result: return None
        # VALIDATE bang regex - Gemini sai thi regex sua
        # Tim lai SDT va MST trong toan bo hoi thoai de chuan 100%
        all_text = conv
        phones = re.findall(r"(?:84|0)\d{9}", re.sub(r"[.\s]", "", all_text))
        # Lay SDT dung nhat: so bat dau 0 va 10 so, khong phai MST
        for ph in reversed(phones):
            p = ph if ph.startswith("0") else "0"+ph[2:]
            if len(p)==10 and p[:2] in ["03","04","05","07","08","09","02"]:
                result["sdt"] = p
                break
        # MST: 10 so lien tiep, khong phai SDT
        msts = re.findall(r"\b\d{10}(?:-\d{3})?\b", all_text)
        for ms in reversed(msts):
            if ms != result.get("sdt"):
                result["mst"] = ms
                break
        # Gop voi du lieu cu - khong ghi de gia tri da co bang "Chua cung cap"
        prev = HISTORY.get(psid+"_customer", {})
        merged = {}
        for k,v in result.items():
            v = str(v).strip() if v else ""
            if v and v.lower() not in ["chua cung cap","chưa cung cấp","chua co","none",""]:
                merged[k]=v
            elif prev.get(k) and str(prev[k]).lower() not in ["chua cung cap","chưa cung cấp",""]:
                merged[k]=prev[k]
            else:
                merged[k]="Chưa cung cấp"
        HISTORY[psid+"_customer"]=merged
        return merged
    except Exception as e: log(f"Extract error {e}")
    return None
@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(force=True, silent=True) or {}
    log(f"POST {json.dumps(data, ensure_ascii=False)[:800]}")
    for entry in data.get("entry", []):
        for ev in entry.get("messaging", []):
            psid = ev.get("sender", {}).get("id")
            msg = ev.get("message", {}) or {}
            text = msg.get("text","")
            mid = msg.get("mid","")
            ts = ev.get("timestamp",0)
            if not text or msg.get("is_echo"):
                continue
            link = f"https://www.facebook.com/messages/t/{psid}"
            log(f"INCOMING {psid} mid={mid} {text}")
            # 1. TRA LOI KHACH TRUOC - luon tra loi, khong cho Sheet lam ket
            try:
                ans = get_answer(psid, text)
            except Exception as e:
                log(f"Answer error {e}")
                ans = "Da, em chao anh/chi a. Anh/chi cho em xin ten va nhu cau de em ho tro minh nhe."
            try:
                send_message(psid, ans)
            except Exception as e:
                log(f"Send error {e}")
            # 2. GHI SHEET SAU - tin rac thi chi ghi log, khong tao KhachHang
            if APPS_SCRIPT_URL:
                try:
                    if is_junk(text):
                        # Chi ghi log Data de biet khach co nhan, khong tao KhachHang
                        requests.post(APPS_SCRIPT_URL, json={"psid":psid,"text":text,"answer":ans,"customer":None,"mid":mid,"link":link,"timestamp":ts,"is_junk":True}, timeout=8)
                    else:
                        cust = extract_customer(psid)
                        # Chi gui KhachHang neu co it nhat 1 thong tin that (ten / sdt / dia chi / mst / dich vu)
                        has_real = cust and any([str(cust.get(k,"")).strip().lower() not in ["","chưa cung cấp","chua cung cap"] for k in ["ten_nguoi_lien_he","ten_doanh_nghiep","sdt","dia_chi","mst","dich_vu"]])
                        requests.post(APPS_SCRIPT_URL, json={"psid":psid,"text":text,"answer":ans,"customer":cust if has_real else None,"mid":mid,"link":link,"timestamp":ts}, timeout=8)
                except Exception as e:
                    log(f"Sheet error {e} - khach da nhan duoc tra loi roi, chi loi luu Sheet")
    return "EVENT_RECEIVED",200
if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",10000)))
