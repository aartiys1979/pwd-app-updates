import os
import re
import shutil
import winreg
import subprocess
import webbrowser
from datetime import datetime
import streamlit as st
import pandas as pd
from db_manager import get_contractor_dict, get_works_dict, get_office_profile

MONTHS_ORDER = [
    "April", "May", "June", "July", "August", "September",
    "October", "November", "December", "January", "February", "March", "Supp. March"
]

MONTH_NUM_MAP = {
    1: "January", 2: "February", 3: "March", 4: "April",
    5: "May", 6: "June", 7: "July", 8: "August",
    9: "September", 10: "October", 11: "November", 12: "December"
}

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
def detect_month_name(dt_str):
    if not dt_str:
        return "April"
    m = re.search(r'(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})', str(dt_str))
    if m:
        return MONTH_NUM_MAP.get(int(m.group(2)), "April")
    return "April"

def extract_mm_yyyy(dt_str):
    if not dt_str:
        return ""
    m = re.search(r'(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})', str(dt_str))
    if m:
        mm = f"{int(m.group(2)):02d}"
        yy = m.group(3)
        if len(yy) == 2:
            yy = f"20{yy}"
        return f"{mm}/{yy}"
    return str(dt_str).strip()

def init_deposit_tables(conn):
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS deposit_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fin_year TEXT,
                    item_no TEXT,
                    trans_month_yr TEXT,
                    category TEXT,
                    contractor_name TEXT,
                    work_name TEXT,
                    particulars TEXT,
                    opening_balance REAL DEFAULT 0.0,
                    remarks TEXT DEFAULT '',
                    source_ref TEXT DEFAULT ''
                )''')
    c.execute('''CREATE TABLE IF NOT EXISTS deposit_txns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_id INTEGER,
                    fin_year TEXT,
                    month_name TEXT,
                    credit_amt REAL DEFAULT 0.0,
                    debit_amt REAL DEFAULT 0.0,
                    vr_no TEXT DEFAULT '',
                    txn_date TEXT DEFAULT '',
                    vr_date_note TEXT DEFAULT '',
                    txn_ref TEXT DEFAULT ''
                )''')
    for col in ["vr_no", "txn_date", "txn_ref"]:
        try:
            c.execute(f"ALTER TABLE deposit_txns ADD COLUMN {col} TEXT DEFAULT ''")
        except Exception:
            pass
    conn.commit()
def show(conn):
    init_deposit_tables(conn)
    c = conn.cursor()
    prof = get_office_profile(conn)
    c_dict = get_contractor_dict(conn)
    w_dict = get_works_dict(conn)

    st.subheader("📒 R.P.W.A. Form No. 67 — Suspense / Deposit Register")

    c_top1, c_top2 = st.columns([1.5, 3.5])
    fy_list = ["2026-27", "2025-26", "2024-25", "2023-24", "2022-23", "2021-22"]
    sel_fy = c_top1.selectbox("वित्तीय वर्ष चुनें (Financial Year):", fy_list, index=1, key="dep_reg_fy")
    cat_filter = c_top2.radio(
        "स्क्रीन पर देखने के लिए श्रेणी चुनें:",
        ["Earnest Money & Deposit 2nd", "Deposit 5th", "सभी (All)"],
        horizontal=True,
        key="dep_cat_flt"
    )

    tab1, tab2, tab3 = st.tabs([
        "1️⃣ पुराना रजिस्टर / नया आइटम जोड़ें (Opening Balance)",
        "2️⃣ मासिक जमा/निकासी (Credit / Debit व Auto-Sync)",
        "3️⃣ RPWA Form No. 67 रजिस्टर देखें व PDF निकालें"
    ])
    with tab1:
        st.markdown("#### पुराने रजिस्टर का बकाया (Opening Balance) या नया आइटम दर्ज करें:")
        with st.form("add_dep_item_form", clear_on_submit=True):
            r1_1, r1_2, r1_3 = st.columns([1.2, 1.3, 1.5])
            item_no = r1_1.text_input("Item No. (रोमन में, जैसे: I, II, III)", placeholder="उदा: I")
            trans_my = r1_2.text_input("Month from which taken (MM/YYYY)", placeholder="उदा: 08/2026")
            cat_sel = r1_3.selectbox("जमा का प्रकार (Category)", ["Security Deposit / Deposit 2nd", "Deposit 5th"])

            r2_1, r2_2 = st.columns(2)
            firm_opts = ["-- अन्य / हाथ से लिखें --"] + list(c_dict.keys())
            sel_firm = r2_1.selectbox("ठेकेदार / फर्म चुनें:", firm_opts)
            manual_firm = r2_2.text_input("या ठेकेदार का नाम हाथ से लिखें (यदि लिस्ट में न हो):")

            work_opts = ["-- अन्य / हाथ से लिखें --"] + list(w_dict.keys())
            sel_work = st.selectbox("कार्य का नाम चुनें (Work Name):", work_opts)
            particulars_txt = st.text_input(
                "कार्य का नाम (यदि लिस्ट में न हो तो यहाँ लिखें — केवल कार्य का नाम छपेगा):",
                placeholder="उदा: Relining of Sadul Branch..."
            )

            r3_1, r3_2 = st.columns([1.5, 2.5])
            open_bal = r3_1.number_input("Opening Balance of the Year (Rs.)", min_value=0.0, step=100.0)
            init_rem = r3_2.text_input("Vr. No. & Date (यदि कोई हो)", placeholder="उदा: Vr. 12 Dt. 15.04.2025")

            if st.form_submit_button("💾 रजिस्टर में आइटम जोड़ें", type="primary"):
                final_firm = manual_firm.strip() if manual_firm.strip() else ("" if sel_firm == "-- अन्य / हाथ से लिखें --" else sel_firm)
                final_work = particulars_txt.strip() if particulars_txt.strip() else ("" if sel_work == "-- अन्य / हाथ से लिखें --" else sel_work)
                if not final_work:
                    st.error("कृपया कार्य का नाम चुनें या लिखें!")
                else:
                    c.execute(
                        "INSERT INTO deposit_items (fin_year, item_no, trans_month_yr, category, contractor_name, work_name, particulars, opening_balance, remarks) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (sel_fy, item_no.strip() or "I", extract_mm_yyyy(trans_my), cat_sel, final_firm, final_work, final_work, open_bal, init_rem.strip())
                    )
                    conn.commit()
                    st.success(f"कार्य '{final_work[:45]}...' रजिस्टर में जुड़ गया!")
                    st.rerun()
    with tab2:
        st.markdown("#### A. सॉफ्टवेयर की सभी एंट्रीज़ (Menu 2 EMD, Menu 5 Bills व Menu 6 Refund) से ऑटो-सिंक करें:")
        if st.button("🔄 Menu 2 (EMD), Menu 5 (Bills) व Menu 6 (Refund) को एक ही कार्य में सिंक करें"):
            old_auto_ids = [r[0] for r in c.execute(
                "SELECT id FROM deposit_items WHERE fin_year=? AND (source_ref LIKE 'TENDER_%' OR source_ref LIKE 'BILL_%' OR source_ref LIKE 'WORK_%')",
                (sel_fy,)
            ).fetchall()]
            for oid in old_auto_ids:
                c.execute("DELETE FROM deposit_txns WHERE item_id=?", (oid,))
                c.execute("DELETE FROM deposit_items WHERE id=?", (oid,))

            def get_or_create_work_item(firm_n, work_n, cat_group, first_dt_str):
                firm_clean = str(firm_n or "").strip()
                work_clean = str(work_n or "").strip()
                mm_yy = extract_mm_yyyy(first_dt_str)
                if cat_group == "DEP5":
                    row = c.execute(
                        "SELECT id, trans_month_yr FROM deposit_items WHERE fin_year=? AND contractor_name=? AND work_name=? AND category='Deposit 5th'",
                        (sel_fy, firm_clean, work_clean)
                    ).fetchone()
                    cat_title = "Deposit 5th"
                else:
                    row = c.execute(
                        "SELECT id, trans_month_yr FROM deposit_items WHERE fin_year=? AND contractor_name=? AND work_name=? AND category IN ('EMD (Earnest Money)', 'Security Deposit / Deposit 2nd')",
                        (sel_fy, firm_clean, work_clean)
                    ).fetchone()
                    cat_title = "Security Deposit / Deposit 2nd"

                if row:
                    if not str(row[1] or "").strip() and mm_yy:
                        c.execute("UPDATE deposit_items SET trans_month_yr=? WHERE id=?", (mm_yy, row[0]))
                    return row[0]

                ref_tag = f"WORK_{cat_group}_{abs(hash(firm_clean + '|' + work_clean))}"
                c.execute(
                    "INSERT INTO deposit_items (fin_year, item_no, trans_month_yr, category, contractor_name, work_name, particulars, opening_balance, source_ref) VALUES (?, 'I', ?, ?, ?, ?, ?, 0.0, ?)",
                    (sel_fy, mm_yy, cat_title, firm_clean, work_clean, work_clean, ref_tag)
                )
                return c.lastrowid
            txn_added = 0
            t_rows = pd.read_sql_query("SELECT * FROM tenders WHERE status != 'Old_Work'", conn)
            for _, r in t_rows.iterrows():
                amt = float(r.get('amount') or 0)
                if amt > 0:
                    dt_val = str(r.get('deposit_date') or '').strip()
                    m_name = detect_month_name(dt_val)
                    iid = get_or_create_work_item(r['contractor_name'], r['work_name'], "EMD_SD2", dt_val)
                    note_s = f"GRN {r.get('grn_tv_no','')} Dt. {dt_val}".strip()
                    c.execute(
                        "INSERT INTO deposit_txns (item_id, fin_year, month_name, credit_amt, debit_amt, vr_no, txn_date, vr_date_note, txn_ref) VALUES (?, ?, ?, ?, 0.0, '', ?, ?, ?)",
                        (iid, sel_fy, m_name, amt, dt_val, note_s, f"TENDER_{r['id']}")
                    )
                    txn_added += 1

            b_rows = pd.read_sql_query("SELECT * FROM running_bills ORDER BY id ASC", conn)
            for _, r in b_rows.iterrows():
                dt_val = str(r.get('bill_date') or '').strip()
                m_name = detect_month_name(dt_val)
                d2 = float(r.get('deposit_2nd') or 0)
                d5 = float(r.get('deposit_5th') or 0)
                if d2 > 0:
                    iid = get_or_create_work_item(r['contractor_name'], r['work_name'], "EMD_SD2", dt_val)
                    note_s = f"Dt. {dt_val}".strip() if dt_val else ""
                    c.execute(
                        "INSERT INTO deposit_txns (item_id, fin_year, month_name, credit_amt, debit_amt, vr_no, txn_date, vr_date_note, txn_ref) VALUES (?, ?, ?, ?, 0.0, '', ?, ?, ?)",
                        (iid, sel_fy, m_name, d2, dt_val, note_s, f"BILL_SD2_{r['id']}")
                    )
                    txn_added += 1
                if d5 > 0:
                    iid = get_or_create_work_item(r['contractor_name'], r['work_name'], "DEP5", dt_val)
                    note_s = f"Dt. {dt_val}".strip() if dt_val else ""
                    c.execute(
                        "INSERT INTO deposit_txns (item_id, fin_year, month_name, credit_amt, debit_amt, vr_no, txn_date, vr_date_note, txn_ref) VALUES (?, ?, ?, ?, 0.0, '', ?, ?, ?)",
                        (iid, sel_fy, m_name, d5, dt_val, note_s, f"BILL_DEP5_{r['id']}")
                    )
                    txn_added += 1

            ref_rows = pd.read_sql_query("SELECT * FROM tenders WHERE status = 'Refunded'", conn)
            for _, r in ref_rows.iterrows():
                amt = float(r.get('amount') or 0)
                if amt > 0:
                    dt_val = str(r.get('refund_date') or r.get('deposit_date') or '').strip()
                    m_name = detect_month_name(dt_val)
                    iid = get_or_create_work_item(r['contractor_name'], r['work_name'], "EMD_SD2", dt_val)
                    note_s = f"Refund Dt. {dt_val}".strip() if dt_val else "Refunded"
                    c.execute(
                        "INSERT INTO deposit_txns (item_id, fin_year, month_name, credit_amt, debit_amt, vr_no, txn_date, vr_date_note, txn_ref) VALUES (?, ?, ?, 0.0, ?, '', ?, ?, ?)",
                        (iid, sel_fy, m_name, amt, dt_val, note_s, f"REFUND_{r['id']}")
                    )
                    txn_added += 1

            conn.commit()
            st.success(f"सिंक पूरा हुआ! सभी ठेकेदारों के कुल {txn_added} लेन-देन जुड़ गए हैं।")
            st.rerun()
        st.markdown("---")
        st.markdown("#### B. किसी भी कार्य में महीने-वार जमा (Credit) या रिफंड/निकासी (Debit) दर्ज करें:")
        items_df = pd.read_sql_query("SELECT * FROM deposit_items WHERE fin_year = ? ORDER BY contractor_name ASC, id ASC", conn, params=(sel_fy,))
        if items_df.empty:
            st.info("इस वित्तीय वर्ष में अभी कोई कार्य नहीं है। पहले टैब 1 से जोड़ें या ऊपर Auto-Sync दबाएं।")
        else:
            sel_item_id = st.selectbox(
                "ठेकेदार व कार्य चुनें:",
                items_df['id'].tolist(),
                format_func=lambda x: (
                    f"{items_df[items_df['id']==x]['contractor_name'].values[0]}  |  "
                    f"{items_df[items_df['id']==x]['work_name'].values[0][:55]}...  ({items_df[items_df['id']==x]['category'].values[0]})"
                ),
                key="dep_txn_item_sel"
            )

            sel_row = items_df[items_df['id'] == sel_item_id].iloc[0]
            item_txns_all = pd.read_sql_query(
                "SELECT id, month_name, credit_amt, debit_amt, vr_no, txn_date FROM deposit_txns WHERE item_id = ? ORDER BY id ASC",
                conn, params=(sel_item_id,)
            )
            op_v = float(sel_row['opening_balance'] or 0.0)
            cr_v = float(item_txns_all['credit_amt'].sum()) if not item_txns_all.empty else 0.0
            dr_v = float(item_txns_all['debit_amt'].sum()) if not item_txns_all.empty else 0.0
            bal_v = round(op_v + cr_v - dr_v, 2)

            st.info(
                f"**ठेकेदार:** {sel_row['contractor_name']} | **श्रेणी:** {sel_row['category']} | **प्रारंभ माह:** {sel_row['trans_month_yr'] or '-'}\n\n"
                f"**कार्य का नाम:** {sel_row['work_name'] or sel_row['particulars']}"
            )
            mc1, mc2, mc3, mc4 = st.columns(4)
            mc1.metric("Opening Balance", f"Rs. {op_v:,.2f}")
            mc2.metric("कुल जमा (Credits)", f"Rs. {cr_v:,.2f}")
            mc3.metric("कुल निकासी (Debits)", f"Rs. {dr_v:,.2f}")
            mc4.metric("वर्तमान शेष (Balance)", f"Rs. {bal_v:,.2f}")

            if not item_txns_all.empty:
                st.caption("इस कार्य के अब तक के सभी मासिक लेन-देन (Credits व Debits):")
                st.dataframe(item_txns_all, use_container_width=True, hide_index=True)

            with st.form(f"add_dep_txn_form_{sel_item_id}", clear_on_submit=True):
                tc1, tc2, tc3, tc4, tc5 = st.columns([1.2, 1.2, 1.2, 1.2, 1.3])
                m_sel = tc1.selectbox("महीना (Month)", MONTHS_ORDER)
                cr_in = tc2.number_input("नया Credit (जमा Rs.)", min_value=0.0, step=100.0)
                dr_in = tc3.number_input("नया Debit (रिफंड Rs.)", min_value=0.0, step=100.0)
                vr_in = tc4.text_input("Vr. No. (वाउचर नं.)", placeholder="उदा: 14")
                dt_in = tc5.text_input("Date (दिनांक)", placeholder="DD.MM.YYYY")

                if st.form_submit_button("💾 नया मासिक लेन-देन जोड़ें", type="primary"):
                    if cr_in == 0 and dr_in == 0:
                        st.warning("कृपया Credits या Debits में से कोई एक राशि दर्ज करें।")
                    else:
                        vr_clean = vr_in.strip()
                        dt_clean = dt_in.strip()
                        combined_note = f"Vr. {vr_clean} Dt. {dt_clean}".strip() if vr_clean else (f"Dt. {dt_clean}" if dt_clean else "")
                        c.execute(
                            "INSERT INTO deposit_txns (item_id, fin_year, month_name, credit_amt, debit_amt, vr_no, txn_date, vr_date_note) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (sel_item_id, sel_fy, m_sel, cr_in, dr_in, vr_clean, dt_clean, combined_note)
                        )
                        if combined_note:
                            c.execute("UPDATE deposit_items SET remarks = ? WHERE id = ?", (combined_note, sel_item_id))
                        conn.commit()
                        st.success(f"मासिक लेन-देन ({m_sel}) जुड़ गया!")
                        st.rerun()

            if not item_txns_all.empty:
                with st.expander("✏️ किसी मौजूदा लेन-देन का Vr. No. / Date / राशि सुधारें या डिलीट करें", expanded=False):
                    edit_tid = st.selectbox(
                        "सुधारने के लिए Transaction चुनें:",
                        item_txns_all['id'].tolist(),
                        format_func=lambda tid: (
                            f"ID {tid} | {item_txns_all[item_txns_all['id']==tid]['month_name'].values[0]} | "
                            f"Cr: {item_txns_all[item_txns_all['id']==tid]['credit_amt'].values[0]} | "
                            f"Dr: {item_txns_all[item_txns_all['id']==tid]['debit_amt'].values[0]} | "
                            f"Dt: {item_txns_all[item_txns_all['id']==tid]['txn_date'].values[0]}"
                        )
                    )
                    trow = item_txns_all[item_txns_all['id'] == edit_tid].iloc[0]
                    with st.form(f"edit_txn_form_{edit_tid}"):
                        ec1, ec2, ec3, ec4, ec5 = st.columns([1.2, 1.2, 1.2, 1.2, 1.3])
                        em = ec1.selectbox("महीना", MONTHS_ORDER, index=MONTHS_ORDER.index(trow['month_name']) if trow['month_name'] in MONTHS_ORDER else 0)
                        ecr = ec2.number_input("Credit Rs.", value=float(trow['credit_amt'] or 0.0), step=100.0)
                        edr = ec3.number_input("Debit Rs.", value=float(trow['debit_amt'] or 0.0), step=100.0)
                        evr = ec4.text_input("Vr. No.", value=str(trow['vr_no'] or ""))
                        edt = ec5.text_input("Date", value=str(trow['txn_date'] or ""))
                        b_u, b_d = st.columns(2)
                        if b_u.form_submit_button("✅ लेन-देन अपडेट करें"):
                            cnote = f"Vr. {evr.strip()} Dt. {edt.strip()}".strip() if evr.strip() else (f"Dt. {edt.strip()}" if edt.strip() else "")
                            c.execute("UPDATE deposit_txns SET month_name=?, credit_amt=?, debit_amt=?, vr_no=?, txn_date=?, vr_date_note=? WHERE id=?",
                                      (em, ecr, edr, evr.strip(), edt.strip(), cnote, edit_tid))
                            conn.commit()
                            st.success("लेन-देन अपडेट हो गया!")
                            st.rerun()
                        if b_d.form_submit_button("❌ यह लेन-देन डिलीट करें"):
                            c.execute("DELETE FROM deposit_txns WHERE id=?", (edit_tid,))
                            conn.commit()
                            st.rerun()
    with tab3:
        all_items_df = pd.read_sql_query(
            "SELECT * FROM deposit_items WHERE fin_year = ? ORDER BY contractor_name ASC, id ASC",
            conn, params=(sel_fy,)
        )
        if all_items_df.empty:
            st.info("इस वित्तीय वर्ष में कोई रिकॉर्ड उपलब्ध नहीं है।")
            return

        txns_df = pd.read_sql_query("SELECT * FROM deposit_txns WHERE fin_year = ?", conn, params=(sel_fy,))

        def prepare_register_rows(sub_items_df):
            rows_out = list()
            roman_counter = 1
            last_contractor = None
            for _, it in sub_items_df.iterrows():
                c_name = str(it['contractor_name'] or "अन्य ठेकेदार").strip()
                if c_name != last_contractor:
                    roman_counter = 1
                    last_contractor = c_name
                roman_no = int_to_roman(roman_counter)
                roman_counter += 1

                iid = int(it['id'])
                op_bal = float(it['opening_balance'] or 0.0)
                running_bal = op_bal
                it_txns = txns_df[txns_df['item_id'] == iid] if not txns_df.empty else pd.DataFrame()

                m_data = dict()
                vr_notes = list()
                for m in MONTHS_ORDER:
                    m_sub = it_txns[it_txns['month_name'] == m] if not it_txns.empty else pd.DataFrame()
                    cr = float(m_sub['credit_amt'].sum()) if not m_sub.empty else 0.0
                    dr = float(m_sub['debit_amt'].sum()) if not m_sub.empty else 0.0
                    running_bal = round(running_bal + cr - dr, 2)
                    m_data[m] = {"cr": cr, "dr": dr, "cl": running_bal}
                    if not m_sub.empty:
                        for _, tr in m_sub.iterrows():
                            v_s = str(tr.get('vr_no') or "").strip()
                            d_s = str(tr.get('txn_date') or "").strip()
                            lbl = f"Vr. {v_s} Dt. {d_s}".strip() if v_s else (f"Dt. {d_s}" if d_s else str(tr.get('vr_date_note') or "").strip())
                            if lbl and lbl not in vr_notes:
                                vr_notes.append(lbl)

                if not vr_notes and str(it['remarks'] or "").strip():
                    vr_notes.append(str(it['remarks']).strip())

                w_disp = str(it['work_name'] or it['particulars'] or "").strip()
                mm_yy_disp = extract_mm_yyyy(it['trans_month_yr'])

                rows_out.append({
                    "id": iid,
                    "roman_no": roman_no,
                    "contractor": c_name,
                    "trans_my": mm_yy_disp,
                    "category": it['category'],
                    "work_only": w_disp,
                    "opening": op_bal,
                    "months": m_data,
                    "closing": running_bal,
                    "vr_date_only": "; ".join(vr_notes)
                })
            return rows_out

        if cat_filter == "Earnest Money & Deposit 2nd":
            view_items = all_items_df[all_items_df['category'].isin(["EMD (Earnest Money)", "Security Deposit / Deposit 2nd"])]
        elif cat_filter == "Deposit 5th":
            view_items = all_items_df[all_items_df['category'] == "Deposit 5th"]
        else:
            view_items = all_items_df

        view_rows = prepare_register_rows(view_items)
        if view_rows:
            summary_list = list()
            for r in view_rows:
                tot_cr = sum(r['months'][m]['cr'] for m in MONTHS_ORDER)
                tot_dr = sum(r['months'][m]['dr'] for m in MONTHS_ORDER)
                summary_list.append({
                    "Item No.": r['roman_no'],
                    "Month": r['trans_my'],
                    "ठेकेदार / फर्म": r['contractor'],
                    "कार्य का नाम (Particulars)": r['work_only'],
                    "Opening Bal.": f"{r['opening']:.2f}",
                    "Total Credits": f"{tot_cr:.2f}",
                    "Total Debits": f"{tot_dr:.2f}",
                    "Closing Bal.": f"{r['closing']:.2f}",
                    "Vr. No. & Date": r['vr_date_only']
                })
            st.dataframe(pd.DataFrame(summary_list), use_container_width=True, hide_index=True)
        else:
            st.info("इस श्रेणी में कोई एंट्री नहीं है।")

        st.markdown("---")
        b_c1, b_c2, b_c3 = st.columns(3)
        next_fy_idx = max(0, fy_list.index(sel_fy) - 1)
        next_fy = fy_list[next_fy_idx]

        if b_c1.button(f"⏭️ बकाया बैलेंस अगले वर्ष ({next_fy}) में ले जाएं"):
            all_reg = prepare_register_rows(all_items_df)
            cf_cnt = 0
            for r in all_reg:
                if r['closing'] > 0:
                    cf_ref = f"CF_{sel_fy}_{r['id']}"
                    exists = c.execute("SELECT id FROM deposit_items WHERE fin_year=? AND source_ref=?", (next_fy, cf_ref)).fetchone()
                    if not exists:
                        c.execute(
                            "INSERT INTO deposit_items (fin_year, item_no, trans_month_yr, category, contractor_name, work_name, particulars, opening_balance, remarks, source_ref) SELECT ?, ?, trans_month_yr, category, contractor_name, work_name, particulars, ?, ?, ? FROM deposit_items WHERE id = ?",
                            (next_fy, r['roman_no'], r['closing'], f"B/F {sel_fy}", cf_ref, r['id'])
                        )
                        cf_cnt += 1
            conn.commit()
            st.success(f"{cf_cnt} बकाया आइटम अगले वर्ष ({next_fy}) में जुड़ गए!")
        def export_rpwa67_pdf(rows_to_print, reg_title, file_tag):
            if not rows_to_print:
                st.warning(f"{reg_title} के लिए कोई रिकॉर्ड उपलब्ध नहीं है।")
                return

            left_months = ["April", "May", "June", "July", "August", "September"]
            right_months = ["October", "November", "December", "January", "February", "March", "Supp. March"]

            def build_left_page():
                m_headers = "".join([f'<th colspan="3" style="text-align:center;">{m}</th>' for m in left_months])
                sub_headers = "".join(['<th>Credits<br>Rs.</th><th>Debits<br>Rs.</th><th>Closing<br>Rs.</th>' for _ in left_months])
                body_html = ""
                last_c = None
                total_cols_span = 4 + (len(left_months) * 3)
                for r in rows_to_print:
                    if r['contractor'] != last_c:
                        last_c = r['contractor']
                        body_html += f'<tr style="background:#f1f5f9;"><td colspan="{total_cols_span}" style="font-weight:bold; font-size:10px; padding:4px 6px;">ठेकेदार / फर्म : {last_c}</td></tr>'
                    cells = ""
                    for m in left_months:
                        md = r['months'][m]
                        cr_s = f"{md['cr']:.0f}" if md['cr'] > 0 else ""
                        dr_s = f"{md['dr']:.0f}" if md['dr'] > 0 else ""
                        cl_s = f"{md['cl']:.0f}"
                        cells += f'<td style="text-align:right;">{cr_s}</td><td style="text-align:right;">{dr_s}</td><td style="text-align:right; font-weight:bold;">{cl_s}</td>'
                    body_html += f'<tr><td style="text-align:center; font-weight:bold;">{r["roman_no"]}</td><td style="text-align:center;">{r["trans_my"]}</td><td>{r["work_only"]}</td><td style="text-align:right; font-weight:bold;">{r["opening"]:.0f}</td>{cells}</tr>'
                tot_open = sum(r['opening'] for r in rows_to_print)
                tot_cells = "".join([
                    f'<td style="text-align:right; font-weight:bold;">{sum(r["months"][m]["cr"] for r in rows_to_print):.0f}</td>'
                    f'<td style="text-align:right; font-weight:bold;">{sum(r["months"][m]["dr"] for r in rows_to_print):.0f}</td>'
                    f'<td style="text-align:right; font-weight:bold;">{sum(r["months"][m]["cl"] for r in rows_to_print):.0f}</td>'
                    for m in left_months
                ])
                body_html += f'<tr style="background:#e2e8f0; font-weight:bold;"><td colspan="3" style="text-align:right;">Total :-</td><td style="text-align:right;">{tot_open:.0f}</td>{tot_cells}</tr>'
                return (
                    '<div style="page-break-after: always;"><div style="display:flex; justify-content:space-between; align-items:flex-end; margin-bottom:4px;">'
                    f'<div style="font-size:10px; font-weight:bold;">{prof["office_name_hi"]}, {prof["city_hi"]}<br>Financial Year: {sel_fy}</div>'
                    '<div style="text-align:center;"><div style="font-size:14px; font-weight:bold;">Rajasthan Government Public Works Department</div>'
                    f'<div style="font-size:11px; font-weight:bold;">{reg_title} — LEFT PAGE (APRIL TO SEPTEMBER)</div></div>'
                    '<div style="font-size:10px; font-weight:bold; text-align:right;">R.P.W.A. Form No. 67</div></div>'
                    '<table><thead><tr><th rowspan="2" style="width:4%; text-align:center;">Item<br>No.</th><th rowspan="2" style="width:5%; text-align:center;">Month from<br>which taken</th>'
                    f'<th rowspan="2" style="width:27%;">Particulars of Items</th><th rowspan="2" style="width:6%; text-align:right;">Opening<br>Balance</th>{m_headers}</tr><tr>{sub_headers}</tr></thead><tbody>{body_html}</tbody></table></div>'
                )
            def build_right_page():
                m_headers = "".join([f'<th colspan="3" style="text-align:center;">{m}</th>' for m in right_months])
                sub_headers = "".join(['<th>Credits<br>Rs.</th><th>Debits<br>Rs.</th><th>Closing<br>Rs.</th>' for _ in right_months])
                body_html = ""
                last_c = None
                total_cols_span = 2 + (len(right_months) * 3) + 2
                for r in rows_to_print:
                    if r['contractor'] != last_c:
                        last_c = r['contractor']
                        body_html += f'<tr style="background:#f1f5f9;"><td colspan="{total_cols_span}" style="font-weight:bold; font-size:10px; padding:4px 6px;">ठेकेदार / फर्म : {last_c}</td></tr>'
                    cells = ""
                    for m in right_months:
                        md = r['months'][m]
                        cr_s = f"{md['cr']:.0f}" if md['cr'] > 0 else ""
                        dr_s = f"{md['dr']:.0f}" if md['dr'] > 0 else ""
                        cl_s = f"{md['cl']:.0f}"
                        cells += f'<td style="text-align:right;">{cr_s}</td><td style="text-align:right;">{dr_s}</td><td style="text-align:right; font-weight:bold;">{cl_s}</td>'
                    body_html += f'<tr><td style="text-align:center; font-weight:bold;">{r["roman_no"]}</td><td>{r["work_only"]}</td>{cells}<td style="text-align:right; font-weight:bold; background:#f8fafc;">{r["closing"]:.0f}</td><td>{r["vr_date_only"]}</td></tr>'
                tot_close = sum(r['closing'] for r in rows_to_print)
                tot_cells = "".join([
                    f'<td style="text-align:right; font-weight:bold;">{sum(r["months"][m]["cr"] for r in rows_to_print):.0f}</td>'
                    f'<td style="text-align:right; font-weight:bold;">{sum(r["months"][m]["dr"] for r in rows_to_print):.0f}</td>'
                    f'<td style="text-align:right; font-weight:bold;">{sum(r["months"][m]["cl"] for r in rows_to_print):.0f}</td>'
                    for m in right_months
                ])
                body_html += f'<tr style="background:#e2e8f0; font-weight:bold;"><td colspan="2" style="text-align:right;">Total :-</td>{tot_cells}<td style="text-align:right;">{tot_close:.0f}</td><td></td></tr>'
                return (
                    '<div><div style="display:flex; justify-content:space-between; align-items:flex-end; margin-bottom:4px;">'
                    f'<div style="font-size:10px; font-weight:bold;">{prof["office_name_hi"]}, {prof["city_hi"]}<br>Financial Year: {sel_fy}</div>'
                    '<div style="text-align:center;"><div style="font-size:14px; font-weight:bold;">Rajasthan Government Public Works Department</div>'
                    f'<div style="font-size:11px; font-weight:bold;">{reg_title} — RIGHT PAGE (OCTOBER TO MARCH &amp; SUPP. MARCH)</div></div>'
                    '<div style="font-size:10px; font-weight:bold; text-align:right;">R.P.W.A. Form No. 67</div></div>'
                    '<table><thead><tr><th rowspan="2" style="width:4%; text-align:center;">Item<br>No.</th><th rowspan="2" style="width:20%;">Particulars of Items</th>'
                    f'{m_headers}<th rowspan="2" style="width:6%; text-align:right;">Closing<br>Balance</th>'
                    f'<th rowspan="2" style="width:10%;">How adjusted &amp;<br>Remarks (Vr. No. &amp; Dt.)</th></tr><tr>{sub_headers}</tr></thead><tbody>{body_html}</tbody></table></div>'
                )

            full_html = (
                '<!DOCTYPE html><html lang="hi"><head><meta charset="UTF-8">'
                f'<title>{reg_title}</title><style>@page {{ size: A4 landscape; margin: 6mm; }}'
                'body { font-family: "Segoe UI", Arial, sans-serif; font-size: 8.5px; color: #000; margin: 0; }'
                'table { width: 100%; border-collapse: collapse; } th, td { border: 1px solid #000; padding: 3px 4px; vertical-align: top; }'
                'th { background: #f1f5f9; font-weight: bold; } tr { page-break-inside: avoid; }</style></head><body>'
                + build_left_page() + build_right_page() + '</body></html>'
            )

            dl_dir = os.path.join(os.path.expanduser("~"), "Downloads")
            os.makedirs(dl_dir, exist_ok=True)
            temp_html = os.path.join(dl_dir, f"_temp_{file_tag}.html")
            pdf_path = os.path.join(dl_dir, f"{file_tag}_{sel_fy}.pdf")
            if os.path.exists(pdf_path):
                try:
                    os.remove(pdf_path)
                except Exception:
                    pdf_path = os.path.join(dl_dir, f"{file_tag}_{sel_fy}_{datetime.now().strftime('%H%M%S')}.pdf")

            tmp_profile = os.path.join(dl_dir, "_temp_browser_prof")
            with open(temp_html, "w", encoding="utf-8") as f:
                f.write(full_html)

            browser_exe = None
            for exe_name in ["msedge.exe", "chrome.exe"]:
                for root_key in [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]:
                    try:
                        with winreg.OpenKey(root_key, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe_name}") as k:
                            val, _ = winreg.QueryValueEx(k, "")
                            if val and os.path.exists(val):
                                browser_exe = val
                                break
                    except Exception:
                        pass
                if browser_exe:
                    break

            pdf_ok = False
            if browser_exe:
                file_uri = "file:///" + temp_html.replace("\\", "/")
                for h_flag in ["--headless", "--headless=new"]:
                    try:
                        subprocess.run(
                            [browser_exe, h_flag, "--disable-gpu", "--no-first-run", "--no-pdf-header-footer",
                             f"--user-data-dir={tmp_profile}", f"--print-to-pdf={pdf_path}", file_uri],
                            capture_output=True, text=True, timeout=25, creationflags=0x08000000
                        )
                        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 500:
                            pdf_ok = True
                            break
                    except Exception:
                        pass

            shutil.rmtree(tmp_profile, ignore_errors=True)
            if pdf_ok:
                try:
                    os.remove(temp_html)
                except Exception:
                    pass
                st.success(f"✅ {os.path.basename(pdf_path)} आपके Downloads फोल्डर में सेव हो गई है!")
            else:
                fallback = os.path.join(dl_dir, f"{file_tag}_{sel_fy}.html")
                os.replace(temp_html, fallback)
                webbrowser.open(fallback)
                st.warning("⚠️ ब्राउज़र खुला है — Ctrl+P दबाकर PDF सेव करें।")

        if b_c2.button("📥 PDF: Earnest Money & Deposit 2nd", type="primary"):
            emd_sd2_items = all_items_df[all_items_df['category'].isin(["EMD (Earnest Money)", "Security Deposit / Deposit 2nd"])]
            export_rpwa67_pdf(
                prepare_register_rows(emd_sd2_items),
                "DEPOSIT REGISTER — EARNEST MONEY & SECURITY DEPOSIT (2nd)",
                "RPWA_67_EMD_and_Deposit_2nd"
            )

        if b_c3.button("📥 PDF: Deposit 5th (अलग रजिस्टर)", type="primary"):
            dep5_items = all_items_df[all_items_df['category'] == "Deposit 5th"]
            export_rpwa67_pdf(
                prepare_register_rows(dep5_items),
                "DEPOSIT REGISTER — DEPOSIT 5th",
                "RPWA_67_Deposit_5th"
            )
