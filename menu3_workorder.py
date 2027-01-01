import streamlit as st
import pandas as pd
from datetime import date
from db_manager import get_head_options, get_contractor_dict

def show(conn):
    c = conn.cursor()
    extra_cols = [
        ("wo_pro_1", "REAL DEFAULT 0.0"),
        ("wo_pro_2", "REAL DEFAULT 0.0"),
        ("wo_pro_3", "REAL DEFAULT 0.0"),
        ("stipulated_start", "TEXT DEFAULT ''"),
        ("stipulated_comp", "TEXT DEFAULT ''"),
        ("actual_start", "TEXT DEFAULT ''"),
        ("actual_comp", "TEXT DEFAULT ''"),
        ("boq_amount", "REAL DEFAULT 0.0"),
        ("tender_premium", "REAL DEFAULT 0.0")
    ]
    for col, dtype in extra_cols:
        try:
            c.execute(f"ALTER TABLE tenders ADD COLUMN {col} {dtype}")
        except Exception:
            pass
    conn.commit()

    st.subheader("Issue Work Order (वर्क ऑर्डर जारी करें और बजट हेड में राशि बांटें)")
    df = pd.read_sql_query("SELECT * FROM tenders WHERE status != 'Old_Work'", conn)
    head_opts = get_head_options(conn)
    c_dict = get_contractor_dict(conn)
    
    if df.empty:
        st.warning("पहले मेनू 2 में जाकर टेंडर और ठेकेदारों की EMD एंट्री सेव करें।")
        return

    selected_work = st.selectbox("1. कार्य चुनें (Name of Work):", df['work_name'].unique(), key="wo_work_sel")
    st.info(f"**चुना गया कार्य:** {selected_work}")

    # Master Data (works_master) se A&F Amount aur TS Amount nikalna
    wm_df = pd.read_sql_query(
        "SELECT af_no, af_date, af_amount, ts_amount FROM works_master WHERE work_name = ?",
        conn,
        params=(selected_work,)
    )
    if not wm_df.empty:
        w_m = wm_df.iloc[0]
        af_no_val = str(w_m.get('af_no') or "-")
        af_dt_val = str(w_m.get('af_date') or "-")
        af_amt_val = float(w_m.get('af_amount') or 0.0)
        ts_amt_val = float(w_m.get('ts_amount') or 0.0)

        m1, m2, m3 = st.columns(3)
        m1.metric("A&F No. & Date", f"{af_no_val} ({af_dt_val})")
        m2.metric("A&F Amount (Master Data)", f"Rs. {af_amt_val:,.2f}")
        m3.metric("TS Amount (Master Data)", f"Rs. {ts_amt_val:,.2f}")
    else:
        st.caption("ℹ️ यह कार्य Work Master (Menu 1) में दर्ज नहीं है या इसका A&F / TS Amount नहीं भरा गया है।")

    work_df = df[df['work_name'] == selected_work]
    st.dataframe(work_df[['id', 'contractor_name', 'grn_tv_no', 'deposit_date', 'amount', 'status']], use_container_width=True)
    
    c_top1, c_top2 = st.columns([3, 2])
    allotted_contractor = c_top1.selectbox("2. जिस ठेकेदार/फर्म को Work Order देना है, उसे चुनें:", work_df['contractor_name'].unique(), key="wo_firm_sel")
    head_scheme = c_top2.radio(
        "3. बजट हेड प्रकार चुनें (2700 / 4700):",
        ["2700 Head (केवल 1 हेड, बिना Prorata)", "4700 Head (3 हेड + Auto 4% Prorata)"],
        key="wo_scheme_radio"
    )
    is_4700 = "4700" in head_scheme

    firm_row = work_df[work_df['contractor_name'] == allotted_contractor].iloc[0]
    auto_addr = firm_row['contractor_address'] if firm_row['contractor_address'] else c_dict.get(allotted_contractor, "")
    
    c_addr = st.text_input("फर्म का पता (Address)", value=auto_addr, key="wo_addr_in")
    st.markdown("#### वर्क ऑर्डर राशि गणना (BOQ + T.P. %) व बजट हेड आवंटन:")

    b_col1, b_col2, b_col3 = st.columns([1.8, 1.4, 1.8])
    saved_boq = float(firm_row.get('boq_amount', 0.0) or 0.0)
    saved_tp = float(firm_row.get('tender_premium', 0.0) or 0.0)
    saved_wo = float(firm_row.get('wo_amount', 0.0) or 0.0)

    boq_amt = b_col1.number_input(
        "BOQ Amount (Rs.):",
        min_value=0.0,
        value=saved_boq,
        step=1000.0,
        key=f"wo_boq_{selected_work}_{allotted_contractor}"
    )
    tp_percent = b_col2.number_input(
        "T.P. (%) (जैसे -40 या +40):",
        min_value=-100.0,
        max_value=500.0,
        value=saved_tp,
        step=0.01,
        format="%.2f",
        key=f"wo_tp_{selected_work}_{allotted_contractor}"
    )

    if boq_amt > 0:
        calc_wo_amt = float(round(boq_amt * (1.0 + (tp_percent / 100.0))))
    else:
        calc_wo_amt = float(round(saved_wo))

    tp_label = f"{tp_percent:+.2f}%" if tp_percent != 0 else "0.00% (At Par)"
    b_col3.info(f"**Work Order Amount:** Rs. {calc_wo_amt:,.2f}\n\n**T.P. Status:** {tp_label}")

    if is_4700:
        am1, am2, am3 = st.columns([1.8, 1.4, 1.8])
        wo_total = am1.number_input(
            "Work Order Amount (Rs.):",
            min_value=0.0,
            value=calc_wo_amt,
            step=1000.0,
            key=f"wo_tot_4700_{int(calc_wo_amt)}"
        )
        auto_pro_chk = am2.checkbox("4% Prorata लागू करें", value=True, key="wo_pro_chk_4700")
        pro_top_placeholder = am3.empty()

        r1_c1, r1_c2, r1_c3 = st.columns([2.4, 1.4, 1.4])
        h1 = r1_c1.selectbox("Budget Head 1", head_opts, key="wo_h1_4700")
        a1 = r1_c2.number_input("Head 1 राशि (Rs.)", min_value=0.0, step=500.0, key="wo_a1_4700")
        def_p1 = float(round(a1 * 0.04)) if auto_pro_chk else 0.0
        p1 = r1_c3.number_input("Head 1 Prorata (4%)", min_value=0.0, value=def_p1, step=1.0, key=f"wo_p1_{int(round(a1))}_{auto_pro_chk}")

        r2_c1, r2_c2, r2_c3 = st.columns([2.4, 1.4, 1.4])
        h2 = r2_c1.selectbox("Budget Head 2", head_opts, key="wo_h2_4700")
        a2 = r2_c2.number_input("Head 2 राशि (Rs.)", min_value=0.0, step=500.0, key="wo_a2_4700")
        def_p2 = float(round(a2 * 0.04)) if auto_pro_chk else 0.0
        p2 = r2_c3.number_input("Head 2 Prorata (4%)", min_value=0.0, value=def_p2, step=1.0, key=f"wo_p2_{int(round(a2))}_{auto_pro_chk}")

        r3_c1, r3_c2, r3_c3 = st.columns([2.4, 1.4, 1.4])
        h3 = r3_c1.selectbox("Budget Head 3", head_opts, key="wo_h3_4700")
        a3 = r3_c2.number_input("Head 3 राशि (Rs.)", min_value=0.0, step=500.0, key="wo_a3_4700")
        def_p3 = float(round(a3 * 0.04)) if auto_pro_chk else 0.0
        p3 = r3_c3.number_input("Head 3 Prorata (4%)", min_value=0.0, value=def_p3, step=1.0, key=f"wo_p3_{int(round(a3))}_{auto_pro_chk}")

        heads_amt_sum = round(a1 + a2 + a3, 2)
        sub_pro_sum = float(round(p1 + p2 + p3))
        heads_pro_sum = (sub_pro_sum if sub_pro_sum > 0 else float(round(wo_total * 0.04))) if auto_pro_chk else 0.0
        final_wo_prorata = pro_top_placeholder.number_input(
            "कुल Prorata (4% Auto / नीचे के प्रोरैटा का योग)",
            min_value=0.0,
            value=heads_pro_sum,
            step=1.0,
            key=f"wo_pro_sum_{int(round(wo_total))}_{int(sub_pro_sum)}_{auto_pro_chk}"
        )
    else:
        am1, _ = st.columns([2, 3])
        wo_total = am1.number_input(
            "Work Order Amount (Rs.):",
            min_value=0.0,
            value=calc_wo_amt,
            step=1000.0,
            key=f"wo_tot_2700_{int(calc_wo_amt)}"
        )
        final_wo_prorata = 0.0

        r1_c1, r1_c2 = st.columns([3, 2])
        h1 = r1_c1.selectbox("Budget Head (2700 Head)", head_opts, key="wo_h1_2700")
        a1 = r1_c2.number_input("Head राशि (Rs.)", min_value=0.0, value=float(wo_total), step=500.0, key=f"wo_a1_2700_{int(round(wo_total))}")
        p1 = 0.0
        h2 = "-- हेड चुनें --"
        a2 = p2 = 0.0
        h3 = "-- हेड चुनें --"
        a3 = p3 = 0.0
        heads_amt_sum = round(a1, 2)
    wo_rounded = round(wo_total, 2)
    diff_amt = round(wo_rounded - heads_amt_sum, 2)
    if abs(diff_amt) > 0.01:
        st.error(f"⚠️ Work Order Amount not match! (WO राशि: Rs. {wo_rounded:,.2f} | नीचे हेड का कुल योग: Rs. {heads_amt_sum:,.2f} | अंतर: Rs. {diff_amt:,.2f})")
    elif wo_rounded > 0:
        st.success(f"✅ Work Order Amount Matched! (Rs. {wo_rounded:,.2f})")

    st.markdown("#### कार्य की समय-सारणी (Work Schedule Dates):")
    d1, d2, d3, d4 = st.columns(4)
    stip_start = d1.text_input("Stipulated Start Date", value=str(firm_row.get('stipulated_start', '') or ""), placeholder="DD.MM.YYYY", key="wo_ss")
    stip_comp = d2.text_input("Stipulated Completion Date", value=str(firm_row.get('stipulated_comp', '') or ""), placeholder="DD.MM.YYYY", key="wo_sc")
    act_start = d3.text_input("Actual Start Date", value=str(firm_row.get('actual_start', '') or ""), placeholder="DD.MM.YYYY", key="wo_as")
    act_comp = d4.text_input("Actual Completion Date", value=str(firm_row.get('actual_comp', '') or ""), placeholder="DD.MM.YYYY (वैकल्पिक)", key="wo_ac")

    w1, w2 = st.columns(2)
    wo_no = w1.text_input("Work Order No.", value=str(firm_row.get('wo_no', '') or ""), key="wo_no_in")
    wo_date = w2.date_input("Work Order Date", value=date.today(), format="DD.MM.YYYY", key="wo_dt_in")

    if st.button("💾 वर्क ऑर्डर सेव व कन्फर्म करें", type="primary"):
        if abs(diff_amt) > 0.01:
            st.error("❌ Work Order Amount not match! कृपया पहले ऊपर की Work Order Amount और नीचे के हेड का टोटल बराबर करें।")
        else:
            h1_val = "" if h1 == "-- हेड चुनें --" else h1
            h2_val = "" if h2 == "-- हेड चुनें --" else h2
            h3_val = "" if h3 == "-- हेड चुनें --" else h3

            c.execute('''UPDATE tenders SET
                            status = 'Allotted', contractor_address = ?,
                            wo_no = ?, wo_date = ?, boq_amount = ?, tender_premium = ?,
                            wo_amount = ?, wo_prorata = ?,
                            wo_head_1 = ?, wo_amt_1 = ?, wo_pro_1 = ?,
                            wo_head_2 = ?, wo_amt_2 = ?, wo_pro_2 = ?,
                            wo_head_3 = ?, wo_amt_3 = ?, wo_pro_3 = ?,
                            stipulated_start = ?, stipulated_comp = ?, actual_start = ?, actual_comp = ?
                         WHERE work_name = ? AND contractor_name = ?''',
                      (c_addr.strip(), wo_no.strip(), wo_date.strftime("%d.%m.%Y"),
                       float(boq_amt), float(tp_percent),
                       wo_total, float(round(final_wo_prorata)),
                       h1_val, a1, float(round(p1)),
                       h2_val, a2, float(round(p2)),
                       h3_val, a3, float(round(p3)),
                       stip_start.strip(), stip_comp.strip(), act_start.strip(), act_comp.strip(),
                       selected_work, allotted_contractor))
            c.execute("UPDATE tenders SET status = 'Refundable' WHERE work_name = ? AND contractor_name != ?", (selected_work, allotted_contractor))
            conn.commit()
            st.success(f"वर्क ऑर्डर सेव हो गया! BOQ: {boq_amt:.2f} | T.P.: {tp_percent:+.2f}% | WO: {wo_total:.2f} | Prorata: {final_wo_prorata:.2f}")
            st.rerun()

    st.markdown("---")
    st.markdown("### जारी किए गए वर्क ऑर्डर (Allotted Works List):")
    allotted_list = pd.read_sql_query("SELECT * FROM tenders WHERE status = 'Allotted' ORDER BY id DESC", conn)
    if not allotted_list.empty:
        for col in ['wo_prorata', 'wo_pro_1', 'wo_pro_2', 'wo_pro_3', 'boq_amount', 'tender_premium']:
            if col not in allotted_list.columns:
                allotted_list[col] = 0.0
            allotted_list[col] = allotted_list[col].fillna(0.0)
        for dcol in ['stipulated_start', 'stipulated_comp', 'actual_start', 'actual_comp']:
            if dcol not in allotted_list.columns:
                allotted_list[dcol] = ""
            allotted_list[dcol] = allotted_list[dcol].fillna("")

        f_c1, f_c2 = st.columns([2, 2])
        show_wo_pro = f_c1.checkbox("✅ With Prorata दिखाएं (टिक हटाने पर Without Prorata दिखेगा)", value=True, key="wo_tbl_pro_chk")
        wo_head_flt = f_c2.radio("फ़िल्टर:", ["सभी कार्य (All)", "केवल 4700 Head", "केवल 2700 Head"], horizontal=True, key="wo_tbl_head_flt")

        disp_wo_list = allotted_list.copy()
        if wo_head_flt == "केवल 4700 Head":
            disp_wo_list = disp_wo_list[disp_wo_list['wo_head_1'].fillna('').str.strip().str.startswith('4700') | (disp_wo_list['wo_prorata'] > 0)]
        elif wo_head_flt == "केवल 2700 Head":
            disp_wo_list = disp_wo_list[disp_wo_list['wo_head_1'].fillna('').str.strip().str.startswith('2700') & (disp_wo_list['wo_prorata'] == 0)]

        if not disp_wo_list.empty:
            if show_wo_pro:
                disp_wo_list['Total_With_Prorata'] = disp_wo_list['wo_amount'] + disp_wo_list['wo_prorata']
                show_cols = [
                    'id', 'work_name', 'contractor_name', 'wo_no', 'wo_date',
                    'boq_amount', 'tender_premium', 'wo_amount', 'wo_prorata', 'Total_With_Prorata',
                    'stipulated_start', 'stipulated_comp', 'actual_start', 'actual_comp'
                ]
            else:
                show_cols = [
                    'id', 'work_name', 'contractor_name', 'wo_no', 'wo_date',
                    'boq_amount', 'tender_premium', 'wo_amount',
                    'stipulated_start', 'stipulated_comp', 'actual_start', 'actual_comp'
                ]
            st.dataframe(disp_wo_list[show_cols], use_container_width=True, hide_index=True)
        else:
            st.info(f"'{wo_head_flt}' के अंतर्गत अभी कोई वर्क ऑर्डर दर्ज नहीं है।")

        with st.expander("✏️ वर्क ऑर्डर या कार्य की तारीखें अपडेट करें (Edit Dates)", expanded=False):
            sel_wid = st.selectbox(
                "सुधारने के लिए वर्क ऑर्डर चुनें:",
                allotted_list['id'].tolist(),
                format_func=lambda x: f"ID {x} | {allotted_list[allotted_list['id']==x]['contractor_name'].values[0]} | WO: {allotted_list[allotted_list['id']==x]['wo_no'].values[0]}",
                key="edit_wo_sel_id"
            )
            erow = allotted_list[allotted_list['id'] == sel_wid].iloc[0]
            with st.form(f"edit_wo_dates_form_{sel_wid}"):
                ed1, ed2, ed3, ed4 = st.columns(4)
                n_ss = ed1.text_input("Stipulated Start", value=str(erow['stipulated_start'] or ""))
                n_sc = ed2.text_input("Stipulated Completion", value=str(erow['stipulated_comp'] or ""))
                n_as = ed3.text_input("Actual Start", value=str(erow['actual_start'] or ""))
                n_ac = ed4.text_input("Actual Completion", value=str(erow['actual_comp'] or ""))
                if st.form_submit_button("💾 तारीखें अपडेट करें"):
                    c.execute('''UPDATE tenders SET stipulated_start=?, stipulated_comp=?, actual_start=?, actual_comp=? WHERE id=?''',
                              (n_ss.strip(), n_sc.strip(), n_as.strip(), n_ac.strip(), sel_wid))
                    conn.commit()
                    st.success("तारीखें अपडेट हो गईं!")
                    st.rerun()
