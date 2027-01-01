import streamlit as st
import pandas as pd
from datetime import date
from db_manager import get_head_options, render_wrapped_table

def get_short_head_label(head_str, fallback):
    if not head_str or str(head_str).strip() == "":
        return fallback
    code = str(head_str).split("(")[0].strip()
    parts = [p for p in code.split("-") if p.strip()]
    if len(parts) >= 3:
        return f"{parts[0]}-{parts[2]}"
    elif len(parts) == 2:
        return f"{parts[0]}-{parts[1]}"
    return code[:12]

def show(conn):
    c = conn.cursor()
    for col in ["head_1_prorata", "head_2_prorata", "head_3_prorata"]:
        try:
            c.execute(f"ALTER TABLE running_bills ADD COLUMN {col} REAL DEFAULT 0.0")
        except Exception:
            pass
    conn.commit()

    st.subheader("रनिंग/फाइनल बिल, कटौती, 4% Prorata और बजट हेड बुकिंग")
    allotted_df = pd.read_sql_query("SELECT * FROM tenders WHERE status IN ('Allotted', 'Old_Work')", conn)
    head_opts = get_head_options(conn)
    
    if not allotted_df.empty:
        work = st.selectbox("नई बिल एंट्री के लिए कार्य चुनें:", allotted_df['work_name'].unique(), key="entry_work_sel")
        w_row = allotted_df[allotted_df['work_name'] == work].iloc[0]
        contractor = w_row['contractor_name']
        wo_amt_val = float(w_row['wo_amount'] or 0.0)
        wo_prorata_val = float(w_row['wo_prorata'] or 0.0)

        cur_bills_df = pd.read_sql_query(
            "SELECT bill_amount, prorata_amount FROM running_bills WHERE work_name = ?",
            conn,
            params=(work,)
        )
        exp_bill_sum = float(cur_bills_df['bill_amount'].fillna(0).sum()) if not cur_bills_df.empty else 0.0
        exp_pro_sum = float(cur_bills_df['prorata_amount'].fillna(0).sum()) if not cur_bills_df.empty else 0.0
        exp_tot_sum = exp_bill_sum + exp_pro_sum
        bal_wo_amt = wo_amt_val - exp_bill_sum

        st.info(
            f"**फर्म:** {contractor} | **वर्क ऑर्डर:** Rs. {wo_amt_val:,.2f} | **WO 4% Prorata:** Rs. {wo_prorata_val:,.2f} | **कुल (WO+Prorata):** Rs. {wo_amt_val + wo_prorata_val:,.2f}\n\n"
            f"**अब तक कुल खर्च (Expenditure - {len(cur_bills_df)} Bills):** Rs. {exp_bill_sum:,.2f} (Prorata सहित: Rs. {exp_tot_sum:,.2f}) | **शेष WO राशि (Balance):** Rs. {bal_wo_amt:,.2f}"
        )
        
        idx1 = head_opts.index(w_row['wo_head_1']) if w_row['wo_head_1'] in head_opts else 0
        idx2 = head_opts.index(w_row['wo_head_2']) if w_row['wo_head_2'] in head_opts else 0
        idx3 = head_opts.index(w_row['wo_head_3']) if w_row['wo_head_3'] in head_opts else 0

        has_4700 = any(str(w_row.get(h, '') or '').strip().startswith('4700') for h in ['wo_head_1', 'wo_head_2', 'wo_head_3'])
        default_pro_flag = True if (wo_prorata_val > 0 or has_4700) else False
        w_id_tag = int(w_row['id'])

        auto_bill_prorata = st.checkbox(
            "4700 Head: 4% Prorata लागू करें (कार्य के अनुसार स्वतः चयनित)",
            value=default_pro_flag,
            key=f"chk_bill_pro_{w_id_tag}"
        )
        with st.form("bill_form", clear_on_submit=True):
            col1, col2, col3 = st.columns(3)
            bill_type = col1.text_input("बिल नंबर / प्रकार", placeholder="उदा: 1st Running, Final")
            bill_date = col2.date_input("बिल दिनांक", value=date.today(), format="DD.MM.YYYY")
            bill_amount = col3.number_input("कुल बिल राशि (Gross Amount)", min_value=0.0, step=100.0)
            
            dep_2nd = col1.number_input("कटौती: Deposit 2nd (SD)", min_value=0.0, step=10.0)
            dep_5th = col2.number_input("कटौती: Deposit 5th", min_value=0.0, step=10.0)
            other_ded = col3.number_input("अन्य कटौती (Other Deductions)", min_value=0.0, step=10.0)

            if auto_bill_prorata:
                p_col, _ = st.columns([1.5, 3])
                manual_bill_prorata = p_col.number_input("कुल बिल मैन्युअल Prorata (0=Auto 4%)", min_value=0.0, step=10.0)
            else:
                manual_bill_prorata = 0.0
            st.markdown("#### इस बिल की राशि को 3 बजट हेड में बुक करें:")
            
            if auto_bill_prorata:
                r1_c1, r1_c2, r1_c3, r1_c4 = st.columns([2.2, 1.3, 1.3, 1.5])
                bh1 = r1_c1.selectbox("Budget Head 1", head_opts, index=idx1, key="b_h1")
                ba1 = r1_c2.number_input("Head 1 राशि (Rs.)", min_value=0.0, step=100.0, key="b_a1")
                bp1 = r1_c3.number_input("Head 1 Prorata (0=Auto)", min_value=0.0, step=10.0, key="b_p1")
                r1_c4.markdown("<div style='padding-top:32px; font-size:13px; color:#555;'>Auto 4% (Round-off)</div>", unsafe_allow_html=True)

                r2_c1, r2_c2, r2_c3, r2_c4 = st.columns([2.2, 1.3, 1.3, 1.5])
                bh2 = r2_c1.selectbox("Budget Head 2", head_opts, index=idx2, key="b_h2")
                ba2 = r2_c2.number_input("Head 2 राशि (Rs.)", min_value=0.0, step=100.0, key="b_a2")
                bp2 = r2_c3.number_input("Head 2 Prorata (0=Auto)", min_value=0.0, step=10.0, key="b_p2")
                r2_c4.markdown("<div style='padding-top:32px; font-size:13px; color:#555;'>Auto 4% (Round-off)</div>", unsafe_allow_html=True)

                r3_c1, r3_c2, r3_c3, r3_c4 = st.columns([2.2, 1.3, 1.3, 1.5])
                bh3 = r3_c1.selectbox("Budget Head 3", head_opts, index=idx3, key="b_h3")
                ba3 = r3_c2.number_input("Head 3 राशि (Rs.)", min_value=0.0, step=100.0, key="b_a3")
                bp3 = r3_c3.number_input("Head 3 Prorata (0=Auto)", min_value=0.0, step=10.0, key="b_p3")
                r3_c4.markdown("<div style='padding-top:32px; font-size:13px; color:#555;'>Auto 4% (Round-off)</div>", unsafe_allow_html=True)
            else:
                b1, b2, _ = st.columns([2.2, 1.3, 2.8])
                bh1 = b1.selectbox("Budget Head 1", head_opts, index=idx1, key="b_h1")
                ba1 = b2.number_input("Head 1 राशि (Rs.)", min_value=0.0, step=100.0, key="b_a1")
                bh2 = b1.selectbox("Budget Head 2", head_opts, index=idx2, key="b_h2")
                ba2 = b2.number_input("Head 2 राशि (Rs.)", min_value=0.0, step=100.0, key="b_a2")
                bh3 = b1.selectbox("Budget Head 3", head_opts, index=idx3, key="b_h3")
                ba3 = b2.number_input("Head 3 राशि (Rs.)", min_value=0.0, step=100.0, key="b_a3")
                bp1 = bp2 = bp3 = 0.0
            
            if st.form_submit_button("बिल सेव करें"):
                if auto_bill_prorata:
                    final_bill_prorata = float(round(bill_amount * 0.04)) if manual_bill_prorata == 0 else float(round(manual_bill_prorata))
                    fbp1 = float(round(ba1 * 0.04)) if (bp1 == 0 and ba1 > 0) else float(round(bp1))
                    fbp2 = float(round(ba2 * 0.04)) if (bp2 == 0 and ba2 > 0) else float(round(bp2))
                    fbp3 = float(round(ba3 * 0.04)) if (bp3 == 0 and ba3 > 0) else float(round(bp3))
                else:
                    final_bill_prorata = fbp1 = fbp2 = fbp3 = 0.0

                h1_v = "" if bh1 == "-- हेड चुनें --" else bh1
                h2_v = "" if bh2 == "-- हेड चुनें --" else bh2
                h3_v = "" if bh3 == "-- हेड चुनें --" else bh3
                c.execute('''INSERT INTO running_bills (
                                work_name, contractor_name, bill_type, bill_amount, prorata_amount,
                                deposit_2nd, deposit_5th, other_deduction, bill_date,
                                budget_head_1, head_1_amount, head_1_prorata,
                                budget_head_2, head_2_amount, head_2_prorata,
                                budget_head_3, head_3_amount, head_3_prorata
                             ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                          (work, contractor, bill_type, bill_amount, final_bill_prorata, dep_2nd, dep_5th, other_ded, bill_date.strftime("%d.%m.%Y"),
                           h1_v, ba1, fbp1, h2_v, ba2, fbp2, h3_v, ba3, fbp3))
                conn.commit()
                st.success(f"बिल सेव हो गया! Bill: {bill_amount:.2f} | Prorata: {final_bill_prorata:.2f} | Total: {bill_amount + final_bill_prorata:.2f}")
                st.rerun()

        st.markdown("---")
        st.markdown("### इस कार्य के अब तक दर्ज किए गए सभी बिल:")
        
        all_works_list = allotted_df['work_name'].unique().tolist()
        default_view_idx = all_works_list.index(work) if work in all_works_list else 0
        view_work = st.selectbox("बिल विवरण देखने के लिए कार्य चुनें:", all_works_list, index=default_view_idx, key="view_bills_work_sel")
        
        view_row = allotted_df[allotted_df['work_name'] == view_work].iloc[0]
        work_bills_df = pd.read_sql_query("SELECT * FROM running_bills WHERE work_name = ?", conn, params=(view_work,))
        
        if not work_bills_df.empty:
            for col in ['prorata_amount', 'head_1_prorata', 'head_2_prorata', 'head_3_prorata']:
                if col not in work_bills_df.columns:
                    work_bills_df[col] = 0.0
                work_bills_df[col] = work_bills_df[col].fillna(0.0)

            work_bills_df['Total_With_Pro'] = work_bills_df['bill_amount'] + work_bills_df['prorata_amount']

            view_mode = st.radio(
                "तीनों बजट हेड की राशि देखने का मोड चुनें:",
                ["With Prorata (Prorata सहित)", "Without Prorata (बिना Prorata)"],
                horizontal=True,
                key="bill_view_mode"
            )

            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("कुल Bill Amt", f"{work_bills_df['bill_amount'].sum():.2f}")
            m2.metric("कुल Prorata", f"{work_bills_df['prorata_amount'].sum():.2f}")
            m3.metric("Total (With Pro.)", f"{work_bills_df['Total_With_Pro'].sum():.2f}")
            m4.metric("Deposit 2nd", f"{work_bills_df['deposit_2nd'].sum():.2f}")
            m5.metric("Deposit 5th", f"{work_bills_df['deposit_5th'].sum():.2f}")
            
            raw_h1 = work_bills_df['budget_head_1'].replace('', pd.NA).dropna().iloc[0] if not work_bills_df['budget_head_1'].replace('', pd.NA).dropna().empty else view_row['wo_head_1']
            raw_h2 = work_bills_df['budget_head_2'].replace('', pd.NA).dropna().iloc[0] if not work_bills_df['budget_head_2'].replace('', pd.NA).dropna().empty else view_row['wo_head_2']
            raw_h3 = work_bills_df['budget_head_3'].replace('', pd.NA).dropna().iloc[0] if not work_bills_df['budget_head_3'].replace('', pd.NA).dropna().empty else view_row['wo_head_3']
            
            lbl_h1 = get_short_head_label(raw_h1, "Head 1")
            lbl_h2 = get_short_head_label(raw_h2, "Head 2")
            lbl_h3 = get_short_head_label(raw_h3, "Head 3")

            if view_mode == "With Prorata (Prorata सहित)":
                work_bills_df['H1_Val'] = work_bills_df['head_1_amount'] + work_bills_df['head_1_prorata']
                work_bills_df['H2_Val'] = work_bills_df['head_2_amount'] + work_bills_df['head_2_prorata']
                work_bills_df['H3_Val'] = work_bills_df['head_3_amount'] + work_bills_df['head_3_prorata']
            else:
                work_bills_df['H1_Val'] = work_bills_df['head_1_amount']
                work_bills_df['H2_Val'] = work_bills_df['head_2_amount']
                work_bills_df['H3_Val'] = work_bills_df['head_3_amount']
            
            work_bills_df['S_No'] = range(1, len(work_bills_df) + 1)
            
            show_b = work_bills_df[['S_No', 'bill_type', 'bill_amount', 'prorata_amount', 'Total_With_Pro', 'deposit_2nd', 'deposit_5th', 'H1_Val', 'H2_Val', 'H3_Val']].copy()
            show_b.columns = ['S.No.', 'Bill', 'Bill Amt', 'Prorata', 'Total (With Pro.)', 'Dep 2nd', 'Dep 5th', lbl_h1, lbl_h2, lbl_h3]
            
            tot_row = pd.DataFrame([{
                'S.No.': '', 'Bill': 'GRAND TOTAL',
                'Bill Amt': show_b['Bill Amt'].sum(),
                'Prorata': show_b['Prorata'].sum(),
                'Total (With Pro.)': show_b['Total (With Pro.)'].sum(),
                'Dep 2nd': show_b['Dep 2nd'].sum(),
                'Dep 5th': show_b['Dep 5th'].sum(),
                lbl_h1: show_b[lbl_h1].sum(),
                lbl_h2: show_b[lbl_h2].sum(),
                lbl_h3: show_b[lbl_h3].sum()
            }])
            show_b_final = pd.concat([show_b, tot_row], ignore_index=True)
            
            num_display_cols = ['Bill Amt', 'Prorata', 'Total (With Pro.)', 'Dep 2nd', 'Dep 5th', lbl_h1, lbl_h2, lbl_h3]
            for col in num_display_cols:
                show_b_final[col] = show_b_final[col].apply(lambda x: f"{float(x):.2f}")
                
            render_wrapped_table(show_b_final, ["5%", "11%", "11%", "10%", "12%", "9%", "9%", "11%", "11%", "11%"])
        else:
            st.info(f"कार्य '{view_work}' के लिए अभी तक कोई रनिंग बिल दर्ज नहीं किया गया है।")
    else:
        st.warning("पहले वर्क ऑर्डर जारी करें या पुराना कार्य जोड़ें।")
