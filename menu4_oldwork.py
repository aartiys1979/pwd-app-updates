import streamlit as st
import pandas as pd
from db_manager import get_head_options, get_contractor_dict, get_works_dict

def show(conn):
    c = conn.cursor()
    for col in ["wo_pro_1", "wo_pro_2", "wo_pro_3", "af_amount", "ts_amount"]:
        try:
            c.execute(f"ALTER TABLE tenders ADD COLUMN {col} REAL DEFAULT 0.0")
        except Exception:
            pass
    conn.commit()

    st.subheader("पुराने चल रहे कार्य व उनके बजट हेड जोड़ें")
    head_opts = get_head_options(conn)
    c_dict = get_contractor_dict(conn)
    w_dict = get_works_dict(conn)
    firm_list = list(c_dict.keys())
    work_list = list(w_dict.keys())

    c_chk1, c_chk2 = st.columns([2, 2])
    head_scheme = c_chk1.radio(
        "बजट हेड प्रकार चुनें (2700 / 4700):",
        ["4700 Head (3 हेड + Auto 4% Prorata)", "2700 Head (केवल 1 हेड, बिना Prorata)"],
        horizontal=True,
        key="old_scheme_radio"
    )
    is_4700 = "4700" in head_scheme
    auto_prorata_old = c_chk2.checkbox("Auto 4% Prorata लागू करें", value=is_4700, key="chk_old_pro") if is_4700 else False

    col1, col2 = st.columns([3, 2])
    old_work_name = col1.selectbox("कार्य चुनें (Work Name)", work_list, key="old_w_sel") if work_list else col1.text_area("कार्य का नाम (Work Name)", key="old_w_txt")
    old_firm_name = col2.selectbox("फर्म / ठेकेदार चुनें", firm_list, key="old_f_sel") if firm_list else col2.text_input("फर्म / ठेकेदार का नाम", key="old_f_txt")

    # Works Master se A&F Amount aur TS Amount auto-fetch karna
    def_af_amt = 0.0
    def_ts_amt = 0.0
    if old_work_name:
        wm_df = pd.read_sql_query(
            "SELECT af_amount, ts_amount FROM works_master WHERE work_name = ?",
            conn,
            params=(old_work_name,)
        )
        if not wm_df.empty:
            def_af_amt = float(wm_df.iloc[0]['af_amount'] or 0.0)
            def_ts_amt = float(wm_df.iloc[0]['ts_amount'] or 0.0)

    w_tag = abs(hash(str(old_work_name))) % 100000
    af_col1, af_col2 = st.columns(2)
    old_af_amt = af_col1.number_input("A&F Amount (Rs.):", min_value=0.0, value=def_af_amt, step=1000.0, key=f"old_af_{w_tag}")
    old_ts_amt = af_col2.number_input("TS Amount (Rs.):", min_value=0.0, value=def_ts_amt, step=1000.0, key=f"old_ts_{w_tag}")
    if is_4700 and auto_prorata_old:
        am1, am2, am3 = st.columns([1, 1.5, 1.5])
        old_fin_year = am1.text_input("वित्तीय वर्ष", value="2025-26", key="old_fy")
        wo_total = am2.number_input("WO Amount (Rs.)", min_value=0.0, step=1000.0, key="old_wo_tot")
        top_pro_placeholder = am3.empty()

        st.markdown("#### इस कार्य के 3 बजट हेड और आवंटित राशि:")

        r1_c1, r1_c2, r1_c3 = st.columns([2.4, 1.4, 1.4])
        h1 = r1_c1.selectbox("Budget Head 1", head_opts, key="old_h1")
        a1 = r1_c2.number_input("Head 1 राशि (Rs.)", min_value=0.0, step=500.0, key="old_a1")
        p1 = r1_c3.number_input("Head 1 Prorata (4% Round-off)", min_value=0.0, value=float(round(a1 * 0.04)), step=1.0, key=f"old_p1_{int(round(a1))}")

        r2_c1, r2_c2, r2_c3 = st.columns([2.4, 1.4, 1.4])
        h2 = r2_c1.selectbox("Budget Head 2", head_opts, key="old_h2")
        a2 = r2_c2.number_input("Head 2 राशि (Rs.)", min_value=0.0, step=500.0, key="old_a2")
        p2 = r2_c3.number_input("Head 2 Prorata (4% Round-off)", min_value=0.0, value=float(round(a2 * 0.04)), step=1.0, key=f"old_p2_{int(round(a2))}")

        r3_c1, r3_c2, r3_c3 = st.columns([2.4, 1.4, 1.4])
        h3 = r3_c1.selectbox("Budget Head 3", head_opts, key="old_h3")
        a3 = r3_c2.number_input("Head 3 राशि (Rs.)", min_value=0.0, step=500.0, key="old_a3")
        p3 = r3_c3.number_input("Head 3 Prorata (4% Round-off)", min_value=0.0, value=float(round(a3 * 0.04)), step=1.0, key=f"old_p3_{int(round(a3))}")

        heads_amt_sum = round(a1 + a2 + a3, 2)
        sub_pro_sum = float(round(p1 + p2 + p3))
        heads_pro_sum = sub_pro_sum if sub_pro_sum > 0 else float(round(wo_total * 0.04))
        manual_prorata_old = top_pro_placeholder.number_input(
            "कुल Prorata (4% Auto / नीचे के प्रोरैटा का योग)",
            min_value=0.0,
            value=heads_pro_sum,
            step=1.0,
            key=f"old_wo_pro_sum_{int(round(wo_total))}_{int(sub_pro_sum)}"
        )
    elif is_4700:
        am1, am2, _ = st.columns([1, 1.5, 2.5])
        old_fin_year = am1.text_input("वित्तीय वर्ष", value="2025-26", key="old_fy")
        wo_total = am2.number_input("WO Amount (Rs.)", min_value=0.0, step=1000.0, key="old_wo_tot")
        manual_prorata_old = 0.0

        st.markdown("#### इस कार्य के 3 बजट हेड और आवंटित राशि:")
        c1, c2, _ = st.columns([2.4, 1.4, 1.4])
        h1 = c1.selectbox("Budget Head 1", head_opts, key="old_h1")
        a1 = c2.number_input("Head 1 राशि (Rs.)", min_value=0.0, step=500.0, key="old_a1")
        h2 = c1.selectbox("Budget Head 2", head_opts, key="old_h2")
        a2 = c2.number_input("Head 2 राशि (Rs.)", min_value=0.0, step=500.0, key="old_a2")
        h3 = c1.selectbox("Budget Head 3", head_opts, key="old_h3")
        a3 = c2.number_input("Head 3 राशि (Rs.)", min_value=0.0, step=500.0, key="old_a3")
        p1 = p2 = p3 = 0.0
        heads_amt_sum = round(a1 + a2 + a3, 2)
    else:
        am1, am2, _ = st.columns([1, 1.5, 2.5])
        old_fin_year = am1.text_input("वित्तीय वर्ष", value="2025-26", key="old_fy")
        wo_total = am2.number_input("WO Amount (Rs.)", min_value=0.0, step=1000.0, key="old_wo_tot")
        manual_prorata_old = 0.0

        st.markdown("#### इस कार्य का बजट हेड (2700 Head):")
        c1, c2, _ = st.columns([2.4, 1.4, 1.4])
        h1 = c1.selectbox("Budget Head 1", head_opts, key="old_h1")
        a1 = c2.number_input("Head 1 राशि (Rs.)", min_value=0.0, value=float(wo_total), step=500.0, key=f"old_a1_2700_{int(round(wo_total))}")
        h2 = "-- हेड चुनें --"
        a2 = 0.0
        h3 = "-- हेड चुनें --"
        a3 = 0.0
        p1 = p2 = p3 = 0.0
        heads_amt_sum = round(a1, 2)

    wo_rounded = round(wo_total, 2)
    diff_amt = round(wo_rounded - heads_amt_sum, 2)
    if abs(diff_amt) > 0.01:
        st.error(f"⚠️ Work Order Amount not match! (WO राशि: Rs. {wo_rounded:,.2f} | नीचे हेड का कुल योग: Rs. {heads_amt_sum:,.2f} | अंतर: Rs. {diff_amt:,.2f})")
    elif wo_rounded > 0:
        st.success(f"✅ Work Order Amount Matched! (Rs. {wo_rounded:,.2f})")

    if st.button("💾 पुराना कार्य सेव करें", type="primary") and old_work_name and old_firm_name:
        if abs(diff_amt) > 0.01:
            st.error("❌ Work Order Amount not match! कृपया पहले ऊपर की WO Amount और नीचे के हेड का टोटल बराबर करें।")
        else:
            final_old_prorata = float(round(manual_prorata_old)) if auto_prorata_old else 0.0
            fp1 = float(round(p1)) if auto_prorata_old else 0.0
            fp2 = float(round(p2)) if auto_prorata_old else 0.0
            fp3 = float(round(p3)) if auto_prorata_old else 0.0

            h1_val = "" if h1 == "-- हेड चुनें --" else h1
            h2_val = "" if h2 == "-- हेड चुनें --" else h2
            h3_val = "" if h3 == "-- हेड चुनें --" else h3
            addr = c_dict.get(old_firm_name, "")

            c.execute('''INSERT INTO tenders (
                            work_name, financial_year, contractor_name, contractor_address, grn_tv_no, deposit_date, amount, status,
                            af_amount, ts_amount, wo_amount, wo_prorata,
                            wo_head_1, wo_amt_1, wo_pro_1,
                            wo_head_2, wo_amt_2, wo_pro_2,
                            wo_head_3, wo_amt_3, wo_pro_3
                         ) VALUES (?, ?, ?, ?, 'OLD-WORK', '-', 0.0, 'Old_Work', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                      (old_work_name, old_fin_year, old_firm_name, addr,
                       float(old_af_amt), float(old_ts_amt), wo_total, final_old_prorata,
                       h1_val, a1, fp1, h2_val, a2, fp2, h3_val, a3, fp3))

            try:
                c.execute('''UPDATE works_master SET af_amount=?, ts_amount=? WHERE work_name=?''',
                          (float(old_af_amt), float(old_ts_amt), old_work_name))
            except Exception:
                pass

            conn.commit()
            st.success(f"पुराना कार्य सेव हो गया! A&F: {old_af_amt:.2f} | TS: {old_ts_amt:.2f} | WO: {wo_total:.2f}")
            st.rerun()

    st.markdown("---")
    st.markdown("### दर्ज किए गए पुराने कार्य:")
    old_list = pd.read_sql_query("SELECT * FROM tenders WHERE status = 'Old_Work' ORDER BY id DESC", conn)
    if not old_list.empty:
        for col in ['wo_prorata', 'wo_pro_1', 'wo_pro_2', 'wo_pro_3', 'af_amount', 'ts_amount']:
            if col not in old_list.columns:
                old_list[col] = 0.0
            old_list[col] = old_list[col].fillna(0.0)

        f_col1, f_col2 = st.columns([2, 2])
        show_pro_cols = f_col1.checkbox("✅ With Prorata दिखाएं (टिक हटाने पर Without Prorata दिखेगा)", value=True, key="old_tbl_pro_chk")
        head_filter = f_col2.radio("फ़िल्टर:", ["सभी कार्य (All)", "केवल 4700 Head", "केवल 2700 Head"], horizontal=True, key="old_tbl_head_flt")

        disp_old_list = old_list.copy()
        if head_filter == "केवल 4700 Head":
            disp_old_list = disp_old_list[disp_old_list['wo_head_1'].fillna('').str.strip().str.startswith('4700') | (disp_old_list['wo_prorata'] > 0)]
        elif head_filter == "केवल 2700 Head":
            disp_old_list = disp_old_list[disp_old_list['wo_head_1'].fillna('').str.strip().str.startswith('2700') & (disp_old_list['wo_prorata'] == 0)]

        if not disp_old_list.empty:
            if show_pro_cols:
                disp_old_list['H1_Total_With_Pro'] = disp_old_list['wo_amt_1'] + disp_old_list['wo_pro_1']
                disp_old_list['H2_Total_With_Pro'] = disp_old_list['wo_amt_2'] + disp_old_list['wo_pro_2']
                disp_old_list['H3_Total_With_Pro'] = disp_old_list['wo_amt_3'] + disp_old_list['wo_pro_3']
                disp_old_list['Total_With_Prorata'] = disp_old_list['wo_amount'] + disp_old_list['wo_prorata']

                show_old_cols = [
                    'id', 'work_name', 'contractor_name', 'financial_year',
                    'af_amount', 'ts_amount',
                    'wo_head_1', 'wo_amt_1', 'wo_pro_1', 'H1_Total_With_Pro',
                    'wo_head_2', 'wo_amt_2', 'wo_pro_2', 'H2_Total_With_Pro',
                    'wo_head_3', 'wo_amt_3', 'wo_pro_3', 'H3_Total_With_Pro',
                    'wo_amount', 'wo_prorata', 'Total_With_Prorata'
                ]
            else:
                show_old_cols = [
                    'id', 'work_name', 'contractor_name', 'financial_year',
                    'af_amount', 'ts_amount',
                    'wo_head_1', 'wo_amt_1',
                    'wo_head_2', 'wo_amt_2',
                    'wo_head_3', 'wo_amt_3',
                    'wo_amount'
                ]
            st.dataframe(disp_old_list[show_old_cols], use_container_width=True, hide_index=True)
        else:
            st.info(f"'{head_filter}' के अंतर्गत अभी कोई कार्य दर्ज नहीं है।")

        st.markdown("---")
        st.markdown("### ✏️ पुराने कार्य में सुधार करें (Edit) या डिलीट करें (Delete)")
        sel_oid = st.selectbox(
            "सुधार या डिलीट करने के लिए कार्य चुनें:",
            old_list['id'].tolist(),
            format_func=lambda x: f"ID {x} | {old_list[old_list['id']==x]['contractor_name'].values[0]} | {old_list[old_list['id']==x]['work_name'].values[0][:65]}...",
            key="sel_edit_old_id"
        )
        erow = old_list[old_list['id'] == sel_oid].iloc[0]

        with st.form(f"edit_old_form_{sel_oid}"):
            ec1, ec2, ec3 = st.columns([2, 1, 1.2])
            e_firm = ec1.selectbox("ठेकेदार / फर्म", firm_list, index=firm_list.index(erow['contractor_name']) if erow['contractor_name'] in firm_list else 0)
            e_fy = ec2.text_input("वित्तीय वर्ष", value=str(erow['financial_year'] or ""))
            e_wo = ec3.number_input("WO Amount (Rs.)", value=float(erow['wo_amount'] or 0.0), step=1000.0)

            af_ec1, af_ec2, af_ec3 = st.columns(3)
            e_af = af_ec1.number_input("A&F Amount (Rs.)", value=float(erow.get('af_amount', 0.0) or 0.0), step=1000.0)
            e_ts = af_ec2.number_input("TS Amount (Rs.)", value=float(erow.get('ts_amount', 0.0) or 0.0), step=1000.0)
            e_wopro = af_ec3.number_input("कुल WO Prorata (Rs.)", value=float(erow['wo_prorata'] or 0.0), step=1.0)

            def h_idx(val):
                return head_opts.index(val) if val in head_opts else 0

            eh1_c1, eh1_c2, eh1_c3 = st.columns([2.4, 1.4, 1.4])
            eh1 = eh1_c1.selectbox("Budget Head 1", head_opts, index=h_idx(erow['wo_head_1']))
            ea1 = eh1_c2.number_input("Head 1 राशि", value=float(erow['wo_amt_1'] or 0.0), step=500.0)
            ep1 = eh1_c3.number_input("Head 1 Prorata", value=float(erow['wo_pro_1'] or 0.0), step=1.0)

            eh2_c1, eh2_c2, eh2_c3 = st.columns([2.4, 1.4, 1.4])
            eh2 = eh2_c1.selectbox("Budget Head 2", head_opts, index=h_idx(erow['wo_head_2']))
            ea2 = eh2_c2.number_input("Head 2 राशि", value=float(erow['wo_amt_2'] or 0.0), step=500.0)
            ep2 = eh2_c3.number_input("Head 2 Prorata", value=float(erow['wo_pro_2'] or 0.0), step=1.0)

            eh3_c1, eh3_c2, eh3_c3 = st.columns([2.4, 1.4, 1.4])
            eh3 = eh3_c1.selectbox("Budget Head 3", head_opts, index=h_idx(erow['wo_head_3']))
            ea3 = eh3_c2.number_input("Head 3 राशि", value=float(erow['wo_amt_3'] or 0.0), step=500.0)
            ep3 = eh3_c3.number_input("Head 3 Prorata", value=float(erow['wo_pro_3'] or 0.0), step=1.0)

            b1, b2 = st.columns(2)
            btn_upd = b1.form_submit_button("✅ बदलाव अपडेट करें (Update)", type="primary")
            btn_del = b2.form_submit_button("🗑️ इस एंट्री को डिलीट करें (Delete)")

            if btn_upd:
                nh1 = "" if eh1 == "-- हेड चुनें --" else eh1
                nh2 = "" if eh2 == "-- हेड चुनें --" else eh2
                nh3 = "" if eh3 == "-- हेड चुनें --" else eh3
                naddr = c_dict.get(e_firm, "")
                c.execute('''UPDATE tenders SET
                                contractor_name=?, contractor_address=?, financial_year=?,
                                af_amount=?, ts_amount=?, wo_amount=?, wo_prorata=?,
                                wo_head_1=?, wo_amt_1=?, wo_pro_1=?,
                                wo_head_2=?, wo_amt_2=?, wo_pro_2=?,
                                wo_head_3=?, wo_amt_3=?, wo_pro_3=?
                             WHERE id=?''',
                          (e_firm, naddr, e_fy, float(e_af), float(e_ts), e_wo, float(round(e_wopro)),
                           nh1, ea1, float(round(ep1)),
                           nh2, ea2, float(round(ep2)),
                           nh3, ea3, float(round(ep3)), sel_oid))
                try:
                    c.execute('''UPDATE works_master SET af_amount=?, ts_amount=? WHERE work_name=?''',
                              (float(e_af), float(e_ts), erow['work_name']))
                except Exception:
                    pass
                conn.commit()
                st.success(f"ID {sel_oid} सफलतापूर्वक अपडेट हो गया है!")
                st.rerun()

            if btn_del:
                c.execute("DELETE FROM tenders WHERE id=?", (sel_oid,))
                conn.commit()
                st.warning(f"ID {sel_oid} डिलीट कर दिया गया है!")
                st.rerun()
