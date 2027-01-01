import streamlit as st
import pandas as pd
import re
import json
from datetime import date
from num2words import num2words
import streamlit.components.v1 as components
from db_manager import get_office_profile

def init_refund_table(conn):
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS refund_bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_no TEXT,
            order_date TEXT,
            refund_category TEXT,
            tender_ids TEXT,
            contractor_name TEXT,
            contractor_address TEXT,
            work_names TEXT,
            items_json TEXT,
            voucher_no TEXT,
            cb_page_no TEXT,
            total_amount REAL,
            budget_head TEXT,
            item_nos TEXT,
            seal_choice TEXT,
            aen_office_txt TEXT,
            cert_reason TEXT,
            sanction_reason_type TEXT,
            sanction_body_txt TEXT,
            created_at TEXT
        )
    ''')
    conn.commit()

def amount_to_words(amt):
    try:
        rupees = int(round(float(amt)))
        words = num2words(rupees, lang='en_IN').replace(",", "").title()
        return f"Rupees {words} Only"
    except Exception:
        return f"Rupees {amt} Only"

def int_to_roman(n):
    val = [1000, 900, 500, 400, 100, 90, 50, 40, 10, 9, 5, 4, 1]
    syb = ["M", "CM", "D", "CD", "C", "XC", "L", "XL", "X", "IX", "V", "IV", "I"]
    roman = ""
    i = 0
    while n > 0:
        for _ in range(n // val[i]):
            roman += syb[i]
            n -= val[i]
        i += 1
    return roman

def extract_month_yr(dt_str):
    if not dt_str:
        return ""
    m = re.search(r'(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})', str(dt_str))
    if m:
        mon = int(m.group(2))
        yr = m.group(3)
        if len(yr) == 2:
            yr = f"20{yr}"
        return f"{mon}/{yr}"
    return ""
def render_hand_receipt_html(prof, firm_name, firm_addr, items_data, final_amt, voucher_no, cb_page_no, budget_head_hr, item_nos_txt, seal_choice, aen_office_txt, cert_reason):
    amt_words = amount_to_words(final_amt)
    payee_full = f"{firm_name} {firm_addr}".strip()
    vr_display = f" Vr. No. {voucher_no.strip()}" if voucher_no.strip() else "………………………"
    cb_pg_clean = cb_page_no.strip()

    em_rows_html = ""
    for it in items_data:
        em_rows_html += f"""
        <tr>
            <td style="padding: 1px 4px; white-space: nowrap;">Refund of EM/SD Rs.</td>
            <td style="padding: 1px 6px; text-align: right; font-weight: bold; white-space: nowrap;">{float(it['amt']):.2f}</td>
            <td style="padding: 1px 4px;">/- Deposit Through TV No.{it['tv_no']} Date {it['dep_dt']}</td>
        </tr>
        """

    works_str = f"<b>{items_data[0]['work']}</b>" if len(items_data) == 1 else " ".join([f"<b>({idx})- {it['work']}</b>" for idx, it in enumerate(items_data, 1)])

    user_item_labels = [x.strip() for x in item_nos_txt.split(",") if x.strip()]
    item_rows_html = ""
    for idx, it in enumerate(items_data):
        m_yr = extract_month_yr(it.get('dep_dt', ''))
        auto_lbl = f"{m_yr}-{int_to_roman(idx+1)}" if m_yr else int_to_roman(idx+1)
        lbl = user_item_labels[idx] if idx < len(user_item_labels) else auto_lbl
        if not lbl.lower().startswith("item"):
            lbl = f"Item No. {lbl}"
        item_rows_html += f"""
        <tr>
            <td style="padding: 2px 10px 2px 0;">{lbl}</td>
            <td style="padding: 2px 0; text-align: right;">{float(it['amt']):.2f}</td>
        </tr>
        """

    xen_seal = f"""
    <div style="text-align: center; font-weight: bold; font-size: 13px; line-height: 1.35;">
        {prof['xen_name_hi']}<br>{prof['xen_desig_hi']}<br>{prof['office_name_hi']}<br>{prof['city_hi']}
    </div>
    """
    aen_html_lines = "<br>".join([line.strip() for line in aen_office_txt.split("\n") if line.strip()])
    aen_seal = f'<div style="text-align: center; font-weight: bold; font-size: 13px; line-height: 1.35;">{aen_html_lines}</div>'

    if "1." in seal_choice:
        verified_below_seal = xen_seal
    elif "2." in seal_choice:
        verified_below_seal = aen_seal
    else:
        verified_below_seal = f'<table style="width:100%;border-collapse:collapse;"><tr><td style="width:50%;text-align:center;">{aen_seal}</td><td style="width:50%;text-align:center;">{xen_seal}</td></tr></table>'

    return f"""
    <style>@media print {{ body {{ margin:0; padding:0; }} .no-print {{ display:none !important; }} .hr-page {{ box-shadow:none !important; border:none !important; margin:0 !important; width:100% !important; }} }}</style>
    <div class="hr-page" style="font-family: 'Times New Roman', Arial, sans-serif; padding: 20px 30px; background: #fff; color: #000; max-width: 820px; margin: auto; font-size: 13.5px; line-height: 1.45;">
        <div style="margin-bottom: 12px;"><span>Payee :-</span><span style="font-size: 17px; font-weight: bold; margin-left: 35px;">{payee_full}</span></div>
        <div style="text-align: center; font-weight: bold; font-size: 14px; line-height: 1.35;">Government of Rajasthan<br>Public Works Department Buildings &amp; Roads<br>HAND RECEIPT</div>
        <div style="margin-top: 8px;">Cash Book Voucher{vr_display}</div>
        <div style="margin-left: 130px; margin-top: 2px;">
            (1) Pay by Cheque/Cash<br>(2) Paid by me P.D.<br>
            Received from {prof.get('xen_desig_en', 'Executive Engineer')} {prof.get('office_name_en', '')} {prof.get('city_en', '')} The sum of<br>
            <div style="text-align: center; font-weight: bold; margin: 3px 0;">{amt_words}</div>
        </div>
        <table style="width: 100%; border-collapse: collapse; margin-top: 6px;">
            <tr>
                <td style="width: 60%; vertical-align: top; padding-left: 45px;">
                    <table style="border-collapse: collapse; font-size: 13.5px;">
                        {em_rows_html}
                        <tr><td></td><td style="border-top: 1px solid #000; border-bottom: 2px double #000; text-align: right; font-weight: bold; padding: 2px 6px;">{final_amt:.2f}</td><td style="padding-left: 4px; font-weight: bold;">/-</td></tr>
                    </table>
                    <div style="margin-top: 28px; width: 260px;">{xen_seal}</div>
                </td>
                <td style="width: 40%; vertical-align: top; text-align: center;">
                    <b>Verified for Rs. {final_amt:.2f}</b><br><b>{amt_words}</b>
                    <div style="margin-top: 26px;">{verified_below_seal}</div>
                </td>
            </tr>
        </table>
        <div style="margin-top: 14px; text-align: justify;">3- Name of Work for which payment is made on Ac of {works_str}<br>Chargeable to <b>{budget_head_hr}</b> vide item of bill voucher no. as above</div>
        <div style="text-align: center; font-weight: bold; margin: 8px 0 4px 0;">Certificate</div>
        <table style="width: 100%; border-collapse: collapse;">
            <tr>
                <td style="width: 62%; vertical-align: top;">
                    <div>1- Passed for Rs. &nbsp;&nbsp;&nbsp;&nbsp;<b>{final_amt:.2f}</b></div>
                    <div style="margin-top: 4px;">2- <b>{cert_reason}</b></div>
                    <div style="margin-top: 14px;">3- Nothing is due against the contractor for this work</div>
                    <div style="margin-top: 4px;">4- Ch. To {budget_head_hr}</div>
                </td>
                <td style="width: 38%; vertical-align: top; text-align: center;">
                    <div>Remark Give in Cashbook Page No. {cb_pg_clean}</div>
                    <table style="margin: 10px auto 0 auto; border-collapse: collapse; font-size: 13.5px;">
                        {item_rows_html}
                        <tr><td style="border-top: 1px solid #000; padding-top: 3px; font-weight: bold; text-align: right; padding-right: 10px;">Total :-</td><td style="border-top: 1px solid #000; padding-top: 3px; font-weight: bold; text-align: right;">{final_amt:.2f}</td></tr>
                    </table>
                </td>
            </tr>
        </table>
        <table style="width: 100%; border-collapse: collapse; margin-top: 18px;"><tr><td style="width: 65%; text-align: center;">{xen_seal}</td><td style="width: 35%; text-align: center; vertical-align: bottom; font-weight: bold;">DA</td></tr></table>
        <table style="width: 100%; border-collapse: collapse; margin-top: 28px;"><tr><td style="width: 55%;">4- &nbsp;&nbsp;&nbsp;&nbsp;Witness</td><td style="width: 45%; text-align: center; line-height: 1.3;">Stamps<br>Signature of Payee</td></tr></table>
        <div style="border-top: 1.5px solid #000; margin-top: 6px; padding-top: 5px; font-size: 12px;">
            <b>NOTES :-</b> 1- The officer authorising payment should initial and date the pay order after scording out word 'Cheque' or 'Cash' as the case may be. 2- The Person atually making the payment should intial and date payment cerfificate. 3- In case of works the accounts of which are kept by sub heads, the amount chargeable to each sub-heads should be specified by the disbursing officer. 4- Payment should be attested by some known person when the payee's acknowledgment is given by a mark, seal or thumbs impression.
        </div>
        <div class="no-print" style="text-align: center; margin-top: 16px;">
            <button onclick="window.print()" style="padding: 9px 24px; font-size: 14px; background: #1e40af; color: #fff; border: none; border-radius: 5px; cursor: pointer; font-weight: bold;">🖨️ Hand Receipt प्रिंट निकालें / Save as PDF</button>
        </div>
    </div>
    """
def render_sanction_order_html(prof, order_no, order_date, firm_name, items_data, final_amt, order_type_idx, top_para_txt, bottom_para_txt):
    ord_no_disp = order_no.strip() if order_no.strip() else "एफ-2/लेखा/"
    ord_dt_disp = order_date.strip() if order_date.strip() else ""

    if order_type_idx == 1 or order_type_idx == 2:
        rows_html = ""
        for idx, it in enumerate(items_data, 1):
            rows_html += f"""
            <tr>
                <td style="border: 1px solid #000; padding: 5px 8px; text-align: left;">{idx}</td>
                <td style="border: 1px solid #000; padding: 5px 8px;">{it['work']}</td>
                <td style="border: 1px solid #000; padding: 5px 8px; text-align: left;">{float(it['amt']):.2f}</td>
            </tr>
            """
        middle_html = f"""
        <div style="text-align: justify; text-indent: 45px; margin-bottom: 10px;">
            {top_para_txt}
        </div>
        <table style="width: 100%; border-collapse: collapse; margin: 10px 0 14px 0; font-size: 14.5px;">
            <thead>
                <tr>
                    <th style="border: 1px solid #000; padding: 6px 8px; width: 12%; text-align: left;">क्र.सं.</th>
                    <th style="border: 1px solid #000; padding: 6px 8px; width: 63%; text-align: left;">कार्य का नाम</th>
                    <th style="border: 1px solid #000; padding: 6px 8px; width: 25%; text-align: left;">राशि</th>
                </tr>
            </thead>
            <tbody>
                {rows_html}
                <tr>
                    <td style="border: 1px solid #000; padding: 6px 8px; font-weight: bold;">Total :-</td>
                    <td style="border: 1px solid #000; padding: 6px 8px;"></td>
                    <td style="border: 1px solid #000; padding: 6px 8px; font-weight: bold;">{final_amt:.2f}</td>
                </tr>
            </tbody>
        </table>
        <div style="text-align: justify; text-indent: 45px;">
            {bottom_para_txt}
        </div>
        """
    else:
        middle_html = f"""
        <div style="text-align: justify; text-indent: 45px; margin-top: 8px;">
            {top_para_txt}
        </div>
        """

    return f"""
    <style>
        @media print {{
            body {{ margin: 0; padding: 0; }}
            .no-print {{ display: none !important; }}
            .so-page {{ box-shadow: none !important; border: none !important; margin: 0 !important; width: 100% !important; }}
        }}
    </style>
    <div class="so-page" style="font-family: 'Mangal', 'Nirmala UI', 'Arial', sans-serif; padding: 30px 45px; background: #fff; color: #000; max-width: 820px; margin: auto; font-size: 15px; line-height: 1.75;">
        <div style="text-align: center; font-weight: bold; font-size: 17px; border-bottom: 1.5px solid #000; padding-bottom: 4px; margin-bottom: 8px;">
            कार्यालय {prof['office_name_hi']}, {prof['city_hi']}
        </div>
        <table style="width: 100%; font-size: 15px; margin-bottom: 6px;">
            <tr>
                <td style="text-align: left; width: 60%;">क्रमांकः-{ord_no_disp}</td>
                <td style="text-align: left; width: 40%;">दिनांक :- {ord_dt_disp}</td>
            </tr>
        </table>
        <div style="text-align: center; font-weight: bold; font-size: 16px; text-decoration: underline; margin: 8px 0 14px 0;">
            कार्यालय आदेश
        </div>

        {middle_html}

        <div style="margin-top: 42px; text-align: right;">
            <div style="display: inline-block; text-align: center; line-height: 1.45; min-width: 240px;">
                ({prof['xen_name_hi']})<br>
                {prof['xen_desig_hi']}<br>
                {prof['office_name_hi']}<br>
                {prof['city_hi']}
            </div>
        </div>

        <table style="width: 100%; font-size: 15px; margin-top: 18px;">
            <tr>
                <td style="text-align: left; width: 60%;">क्रमांकः-{ord_no_disp}</td>
                <td style="text-align: left; width: 40%;">दिनांक :- {ord_dt_disp}</td>
            </tr>
        </table>

        <div style="margin-top: 10px; margin-left: 55px;">
            प्रतिलिपि निम्नलिखित को सूचनार्थ एवं आवश्यक कार्यवाही हेतु प्रेषित है:-
        </div>
        <div style="margin-top: 8px; margin-left: 25px; line-height: 1.8;">
            1. कोषाधिकारी, जिला कोष कार्यालय, {prof['city_hi']}।<br>
            2. {firm_name}.
        </div>

        <div style="margin-top: 24px; text-align: right;">
            <div style="display: inline-block; text-align: center; min-width: 200px;">
                {prof['xen_desig_hi']}
            </div>
        </div>

        <div class="no-print" style="text-align: center; margin-top: 25px;">
            <button onclick="window.print()" style="padding: 9px 24px; font-size: 14px; background: #0f766e; color: #fff; border: none; border-radius: 5px; cursor: pointer; font-weight: bold;">🖨️ कार्यालय आदेश प्रिंट / PDF सेव करें</button>
        </div>
    </div>
    """

def show(conn):
    init_refund_table(conn)
    c = conn.cursor()
    prof = get_office_profile(conn)
    st.subheader("रिफंड बिल (Hand Receipt) एवं कार्यालय आदेश (Sanction Order)")

    tab1, tab2 = st.tabs([
        "➕ नया रिफंड बिल व कार्यालय आदेश बनाएं",
        "✏️ जनरेट किए गए रिफंड बिल देखें / सुधारें (Edit & Re-Print)"
    ])

    with tab1:
        refund_type = st.radio(
            "किस प्रकार की राशि का रिफंड बिल बनाना है?",
            [
                "1. टेंडर में असफल / पेंडिंग ठेकेदारों की EMD रिफंड (Pending / Unallotted)",
                "2. कार्य पूर्ण होने पर Deposit 2nd / 5th व EMD रिफंड (Allotted / Old Work)"
            ],
            key="ref_type_radio"
        )

        selected_ids = []
        items_data = []
        wo_no_auto = ""
        wo_dt_auto = ""
        nit_no_auto = ""

        if "1." in refund_type:
            df_ref = pd.read_sql_query(
                "SELECT * FROM tenders WHERE status IN ('Pending', 'Unallotted') ORDER BY id DESC",
                conn
            )
            if df_ref.empty:
                st.info("रिफंड के लिए कोई पेंडिंग या असफल EMD एंट्री उपलब्ध नहीं है।")
            else:
                col_f1, col_f2 = st.columns(2)
                contractor_opts = ["सभी ठेकेदार (All Contractors)"] + sorted(df_ref['contractor_name'].dropna().unique().tolist())
                sel_c = col_f1.selectbox("1. ठेकेदार (Contractor) का नाम चुनें:", contractor_opts, key="ref_c_filter")

                if sel_c != "सभी ठेकेदार (All Contractors)":
                    df_ref = df_ref[df_ref['contractor_name'] == sel_c]

                work_opts = ["सभी कार्य (All Works)"] + df_ref['work_name'].dropna().unique().tolist()
                sel_w = col_f2.selectbox("2. कार्य (Work) के अनुसार फ़िल्टर करें:", work_opts, key="ref_w_filter")
                if sel_w != "सभी कार्य (All Works)":
                    df_ref = df_ref[df_ref['work_name'] == sel_w]

                st.markdown("#### जिन कार्यों का भुगतान (Hand Receipt) बनाना है, उनके आगे टिक (✓) करें:")
                if 'cashbook_page' not in df_ref.columns:
                    df_ref['cashbook_page'] = ""
                if 'cashbook_vr' not in df_ref.columns:
                    df_ref['cashbook_vr'] = ""

                edit_df = df_ref[['id', 'contractor_name', 'work_name', 'grn_tv_no', 'deposit_date', 'amount', 'cashbook_page', 'cashbook_vr', 'status']].copy()
                edit_df['amount'] = edit_df['amount'].fillna(0).astype(float)
                edit_df['cashbook_page'] = edit_df['cashbook_page'].fillna("").astype(str)
                edit_df['cashbook_vr'] = edit_df['cashbook_vr'].fillna("").astype(str)
                edit_df.insert(0, "चुनें", False)
                edit_df.columns = ['चुनें', 'ID', 'ठेकेदार / फर्म', 'कार्य का नाम', 'GRN / TV No.', 'जमा दिनांक', 'राशि (Rs.)', 'CB Page', 'CB Vr.', 'स्थिति']

                edited_df = st.data_editor(
                    edit_df,
                    hide_index=True,
                    use_container_width=True,
                    disabled=['ID', 'ठेकेदार / फर्म', 'कार्य का नाम', 'GRN / TV No.', 'जमा दिनांक', 'राशि (Rs.)', 'CB Page', 'CB Vr.', 'स्थिति'],
                    column_config={
                        "चुनें": st.column_config.CheckboxColumn("चुनें", default=False, width="small"),
                        "राशि (Rs.)": st.column_config.NumberColumn("राशि (Rs.)", format="%.2f")
                    },
                    key=f"ref_editor_{sel_c}_{sel_w}"
                )

                checked_rows = edited_df[edited_df["चुनें"] == True]
                selected_ids = checked_rows["ID"].tolist()

                if selected_ids:
                    sel_rows = df_ref[df_ref['id'].isin(selected_ids)]
                    if sel_rows['contractor_name'].nunique() > 1:
                        st.warning("⚠️ सावधान: आपने अलग-अलग ठेकेदारों की एंट्री चुनी है। कृपया एक ही ठेकेदार के कार्य चुनें।")

                    firm_name = sel_rows.iloc[0]['contractor_name']
                    firm_addr = sel_rows.iloc[0]['contractor_address'] or ""
                    ref_amt = float(sel_rows['amount'].fillna(0).astype(float).sum())
                    if 'nit_no' in sel_rows.columns and pd.notna(sel_rows.iloc[0]['nit_no']):
                        nit_no_auto = str(sel_rows.iloc[0]['nit_no'])

                    for _, r in sel_rows.iterrows():
                        items_data.append({
                            "amt": float(r['amount'] or 0.0),
                            "tv_no": str(r['grn_tv_no'] or ""),
                            "dep_dt": str(r['deposit_date'] or ""),
                            "work": str(r['work_name'] or ""),
                            "cb_page": str(r.get('cashbook_page') or "").strip(),
                            "cb_vr": str(r.get('cashbook_vr') or "").strip()
                        })
                    default_order_idx = 2
                else:
                    st.info("👆 ऊपर दी गई सूची में से कम से कम एक कार्य के आगे चेकबॉक्स (✓) पर टिक करें।")

        else:
            df_allot = pd.read_sql_query(
                "SELECT * FROM tenders WHERE status IN ('Allotted', 'Old_Work') ORDER BY id DESC",
                conn
            )
            if df_allot.empty:
                st.info("कोई आवंटित (Allotted / Old Work) कार्य उपलब्ध नहीं है।")
            else:
                sel_w = st.selectbox("कार्य चुनें:", df_allot['work_name'].unique().tolist(), key="ref_allot_w")
                w_row = df_allot[df_allot['work_name'] == sel_w].iloc[0]
                bills_df = pd.read_sql_query("SELECT * FROM running_bills WHERE work_name=?", conn, params=(sel_w,))

                tot_emd = float(w_row['amount'] or 0.0)
                tot_d2 = float(bills_df['deposit_2nd'].sum()) if not bills_df.empty else 0.0
                tot_d5 = float(bills_df['deposit_5th'].sum()) if not bills_df.empty else 0.0

                c1, c2, c3 = st.columns(3)
                c1.metric("EMD राशि", f"Rs. {tot_emd:.2f}")
                c2.metric("कुल Deposit 2nd", f"Rs. {tot_d2:.2f}")
                c3.metric("कुल Deposit 5th", f"Rs. {tot_d5:.2f}")

                selected_ids = [int(w_row['id'])]
                firm_name = w_row['contractor_name']
                firm_addr = w_row['contractor_address'] or ""
                wo_no_auto = str(w_row.get('wo_no') or "")
                wo_dt_auto = str(w_row.get('wo_date') or "")
                ref_amt = tot_emd + tot_d2 + tot_d5
                items_data.append({
                    "amt": ref_amt,
                    "tv_no": str(w_row['grn_tv_no'] or "-"),
                    "dep_dt": str(w_row['deposit_date'] or "-"),
                    "work": str(sel_w),
                    "cb_page": str(w_row['cashbook_page'] if 'cashbook_page' in w_row and pd.notna(w_row['cashbook_page']) else "").strip(),
                    "cb_vr": str(w_row['cashbook_vr'] if 'cashbook_vr' in w_row and pd.notna(w_row['cashbook_vr']) else "").strip()
                })
                default_order_idx = 3

        if selected_ids and items_data:
            st.markdown("---")
            st.markdown(f"### विवरण, कार्यालय आदेश व प्रिंट (चुने गए कार्य: {len(selected_ids)})")

            auto_items_list = []
            for idx, it in enumerate(items_data, 1):
                m_yr = extract_month_yr(it['dep_dt'])
                roman = int_to_roman(idx)
                auto_items_list.append(f"{m_yr}-{roman}" if m_yr else roman)
            auto_items_default = ", ".join(auto_items_list)

            auto_vr_default = ", ".join([it['cb_vr'] for it in items_data if it.get('cb_vr')])
            auto_pg_default = ", ".join([it['cb_page'] for it in items_data if it.get('cb_page')])
            sel_key_tag = "_".join(map(str, selected_ids))

            order_templates = [
                "1. मुख्य अभियन्ता के आदेश से तकनीकी अयोग्य होने पर (Page 1 Format)",
                "2. इस कार्यालय की निविदा में कार्य आवंटित नहीं होने पर (Page 2 Format)",
                "3. कार्य पूर्ण एवं दोष दायित्व अवधि (DLP) पूर्ण होने पर (Page 3 Format)"
            ]
            sel_order_tpl = st.radio(
                "📌 कार्यालय आदेश (Payment Sanction Order) का फॉर्मेट चुनें:",
                order_templates,
                index=default_order_idx - 1,
                key=f"so_tpl_radio_{sel_key_tag}"
            )
            order_type_idx = int(sel_order_tpl[0])

            o1, o2, o3 = st.columns(3)
            order_no = o1.text_input("क्रमांक (Order No.):", value="एफ-2/लेखा/", key=f"so_no_{sel_key_tag}")
            order_date = o2.text_input("दिनांक (Order Date):", value=date.today().strftime("%d.%m.%Y"), key=f"so_dt_{sel_key_tag}")
            final_amt = o3.number_input("कुल शुद्ध राशि (Verified Rs.):", value=float(ref_amt), step=10.0, key=f"hr_amt_{sel_key_tag}")

            if order_type_idx == 1:
                t1, t2, t3 = st.columns(3)
                nit_no_in = t1.text_input("निविदा सूचना सं. (NIT No.):", value=nit_no_auto or "05/2026-27", key=f"nit1_{sel_key_tag}")
                ce_ord_no = t2.text_input("मुख्य अभियन्ता आदेश क्रमांक:", value="", placeholder="जैसे: 212", key=f"ceo_{sel_key_tag}")
                ce_ord_dt = t3.text_input("मुख्य अभियन्ता आदेश दिनांक:", value="", placeholder="जैसे: 31.12.2026", key=f"ced_{sel_key_tag}")

                default_top_para = (
                    f"कार्यालय श्रीमान मुख्य अभियन्ता जल संसाधन उत्तर हनुमानगढ़ द्वारा जारी निविदा सूचना सं. "
                    f"{nit_no_in} के अन्तर्गत निम्नलिखित कार्यों हेतु मैसर्स {firm_name} द्वारा भाग लेकर धरोहर राशि जमा करवाई गई थी।:-"
                )
                default_bot_para = (
                    f"उक्त निविदा की तकनीकी मूल्यांकन प्रक्रिया के दौरान संवेदक द्वारा प्रस्तुत दस्तावेजों की जांच करने पर "
                    f"श्रीमान मुख्य अभियन्ता जल संसाधन उत्तर हनुमानगढ़ के आदेश क्रमांक {ce_ord_no or '......'} दिनांक {ce_ord_dt or '..........'} "
                    f"द्वारा संवेदक को तकनीकी रूप से अयोग्य करार दिये जाने पर जमा धरोहर राशि एतद् द्वारा लौटाये जाने की स्वीकृति जारी की जाती है।"
                )
                default_cert_txt = "तकनीकी रूप से अयोग्य करार दिये जाने के कारण धरोहर राशि लौटाई जा रही है।"

            elif order_type_idx == 2:
                nit_no_in = st.text_input("निविदा सूचना सं. (NIT No.):", value=nit_no_auto or "05/2026-27", key=f"nit2_{sel_key_tag}")
                default_top_para = (
                    f"इस कार्यालय द्वारा जारी निविदा सूचना सं. {nit_no_in} के अन्तर्गत निम्नलिखित कार्यों हेतु "
                    f"मैसर्स {firm_name} द्वारा भाग लेकर धरोहर राशि जमा करवाई गई थी।:-"
                )
                default_bot_para = (
                    f"उक्त कार्य मैसर्स {firm_name} को आवंटित नहीं होने के कारण जमा धरोहर राशि लौटाये जाने की स्वीकृति एतद् द्वारा जारी की जाती है।"
                )
                default_cert_txt = "कार्य आवंटित नहीं होने के कारण धरोहर राशि लौटाई जा रही है।"

            else:
                w1, w2 = st.columns(2)
                wo_no_in = w1.text_input("कार्यादेश सं. (Work Order No.):", value=wo_no_auto, placeholder="जैसे: 23", key=f"wo3_{sel_key_tag}")
                wo_dt_in = w2.text_input("कार्यादेश दिनांक (Work Order Date):", value=wo_dt_auto, placeholder="जैसे: 23.12.2025", key=f"wod3_{sel_key_tag}")
                w_single_name = items_data[0]['work']

                default_top_para = (
                    f"इस कार्यालय के कार्यादेश सं. {wo_no_in or '....'} दिनांक {wo_dt_in or '..........'} द्वारा मैसर्स {firm_name} को कार्य "
                    f"“{w_single_name}” आवंटित किया गया था। फर्म द्वारा उक्त कार्य समय पर एवं संतोषजनक रूप से पूर्ण किये जाने एवं "
                    f"दोष दायित्व अवधि पूर्ण होने पर संवेदक के बिलों से काटी गई राशि (रु. {final_amt:.2f}/-) लौटाये जाने की स्वीकृति एतद् द्वारा जारी की जाती है।"
                )
                default_bot_para = ""
                default_cert_txt = "कार्य संतोषजनक पूर्ण होने एवं दोष दायित्व अवधि पूर्ण होने पर राशि लौटाई जा रही है।"

            top_para_txt = st.text_area("कार्यालय आदेश का मुख्य पैराग्राफ (जरूरत हो तो बदलें):", value=default_top_para, height=78, key=f"top_p_{sel_key_tag}_{order_type_idx}")
            if order_type_idx == 1 or order_type_idx == 2:
                bottom_para_txt = st.text_area("तालिका के नीचे वाला पैराग्राफ (जरूरत हो तो बदलें):", value=default_bot_para, height=75, key=f"bot_p_{sel_key_tag}_{order_type_idx}")
            else:
                bottom_para_txt = ""

            with st.expander("🧾 Hand Receipt के अतिरिक्त विवरण (Voucher No., Cashbook Page, Head, Seal)", expanded=False):
                col_a, col_b, col_c = st.columns(3)
                voucher_no = col_a.text_input("Cash Book Voucher No.:", value=auto_vr_default, key=f"hr_vno_{sel_key_tag}")
                cb_page_no = col_b.text_input("Cashbook Page No. & Vr.:", value=auto_pg_default, key=f"hr_cb_pg_{sel_key_tag}")
                budget_head_hr = col_c.text_input("Chargeable Head:", value="8443-Civil Deposit Part II", key=f"hr_head_{sel_key_tag}")

                col_d, col_e = st.columns(2)
                item_nos_txt = col_d.text_input("Item No. (जैसे: 10/2026-I):", value=auto_items_default, key=f"hr_items_{sel_key_tag}")
                seal_choice = col_e.selectbox(
                    "Hand Receipt मुहर (Seal) चुनें:",
                    [
                        "1. केवल अधिशाषी अभियन्ता (XEN)",
                        "2. केवल सहायक अभियन्ता (AEN)",
                        "3. दोनों (सहायक अभियन्ता व अधिशाषी अभियन्ता)"
                    ],
                    key=f"hr_seal_{sel_key_tag}"
                )
                aen_office_txt = st.text_area("सहायक अभियन्ता मुहर विवरण:", value=prof["aen_seal_hi"], height=65, key=f"hr_aen_{sel_key_tag}")
                cert_reason = st.text_input("Hand Receipt प्रमाण-पत्र बिंदु 2 (कारण):", value=default_cert_txt, key=f"hr_reason_{sel_key_tag}_{order_type_idx}")

            mark_refunded = st.checkbox("प्रिंट/सेव करने के साथ चुनी गई सभी एंट्रीज को 'Refunded' मार्क करें", value=False, key=f"hr_mark_{sel_key_tag}")

            b_col1, b_col2 = st.columns(2)
            btn_hr = b_col1.button("🖨️ 1. Hand Receipt सेव व प्रिंट करें", type="primary", use_container_width=True)
            btn_so = b_col2.button("📜 2. कार्यालय आदेश (Sanction Order) सेव व प्रिंट करें", type="secondary", use_container_width=True)

            if btn_hr or btn_so:
                if mark_refunded and "1." in refund_type and selected_ids:
                    placeholders = ",".join("?" for _ in selected_ids)
                    c.execute(f"UPDATE tenders SET status='Refunded' WHERE id IN ({placeholders})", selected_ids)

                works_joined = " | ".join([it['work'] for it in items_data])
                packed_body = json.dumps({"idx": order_type_idx, "top": top_para_txt.strip(), "bot": bottom_para_txt.strip()}, ensure_ascii=False)

                c.execute('''
                    INSERT INTO refund_bills (
                        order_no, order_date, refund_category, tender_ids, contractor_name, contractor_address,
                        work_names, items_json, voucher_no, cb_page_no, total_amount, budget_head,
                        item_nos, seal_choice, aen_office_txt, cert_reason, sanction_reason_type, sanction_body_txt, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    order_no.strip(), order_date.strip(), refund_type, json.dumps(selected_ids),
                    firm_name, firm_addr, works_joined, json.dumps(items_data, ensure_ascii=False),
                    voucher_no.strip(), cb_page_no.strip(), float(final_amt), budget_head_hr.strip(),
                    item_nos_txt.strip(), seal_choice, aen_office_txt.strip(), cert_reason.strip(),
                    sel_order_tpl, packed_body, date.today().strftime("%d.%m.%Y")
                ))
                conn.commit()
                st.success("✅ रिफंड बिल व कार्यालय आदेश सुरक्षित (Save) हो गया है! आप इसे दूसरे टैब में कभी भी Edit कर सकते हैं।")

                if btn_hr:
                    html_out = render_hand_receipt_html(
                        prof, firm_name, firm_addr, items_data, float(final_amt),
                        voucher_no, cb_page_no, budget_head_hr, item_nos_txt,
                        seal_choice, aen_office_txt, cert_reason
                    )
                    components.html(html_out, height=860, scrolling=True)
                else:
                    so_html_out = render_sanction_order_html(
                        prof, order_no, order_date, firm_name,
                        items_data, float(final_amt), order_type_idx, top_para_txt, bottom_para_txt
                    )
                    components.html(so_html_out, height=850, scrolling=True)
    with tab2:
        st.markdown("#### जनरेट किए गए रिफंड बिल एवं कार्यालय आदेशों की सूची")
        saved_df = pd.read_sql_query("SELECT * FROM refund_bills ORDER BY id DESC", conn)

        if saved_df.empty:
            st.info("अभी तक कोई रिफंड बिल या कार्यालय आदेश सेव नहीं हुआ है। पहले टैब से नया बिल जनरेट करें।")
            return

        disp_cols = ['id', 'order_no', 'order_date', 'contractor_name', 'work_names', 'voucher_no', 'total_amount']
        st.dataframe(
            saved_df[disp_cols].rename(columns={
                'id': 'Bill ID',
                'order_no': 'क्रमांक',
                'order_date': 'दिनांक',
                'contractor_name': 'ठेकेदार / फर्म',
                'work_names': 'कार्य का नाम',
                'voucher_no': 'Vr. No.',
                'total_amount': 'कुल राशि (Rs.)'
            }),
            use_container_width=True,
            hide_index=True
        )

        st.markdown("---")
        sel_bill_id = st.selectbox(
            "सुधारने या पुनः प्रिंट (Re-Print) करने के लिए Bill ID चुनें:",
            saved_df['id'].tolist(),
            format_func=lambda x: f"Bill ID {x} | {saved_df[saved_df['id']==x]['contractor_name'].values[0]} | Rs. {saved_df[saved_df['id']==x]['total_amount'].values[0]:,.2f} | Date: {saved_df[saved_df['id']==x]['order_date'].values[0]}",
            key="edit_ref_bill_sel"
        )

        brow = saved_df[saved_df['id'] == sel_bill_id].iloc[0]
        try:
            b_items = json.loads(brow['items_json']) if brow['items_json'] else []
        except Exception:
            b_items = []

        raw_so_body = str(brow['sanction_body_txt'] or "")
        try:
            so_parsed = json.loads(raw_so_body)
            ed_so_idx = int(so_parsed.get("idx", 2))
            ed_top_p = str(so_parsed.get("top", ""))
            ed_bot_p = str(so_parsed.get("bot", ""))
        except Exception:
            ed_so_idx = 2 if len(b_items) > 0 else 3
            ed_top_p = raw_so_body
            ed_bot_p = ""

        e_c1, e_c2, e_c3 = st.columns(3)
        ed_firm = e_c1.text_input("ठेकेदार / फर्म का नाम:", value=str(brow['contractor_name'] or ""), key=f"ed_firm_{sel_bill_id}")
        ed_addr = e_c2.text_input("फर्म का पता:", value=str(brow['contractor_address'] or ""), key=f"ed_addr_{sel_bill_id}")
        ed_amt = e_c3.number_input("कुल शुद्ध राशि (Rs.):", value=float(brow['total_amount'] or 0.0), step=10.0, key=f"ed_amt_{sel_bill_id}")

        e_c4, e_c5, e_c6 = st.columns(3)
        ed_ord_no = e_c4.text_input("क्रमांक (Order No.):", value=str(brow['order_no'] or "एफ-2/लेखा/"), key=f"ed_ono_{sel_bill_id}")
        ed_ord_dt = e_c5.text_input("दिनांक (Order Date):", value=str(brow['order_date'] or ""), key=f"ed_odt_{sel_bill_id}")
        ed_vr_no = e_c6.text_input("Cash Book Voucher No.:", value=str(brow['voucher_no'] or ""), key=f"ed_vr_{sel_bill_id}")

        e_c7, e_c8, e_c9 = st.columns(3)
        ed_cb_pg = e_c7.text_input("Cashbook Page No.:", value=str(brow['cb_page_no'] or ""), key=f"ed_pg_{sel_bill_id}")
        ed_head = e_c8.text_input("Chargeable Head:", value=str(brow['budget_head'] or "8443-Civil Deposit Part II"), key=f"ed_hd_{sel_bill_id}")
        ed_items_txt = e_c9.text_input("Item No.:", value=str(brow['item_nos'] or ""), key=f"ed_it_{sel_bill_id}")

        so_tpl_opts = [
            "1. मुख्य अभियन्ता के आदेश से तकनीकी अयोग्य होने पर (Page 1 Format)",
            "2. इस कार्यालय की निविदा में कार्य आवंटित नहीं होने पर (Page 2 Format)",
            "3. कार्य पूर्ण एवं दोष दायित्व अवधि (DLP) पूर्ण होने पर (Page 3 Format)"
        ]
        ed_so_tpl = st.selectbox(
            "कार्यालय आदेश का फॉर्मेट:",
            so_tpl_opts,
            index=max(0, min(2, ed_so_idx - 1)),
            key=f"ed_sotpl_{sel_bill_id}"
        )
        new_so_idx = int(ed_so_tpl[0])

        ed_top_in = st.text_area("कार्यालय आदेश का मुख्य पैराग्राफ:", value=ed_top_p, height=78, key=f"ed_top_{sel_bill_id}")
        if new_so_idx == 1 or new_so_idx == 2:
            ed_bot_in = st.text_area("तालिका के नीचे वाला पैराग्राफ:", value=ed_bot_p, height=75, key=f"ed_bot_{sel_bill_id}")
        else:
            ed_bot_in = ""

        with st.expander("🧾 Hand Receipt मुहर व प्रमाण-पत्र सुधारें", expanded=False):
            seal_opts = [
                "1. केवल अधिशाषी अभियन्ता (XEN)",
                "2. केवल सहायक अभियन्ता (AEN)",
                "3. दोनों (सहायक अभियन्ता व अधिशाषी अभियन्ता)"
            ]
            cur_seal = str(brow['seal_choice'] or seal_opts[0])
            ed_seal = st.selectbox("Hand Receipt मुहर (Seal):", seal_opts, index=seal_opts.index(cur_seal) if cur_seal in seal_opts else 0, key=f"ed_sl_{sel_bill_id}")
            ed_aen = st.text_area("सहायक अभियन्ता मुहर विवरण:", value=str(brow['aen_office_txt'] or prof["aen_seal_hi"]), height=65, key=f"ed_aen_{sel_bill_id}")
            ed_cert = st.text_input("Hand Receipt प्रमाण-पत्र बिंदु 2 (कारण):", value=str(brow['cert_reason'] or ""), key=f"ed_ct_{sel_bill_id}")

        if len(b_items) == 1:
            b_items[0]['amt'] = float(ed_amt)

        u1, u2, u3, u4 = st.columns(4)
        btn_upd_save = u1.button("💾 बदलाव सेव करें", type="primary", use_container_width=True, key=f"btn_u_{sel_bill_id}")
        btn_re_hr = u2.button("🖨️ Hand Receipt प्रिंट", use_container_width=True, key=f"btn_hr_{sel_bill_id}")
        btn_re_so = u3.button("📜 कार्यालय आदेश प्रिंट", use_container_width=True, key=f"btn_so_{sel_bill_id}")
        btn_del_bill = u4.button("🗑️ बिल डिलीट करें", use_container_width=True, key=f"btn_dl_{sel_bill_id}")

        if btn_upd_save or btn_re_hr or btn_re_so:
            new_packed_body = json.dumps({"idx": new_so_idx, "top": ed_top_in.strip(), "bot": ed_bot_in.strip()}, ensure_ascii=False)
            c.execute('''
                UPDATE refund_bills SET
                    order_no=?, order_date=?, contractor_name=?, contractor_address=?,
                    items_json=?, voucher_no=?, cb_page_no=?, total_amount=?,
                    budget_head=?, item_nos=?, seal_choice=?, aen_office_txt=?,
                    cert_reason=?, sanction_reason_type=?, sanction_body_txt=?
                WHERE id=?
            ''', (
                ed_ord_no.strip(), ed_ord_dt.strip(), ed_firm.strip(), ed_addr.strip(),
                json.dumps(b_items, ensure_ascii=False), ed_vr_no.strip(), ed_cb_pg.strip(), float(ed_amt),
                ed_head.strip(), ed_items_txt.strip(), ed_seal, ed_aen.strip(),
                ed_cert.strip(), ed_so_tpl, new_packed_body, sel_bill_id
            ))
            conn.commit()
            if btn_upd_save:
                st.success(f"✅ Bill ID {sel_bill_id} के बदलाव सफलतापूर्वक सेव हो गए हैं!")
                st.rerun()

        if btn_re_hr:
            hr_html = render_hand_receipt_html(
                prof, ed_firm, ed_addr, b_items, float(ed_amt),
                ed_vr_no, ed_cb_pg, ed_head, ed_items_txt,
                ed_seal, ed_aen, ed_cert
            )
            components.html(hr_html, height=860, scrolling=True)

        if btn_re_so:
            so_html = render_sanction_order_html(
                prof, ed_ord_no, ed_ord_dt, ed_firm,
                b_items, float(ed_amt), new_so_idx, ed_top_in, ed_bot_in
            )
            components.html(so_html, height=850, scrolling=True)

        if btn_del_bill:
            try:
                t_ids = json.loads(brow['tender_ids']) if brow['tender_ids'] else []
                if t_ids and "1." in str(brow['refund_category'] or ""):
                    ph = ",".join("?" for _ in t_ids)
                    c.execute(f"UPDATE tenders SET status='Pending' WHERE id IN ({ph}) AND status='Refunded'", t_ids)
            except Exception:
                pass
            c.execute("DELETE FROM refund_bills WHERE id=?", (sel_bill_id,))
            conn.commit()
            st.warning(f"Bill ID {sel_bill_id} डिलीट कर दिया गया है और संबंधित EMD पुनः 'Pending' कर दी गई है।")
            st.rerun()
