import streamlit as st
import pandas as pd
from db_manager import render_wrapped_table, get_office_profile

def show(conn):
    c = conn.cursor()
    tab1, tab2, tab3, tab4 = st.tabs([
        "1. ठेकेदार / फर्म मास्टर (Contractors)",
        "2. कार्य मास्टर (Works Master)",
        "3. बजट हेड मास्टर (Budget Heads)",
        "4. कार्यालय व मुहर सेटिंग (Office Profile)"
    ])
    
    with tab1:
        st.subheader("नया ठेकेदार / फर्म जोड़ें")
        with st.form("add_contractor_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            f_name = c1.text_input("फर्म / ठेकेदार का नाम (Firm Name)")
            f_addr = c2.text_input("पूरा पता (Address)")
            if st.form_submit_button("ठेकेदार सेव करें") and f_name:
                try:
                    c.execute("INSERT INTO contractors (firm_name, address) VALUES (?, ?)", (f_name.strip(), f_addr.strip()))
                    conn.commit()
                    st.success(f"फर्म '{f_name}' जुड़ गई है!")
                except Exception:
                    st.error("यह फर्म पहले से मौजूद है।")
        df_c_raw = pd.read_sql_query("SELECT * FROM contractors", conn)
        if not df_c_raw.empty:
            df_c_show = df_c_raw[['id', 'firm_name', 'address']].copy()
            df_c_show.columns = ['ID', 'Firm Name', 'Address']
            render_wrapped_table(df_c_show, ["6%", "39%", "55%"])
            with st.expander("ठेकेदार का नाम या पता सुधारें (Edit Contractor)"):
                sel_cid = st.selectbox("फर्म चुनें:", df_c_raw['id'].tolist(), format_func=lambda x: f"ID {x}: {df_c_raw[df_c_raw['id']==x]['firm_name'].values[0]}")
                crow = df_c_raw[df_c_raw['id'] == sel_cid].iloc[0]
                with st.form("edit_c_master"):
                    ec_name = st.text_input("फर्म का नाम", value=crow['firm_name'])
                    ec_addr = st.text_input("पता", value=str(crow['address'] or ""))
                    if st.form_submit_button("अपडेट करें"):
                        c.execute("UPDATE contractors SET firm_name=?, address=? WHERE id=?", (ec_name.strip(), ec_addr.strip(), sel_cid))
                        conn.commit()
                        st.rerun()

    with tab2:
        st.subheader("नया कार्य जोड़ें (Work Master)")
        with st.form("add_work_form", clear_on_submit=True):
            w1, w2 = st.columns([4, 1])
            w_name = w1.text_input("कार्य का नाम (Name of Work)")
            w_year = w2.text_input("वित्तीय वर्ष", value="2026-27")
            c1, c2, c3, c4 = st.columns(4)
            af_no = c1.text_input("A&F No.")
            af_date = c2.text_input("A&F Date", placeholder="DD.MM.YYYY")
            af_amt = c3.number_input("A&F Amount (Rs.)", min_value=0.0, step=1000.0)
            ts_amt = c4.number_input("TS Amount (Rs.)", min_value=0.0, step=1000.0)
            if st.form_submit_button("कार्य सेव करें") and w_name:
                try:
                    c.execute('''INSERT INTO works_master (work_name, financial_year, af_no, af_date, af_amount, ts_amount)
                                 VALUES (?, ?, ?, ?, ?, ?)''', (w_name.strip(), w_year.strip(), af_no.strip(), af_date.strip(), af_amt, ts_amt))
                    conn.commit()
                    st.success(f"कार्य '{w_name}' जुड़ गया है!")
                except Exception:
                    st.error("यह कार्य पहले से मौजूद है।")
        df_w_raw = pd.read_sql_query("SELECT * FROM works_master", conn)
        if not df_w_raw.empty:
            wo_df = pd.read_sql_query("SELECT work_name, MAX(wo_amount) as wo_amt FROM tenders WHERE status IN ('Allotted', 'Old_Work') GROUP BY work_name", conn)
            exp_df = pd.read_sql_query("SELECT work_name, SUM(bill_amount) as exp_amt, SUM(COALESCE(prorata_amount, 0)) as pro_amt FROM running_bills GROUP BY work_name", conn)
            
            df_merged = df_w_raw.merge(wo_df, on='work_name', how='left').merge(exp_df, on='work_name', how='left')
            df_merged['wo_amt'] = df_merged['wo_amt'].fillna(0.0)
            df_merged['exp_amt'] = df_merged['exp_amt'].fillna(0.0)
            df_merged['pro_amt'] = df_merged['pro_amt'].fillna(0.0)
            df_merged['tot_with_pro'] = df_merged['exp_amt'] + df_merged['pro_amt']
            
            df_w_show = df_merged[['id', 'work_name', 'financial_year', 'af_no', 'af_date', 'af_amount', 'ts_amount', 'wo_amt', 'exp_amt', 'pro_amt', 'tot_with_pro']].copy()
            df_w_show.columns = ['ID', 'Work Name', 'Year', 'A&F No.', 'Date', 'A&F Amt', 'TS Amt', 'WO Amt', 'Exp. Amt', 'Prorata', 'Total (With Pro.)']
            
            tot_row = pd.DataFrame([{
                'ID': '', 'Work Name': 'GRAND TOTAL', 'Year': '', 'A&F No.': '', 'Date': '',
                'A&F Amt': df_w_show['A&F Amt'].sum(), 'TS Amt': df_w_show['TS Amt'].sum(),
                'WO Amt': df_w_show['WO Amt'].sum(), 'Exp. Amt': df_w_show['Exp. Amt'].sum(),
                'Prorata': df_w_show['Prorata'].sum(), 'Total (With Pro.)': df_w_show['Total (With Pro.)'].sum()
            }])
            df_w_final = pd.concat([df_w_show, tot_row], ignore_index=True)
            for col in ['A&F Amt', 'TS Amt', 'WO Amt', 'Exp. Amt', 'Prorata', 'Total (With Pro.)']:
                df_w_final[col] = df_w_final[col].apply(lambda x: f"{float(x):.2f}")
                
            render_wrapped_table(df_w_final, ["3%", "27%", "7%", "7%", "7%", "8%", "8%", "8%", "8%", "8%", "9%"])
            with st.expander("प्रिंट / PDF के लिए कार्य चुनें (Select Works to Print)"):
                selected_print_ids = st.multiselect(
                    "जिन कार्यों का प्रिंट निकालना है, उन्हें चुनें (खाली छोड़ने पर सभी प्रिंट होंगे):",
                    df_w_show['ID'].tolist(),
                    format_func=lambda x: f"ID {x}: {df_w_show[df_w_show['ID']==x]['Work Name'].values[0][:65]}..."
                )
                print_df = df_w_show[df_w_show['ID'].isin(selected_print_ids)].copy() if selected_print_ids else df_w_show.copy()
                p_tot = pd.DataFrame([{
                    'ID': '', 'Work Name': 'GRAND TOTAL', 'Year': '', 'A&F No.': '', 'Date': '',
                    'A&F Amt': print_df['A&F Amt'].sum(), 'TS Amt': print_df['TS Amt'].sum(),
                    'WO Amt': print_df['WO Amt'].sum(), 'Exp. Amt': print_df['Exp. Amt'].sum(),
                    'Prorata': print_df['Prorata'].sum(), 'Total (With Pro.)': print_df['Total (With Pro.)'].sum()
                }])
                print_final = pd.concat([print_df, p_tot], ignore_index=True)
                for col in ['A&F Amt', 'TS Amt', 'WO Amt', 'Exp. Amt', 'Prorata', 'Total (With Pro.)']:
                    print_final[col] = print_final[col].apply(lambda x: f"{float(x):.2f}")
                    
                lt, gt = chr(60), chr(62)
                print_html = (
                    f"{lt}html{gt}{lt}head{gt}{lt}meta charset='utf-8'{gt}"
                    f"{lt}style{gt}body{{font-family:Arial;padding:15px;}} h2,p{{text-align:center;margin:4px;}} "
                    f"table{{width:100%;border-collapse:collapse;font-size:11px;}} th,td{{border:1px solid #000;padding:5px;text-align:left;}}{lt}/style{gt}"
                    f"{lt}/head{gt}{lt}body{gt}"
                    f"{lt}h2{gt}Public Works Department (PWD) - Works Master & Expenditure Register{lt}/h2{gt}"
                    f"{lt}p{gt}Office of the Executive Engineer, Bhakra Sidhmukh Regulation Division, Hanumangarh{lt}/p{gt}"
                    f"{print_final.to_html(index=False)}{lt}/body{gt}{lt}/html{gt}"
                )
                st.download_button("चयनित कार्यों की प्रिंट फाइल डाउनलोड करें", data=print_html.encode('utf-8'), file_name="Selected_Works_Register.html", mime="text/html")
            with st.expander("किसी कार्य में A&F No. / TS Amount भरें या सुधारें (Edit Work)"):
                sel_wid = st.selectbox("कार्य चुनें:", df_w_raw['id'].tolist(), format_func=lambda x: f"ID {x}: {df_w_raw[df_w_raw['id']==x]['work_name'].values[0][:70]}...", key="inline_w_sel")
                wrow = df_w_raw[df_w_raw['id'] == sel_wid].iloc[0]
                with st.form("inline_edit_work"):
                    ew_name = st.text_input("कार्य का नाम", value=wrow['work_name'])
                    ec1, ec2, ec3 = st.columns(3)
                    ew_yr = ec1.text_input("वित्तीय वर्ष", value=str(wrow['financial_year'] or ""))
                    ew_afn = ec2.text_input("A&F No.", value=str(wrow['af_no'] or ""))
                    ew_afd = ec3.text_input("A&F Date", value=str(wrow['af_date'] or ""))
                    ec4, ec5 = st.columns(2)
                    ew_afa = ec4.number_input("A&F Amount (Rs.)", value=float(wrow['af_amount'] or 0.0), step=1000.0)
                    ew_tsa = ec5.number_input("TS Amount (Rs.)", value=float(wrow['ts_amount'] or 0.0), step=1000.0)
                    if st.form_submit_button("अपडेट करें"):
                        c.execute('''UPDATE works_master SET work_name=?, financial_year=?, af_no=?, af_date=?, af_amount=?, ts_amount=? WHERE id=?''',
                                  (ew_name.strip(), ew_yr.strip(), ew_afn.strip(), ew_afd.strip(), ew_afa, ew_tsa, sel_wid))
                        conn.commit()
                        st.rerun()

    with tab3:
        st.subheader("नया बजट हेड जोड़ें")
        with st.form("head_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            h_code = col1.text_input("बजट हेड नंबर / कोड")
            h_desc = col2.text_input("हेड का विवरण (Optional)")
            if st.form_submit_button("बजट हेड सेव करें") and h_code:
                try:
                    c.execute("INSERT INTO budget_heads (head_code, description) VALUES (?, ?)", (h_code.strip(), h_desc.strip()))
                    conn.commit()
                    st.success(f"बजट हेड '{h_code}' जुड़ गया है!")
                except Exception:
                    st.error("यह बजट हेड पहले से मौजूद है।")
        df_h_raw = pd.read_sql_query("SELECT * FROM budget_heads", conn)
        if not df_h_raw.empty:
            df_h_show = df_h_raw[['id', 'head_code', 'description']].copy()
            df_h_show.columns = ['ID', 'Budget Head', 'Description']
            render_wrapped_table(df_h_show, ["6%", "34%", "60%"])
            with st.expander("बजट हेड सुधारें (Edit Budget Head)"):
                sel_hid = st.selectbox("हेड चुनें:", df_h_raw['id'].tolist(), format_func=lambda x: f"ID {x}: {df_h_raw[df_h_raw['id']==x]['head_code'].values[0]}")
                hrow = df_h_raw[df_h_raw['id'] == sel_hid].iloc[0]
                with st.form("edit_h_master"):
                    eh_code = st.text_input("बजट हेड कोड", value=hrow['head_code'])
                    eh_desc = st.text_input("विवरण", value=str(hrow['description'] or ""))
                    if st.form_submit_button("अपडेट करें"):
                        c.execute("UPDATE budget_heads SET head_code=?, description=? WHERE id=?", (eh_code.strip(), eh_desc.strip(), sel_hid))
                        conn.commit()
                        st.rerun()

    with tab4:
        st.subheader("🏢 कार्यालय व मुहर सेटिंग (Office Profile & Seal Settings)")
        prof = get_office_profile(conn)
        with st.form("office_profile_form"):
            col_p1, col_p2 = st.columns(2)
            dept_name = col_p1.text_input("विभाग का नाम (Department - English):", value=prof["dept_name"])
            office_name_en = col_p2.text_input("कार्यालय का नाम (Office Name - English):", value=prof["office_name_en"])
            
            col_p3, col_p4 = st.columns(2)
            xen_name_hi = col_p3.text_input("अधिशाषी अभियन्ता का नाम (हिंदी में):", value=prof["xen_name_hi"])
            xen_desig_hi = col_p4.text_input("पद (हिंदी में):", value=prof["xen_desig_hi"])
            
            col_p5, col_p6 = st.columns(2)
            office_name_hi = col_p5.text_input("खण्ड/कार्यालय का नाम (मुहर हेतु हिंदी में):", value=prof["office_name_hi"])
            city_hi = col_p6.text_input("शहर / मुख्यालय (हिंदी में):", value=prof["city_hi"])
            
            aen_seal_hi = st.text_area(
                "सहायक अभियन्ता (AEN) डिफ़ॉल्ट मुहर विवरण:",
                value=prof["aen_seal_hi"],
                height=85
            )
            
            if st.form_submit_button("💾 कार्यालय प्रोफ़ाइल सेव करें", type="primary"):
                c.execute("""
                    UPDATE office_profile SET
                        dept_name=?, office_name_en=?, office_name_hi=?, city_hi=?,
                        xen_name_hi=?, xen_desig_hi=?, aen_seal_hi=?
                    WHERE id = 1
                """, (dept_name, office_name_en, office_name_hi, city_hi, xen_name_hi, xen_desig_hi, aen_seal_hi))
                conn.commit()
                st.success("✅ कार्यालय व मुहर विवरण सफलतापूर्वक अपडेट हो गया है!")
                st.rerun()
