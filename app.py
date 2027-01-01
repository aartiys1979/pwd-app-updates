import streamlit as st
import importlib
import urllib.parse
from datetime import datetime
from db_manager import init_db
from mobile_sync import generate_mobile_pdf
import menu1_master
import menu2_tender
import menu3_workorder
import menu4_oldwork
import menu5_bills
import menu6_refund
import menu7_reports
import menu8_edit
import menu8_edit
import updater

conn = init_db()
st.set_page_config(page_title="PWD Tender & Budget Manager", layout="wide")
st.title("PWD टेंडर, बजट हेड और बिल प्रबंधन सॉफ्टवेयर")

menu = st.sidebar.radio("मेनू चुनें", [
    "1. मास्टर डेटा (Contractor, Work व Budget Head)",
    "2. टेंडर व सिक्योरिटी (GRN) एंट्री",
    "3. वर्क ऑर्डर व 3 हेड आवंटन",
    "4. पुराना चल रहा कार्य जोड़ें (Old Work)",
    "5. रनिंग बिल, कटौती व हेड बुकिंग",
    "6. रिफंड बिल (Hand Receipt प्रिंट)",
    "7. कस्टम रिपोर्ट (Custom Report)",
    "8. डेटा एडिट व डिलीट (Edit / Delete)"
])

st.sidebar.markdown("---")
st.sidebar.markdown("### 📱 मोबाइल पर हिसाब देखें")
if st.sidebar.button("📥 Download PDF", use_container_width=True):
    saved_file = generate_mobile_pdf(conn)
    if saved_file.endswith(".pdf"):
        st.sidebar.success("✅ PWD_Mobile_Status.pdf आपके Downloads फोल्डर में सेव हो गई है!")
    else:
        st.sidebar.warning("⚠️ ब्राउज़र खुला है — Ctrl+P दबाकर PDF सेव करें।")

wa_num = st.sidebar.text_input("अपना WhatsApp नंबर (10 अंक):", placeholder="98290XXXXX", key="wa_mob_num")
clean_num = "".join(filter(str.isdigit, wa_num))
if len(clean_num) == 10:
    clean_num = "91" + clean_num
wa_msg = urllib.parse.quote(f"PWD Account Status ({datetime.now().strftime('%d.%m.%Y')}) - Downloads फोल्डर में सेव हुई PWD_Mobile_Status.pdf फाइल यहाँ अटैच करें।")
wa_url = f"https://wa.me{clean_num}?text={wa_msg}" if clean_num else "https://whatsapp.com"
st.sidebar.link_button("2️⃣ WhatsApp खोलें व PDF भेजें", wa_url, use_container_width=True)
if menu == "1. मास्टर डेटा (Contractor, Work व Budget Head)":
    importlib.reload(menu1_master)
    menu1_master.show(conn)
elif menu == "2. टेंडर व सिक्योरिटी (GRN) एंट्री":
    importlib.reload(menu2_tender)
    menu2_tender.show(conn)
elif menu == "3. वर्क ऑर्डर व 3 हेड आवंटन":
    importlib.reload(menu3_workorder)
    menu3_workorder.show(conn)
elif menu == "4. पुराना चल रहा कार्य जोड़ें (Old Work)":
    importlib.reload(menu4_oldwork)
    menu4_oldwork.show(conn)
elif menu == "5. रनिंग बिल, कटौती व हेड बुकिंग":
    importlib.reload(menu5_bills)
    menu5_bills.show(conn)
elif menu == "6. रिफंड बिल (Hand Receipt प्रिंट)":
    importlib.reload(menu6_refund)
    menu6_refund.show(conn)
elif menu == "7. कस्टम रिपोर्ट (Custom Report)":
    importlib.reload(menu7_reports)
    menu7_reports.show(conn)
elif menu == "8. डेटा एडिट व डिलीट (Edit / Delete)":
    importlib.reload(menu8_edit)
    menu8_edit.show(conn)
