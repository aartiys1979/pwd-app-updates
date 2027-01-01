import streamlit as st
import pandas as pd
from datetime import date
from db_manager import render_wrapped_table

def show(conn):
    c = conn.cursor()
    st.subheader("नया टेंडर व सिक्योरिटी डिपॉजिट (GRN) जोड़ें")
    
    works_df = pd.read_sql_query("SELECT work_name, financial_year FROM works_master ORDER BY id DESC", conn)
    contractors_df = pd.read_sql_query("SELECT firm_name, address FROM contractors ORDER BY firm_name ASC", conn)
    
    if works_df.empty or contractors_df.empty:
        st.warning("कृपया पहले '1. मास्टर डेटा' में जाकर कार्य (Work) और ठेकेदार (Contractor) जोड़ें।")
        return

    c_top1, c_top2 = st.columns([4, 1])
    selected_work = c_top1.selectbox("कार्य का नाम चुनें (Name of Work)", works_df['work_name'].tolist(), key="t_work_sel")
    default_yr = works_df[works_df['work_name'] == selected_work]['financial_year'].values[0]
    fin_year = c_top2.text_input("वित्तीय वर्ष", value=default_yr if default_yr else "2025-26", key="t_fy_in")
    st.info(f"**चुना गया कार्य:** {selected_work}")
    
    c_mid1, c_mid2 = st.columns([3, 2])
    selected_firm = c_mid1.selectbox("ठेकेदार/फर्म का नाम चुनें (Firm Name)", contractors_df['firm_name'].tolist(), key="t_firm_sel")
    auto_addr = contractors_df[contractors_df['firm_name'] == selected_firm]['address'].values[0]
    st.text_input("ठेकेदार का पता (Address)", value=auto_addr if auto_addr else "", disabled=True, key="t_addr_disp")

    with st.form("tender_form", clear_on_submit=True):
        col1, col2 = st.columns([3, 2])
        grn_no = col1.text_input("GRN / TV नंबर")
        dep_date = col2.date_input("जमा दिनांक (Date)", value=date.today(), format="DD.MM.YYYY")
        
        col3, col4, col5 = st.columns([2, 1.5, 1.5])
        amount = col3.number_input("सिक्योरिटी राशि (EMD Amount Rs.)", min_value=0.0, step=100.0)
        cb_page = col4.text_input("Cashbook Page No.")
        cb_vr = col5.text_input("Cashbook Voucher No.")
        
        if st.form_submit_button("डेटा सेव करें"):
            if not grn_no.strip():
                st.error("कृपया GRN / TV नंबर दर्ज करें!")
            else:
                dup = c.execute("SELECT id FROM tenders WHERE work_name=? AND contractor_name=? AND grn_tv_no=?",
                                (selected_work, selected_firm, grn_no.strip())).fetchone()
                if dup:
                    st.warning(f"सावधान: इस कार्य व फर्म के लिए GRN '{grn_no.strip()}' पहले से (ID {dup[0]}) दर्ज है!")
                else:
                    c.execute('''INSERT INTO tenders (work_name, financial_year, contractor_name, contractor_address, grn_tv_no, deposit_date, amount, status, cashbook_page, cashbook_vr)
                                 VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?)''',
                              (selected_work, fin_year, selected_firm, auto_addr, grn_no.strip(), dep_date.strftime("%d.%m.%Y"), amount, cb_page.strip(), cb_vr.strip()))
                    conn.commit()
                    st.success(f"फर्म '{selected_firm}' की GRN एंट्री सफलतापूर्वक सेव हो गई!")
                    st.rerun()
    st.markdown("---")
    st.markdown("### अब तक दर्ज की गई टेंडर व सिक्योरिटी (GRN) एंट्रीज़:")
    
    f_c1, f_c2 = st.columns([2, 3])
    filter_opt = f_c1.radio(
        "रिकॉर्ड देखने का तरीका:",
        ["सभी कार्यों की समस्त एंट्रीज़ (Contractor-wise / All)", "किसी एक कार्य के अनुसार फ़िल्टर करें"],
        key="t_list_filter"
    )
    
    if filter_opt == "किसी एक कार्य के अनुसार फ़िल्टर करें":
        filter_work_sel = f_c2.selectbox(
            "लिस्ट और एडिट के लिए कार्य चुनें:",
            works_df['work_name'].tolist(),
            index=works_df['work_name'].tolist().index(selected_work),
            key="t_filter_work_box"
        )
        t_df = pd.read_sql_query(
            "SELECT id, work_name, contractor_name, grn_tv_no, deposit_date, amount, cashbook_page, cashbook_vr, status FROM tenders WHERE work_name=? ORDER BY contractor_name ASC, id DESC",
            conn, params=(filter_work_sel,)
        )
    else:
        t_df = pd.read_sql_query(
            "SELECT id, work_name, contractor_name, grn_tv_no, deposit_date, amount, cashbook_page, cashbook_vr, status FROM tenders ORDER BY contractor_name ASC, id DESC",
            conn
        )

    if not t_df.empty:
        t_df['S.No.'] = range(1, len(t_df) + 1)
        disp_df = t_df[['id', 'S.No.', 'contractor_name', 'work_name', 'grn_tv_no', 'deposit_date', 'amount', 'cashbook_page', 'cashbook_vr', 'status']].copy()
        disp_df['amount'] = disp_df['amount'].apply(lambda x: f"{float(x or 0):.2f}")
        disp_df.columns = ['ID', 'S.No.', 'ठेकेदार / फर्म', 'कार्य का नाम', 'GRN / TV No.', 'दिनांक', 'राशि (Rs.)', 'CB Page', 'CB Vr.', 'स्थिति']
        
        render_wrapped_table(disp_df, ["4%", "4%", "16%", "28%", "11%", "9%", "9%", "6%", "6%", "7%"])
        
        with st.expander("✏️ गलत एंट्री यहीं से सुधारें (Edit) या हटाएं (Delete)", expanded=True):
            edit_id = st.selectbox(
                "सुधारने के लिए एंट्री चुनें (फर्म | कार्य | GRN | दिनांक | राशि):",
                t_df['id'].tolist(),
                format_func=lambda x: (
                    f"ID {x} | {t_df[t_df['id']==x]['contractor_name'].values[0]} | "
                    f"कार्य: {t_df[t_df['id']==x]['work_name'].values[0][:35]}... | "
                    f"GRN: {t_df[t_df['id']==x]['grn_tv_no'].values[0]} | "
                    f"CB Pg: {t_df[t_df['id']==x]['cashbook_page'].values[0] or '-'} | "
                    f"Rs. {float(t_df[t_df['id']==x]['amount'].values[0] or 0):.2f}"
                ),
                key="t_quick_edit_id"
            )
            erow = t_df[t_df['id'] == edit_id].iloc[0]
            st.caption(f"**पूरा कार्य नाम:** {erow['work_name']}")
            
            with st.form("quick_edit_tender_form"):
                ec1, ec2, ec3 = st.columns([2, 1.5, 1.5])
                new_grn = ec1.text_input("GRN / TV नंबर सुधारें", value=str(erow['grn_tv_no'] or ""))
                new_date = ec2.text_input("जमा दिनांक (DD.MM.YYYY)", value=str(erow['deposit_date'] or ""))
                new_amt = ec3.number_input("सिक्योरिटी राशि (Rs.)", value=float(erow['amount'] or 0.0), step=100.0)
                
                ec4, ec5 = st.columns(2)
                new_cb_page = ec4.text_input("Cashbook Page No.", value=str(erow['cashbook_page'] or ""))
                new_cb_vr = ec5.text_input("Cashbook Voucher No.", value=str(erow['cashbook_vr'] or ""))
                
                btn_c1, btn_c2 = st.columns(2)
                if btn_c1.form_submit_button("💾 बदलाव सेव करें"):
                    c.execute("UPDATE tenders SET grn_tv_no=?, deposit_date=?, amount=?, cashbook_page=?, cashbook_vr=? WHERE id=?",
                              (new_grn.strip(), new_date.strip(), new_amt, new_cb_page.strip(), new_cb_vr.strip(), edit_id))
                    conn.commit()
                    st.success(f"ID {edit_id} की जानकारी अपडेट हो गई!")
                    st.rerun()
                if btn_c2.form_submit_button("🗑️ यह एंट्री डिलीट करें"):
                    c.execute("DELETE FROM tenders WHERE id=?", (edit_id,))
                    conn.commit()
                    st.warning(f"ID {edit_id} डिलीट कर दी गई!")
                    st.rerun()
    else:
        st.info("इस चयन के लिए अभी तक कोई GRN / सिक्योरिटी एंट्री दर्ज नहीं की गई है।")
