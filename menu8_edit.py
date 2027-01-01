import streamlit as st
import pandas as pd

def show(conn):
    c = conn.cursor()
    for col in ["head_1_prorata", "head_2_prorata", "head_3_prorata"]:
        try:
            c.execute(f"ALTER TABLE running_bills ADD COLUMN {col} REAL DEFAULT 0.0")
        except Exception:
            pass
    conn.commit()

    st.subheader("गलत एंट्री को सुधारें (Edit) या हटाएं (Delete)")
    table_choice = st.radio("किस रिकॉर्ड में बदलाव करना है?", [
        "रनिंग बिल रिकॉर्ड (Head-wise Amount व Prorata एडिट)",
        "टेंडर / वर्क ऑर्डर रिकॉर्ड (Prorata एडिट)",
        "कार्य मास्टर (Works Master)"
    ])
    
    if table_choice == "रनिंग बिल रिकॉर्ड (Head-wise Amount व Prorata एडिट)":
        df_b = pd.read_sql_query("SELECT * FROM running_bills", conn)
        if not df_b.empty:
            for col in ['prorata_amount', 'head_1_prorata', 'head_2_prorata', 'head_3_prorata']:
                if col not in df_b.columns:
                    df_b[col] = 0.0
                df_b[col] = df_b[col].fillna(0.0)

            st.dataframe(df_b[['id', 'work_name', 'bill_type', 'bill_amount', 'prorata_amount', 'head_1_amount', 'head_1_prorata', 'head_2_amount', 'head_2_prorata', 'head_3_amount', 'head_3_prorata']], use_container_width=True)
            
            b_id = st.selectbox(
                "सुधार करने के लिए कार्य चुनें (Work Name):",
                df_b['id'].tolist(),
                format_func=lambda x: f"{df_b[df_b['id']==x]['work_name'].values[0]}  [{df_b[df_b['id']==x]['bill_type'].values[0]}]"
            )
            brow = df_b[df_b['id'] == b_id].iloc[0]
            
            with st.form("edit_bill"):
                st.markdown("#### मुख्य बिल व कटौती विवरण:")
                c1, c2, c3, c4 = st.columns(4)
                eb_type = c1.text_input("बिल नंबर / प्रकार", value=str(brow['bill_type'] or ""))
                eb_amt = c2.number_input("कुल Bill Amount", value=float(brow['bill_amount'] or 0.0), step=10.0)
                eb_d2 = c3.number_input("Deposit 2nd", value=float(brow['deposit_2nd'] or 0.0), step=10.0)
                eb_d5 = c4.number_input("Deposit 5th", value=float(brow['deposit_5th'] or 0.0), step=10.0)
                
                st.markdown("#### तीनों बजट हेड की राशि और Prorata मैन्युअल सुधारें:")
                # Head 1
                h1_c1, h1_c2, h1_c3 = st.columns([2, 1.5, 1.5])
                h1_c1.text_input("Budget Head 1", value=str(brow['budget_head_1'] or "Head 1"), disabled=True)
                eh1_amt = h1_c2.number_input("Head 1 Amount", value=float(brow['head_1_amount'] or 0.0), step=10.0)
                eh1_pro = h1_c3.number_input("Head 1 Prorata", value=float(brow['head_1_prorata'] or 0.0), step=1.0)
                
                # Head 2
                h2_c1, h2_c2, h2_c3 = st.columns([2, 1.5, 1.5])
                h2_c1.text_input("Budget Head 2", value=str(brow['budget_head_2'] or "Head 2"), disabled=True)
                eh2_amt = h2_c2.number_input("Head 2 Amount", value=float(brow['head_2_amount'] or 0.0), step=10.0)
                eh2_pro = h2_c3.number_input("Head 2 Prorata", value=float(brow['head_2_prorata'] or 0.0), step=1.0)
                
                # Head 3
                h3_c1, h3_c2, h3_c3 = st.columns([2, 1.5, 1.5])
                h3_c1.text_input("Budget Head 3", value=str(brow['budget_head_3'] or "Head 3"), disabled=True)
                eh3_amt = h3_c2.number_input("Head 3 Amount", value=float(brow['head_3_amount'] or 0.0), step=10.0)
                eh3_pro = h3_c3.number_input("Head 3 Prorata", value=float(brow['head_3_prorata'] or 0.0), step=1.0)
                
                eb_tot_pro = st.number_input("कुल Bill Prorata (तीनों हेड का जोड़ रखने के लिए 0 छोड़ें)", value=0.0, step=1.0)
                
                col_u, col_d = st.columns(2)
                if col_u.form_submit_button("💾 बिल और हेड-वाइज Prorata सेव करें"):
                    final_tot_pro = (eh1_pro + eh2_pro + eh3_pro) if eb_tot_pro == 0 else eb_tot_pro
                    c.execute('''UPDATE running_bills SET 
                                    bill_type=?, bill_amount=?, prorata_amount=?, deposit_2nd=?, deposit_5th=?,
                                    head_1_amount=?, head_1_prorata=?,
                                    head_2_amount=?, head_2_prorata=?,
                                    head_3_amount=?, head_3_prorata=?
                                 WHERE id=?''',
                              (eb_type.strip(), eb_amt, final_tot_pro, eb_d2, eb_d5,
                               eh1_amt, eh1_pro, eh2_amt, eh2_pro, eh3_amt, eh3_pro, b_id))
                    conn.commit()
                    st.success(f"बिल अपडेट हो गया! कुल Prorata: {final_tot_pro:.2f} | कुल (Bill + Prorata): {eb_amt + final_tot_pro:.2f}")
                    st.rerun()
                if col_d.form_submit_button("🗑️ इस बिल को डिलीट करें"):
                    c.execute("DELETE FROM running_bills WHERE id=?", (b_id,))
                    conn.commit()
                    st.warning("बिल डिलीट हो गया!")
                    st.rerun()
    elif table_choice == "टेंडर / वर्क ऑर्डर रिकॉर्ड (Prorata एडिट)":
        df_t = pd.read_sql_query("SELECT * FROM tenders", conn)
        if not df_t.empty:
            st.dataframe(df_t[['id', 'work_name', 'contractor_name', 'wo_amount', 'wo_prorata', 'status']], use_container_width=True)
            rec_id = st.selectbox(
                "कार्य चुनें (Work Name):",
                df_t['id'].tolist(),
                format_func=lambda x: f"{df_t[df_t['id']==x]['work_name'].values[0]}  ({df_t[df_t['id']==x]['contractor_name'].values[0]} - {df_t[df_t['id']==x]['status'].values[0]})"
            )
            row = df_t[df_t['id'] == rec_id].iloc[0]
            with st.form("edit_tender"):
                e_work = st.text_input("कार्य का नाम", value=row['work_name'])
                e_firm = st.text_input("फर्म का नाम", value=row['contractor_name'])
                c1, c2, c3 = st.columns(3)
                e_amt = c1.number_input("EMD राशि", value=float(row['amount'] or 0.0))
                e_wo = c2.number_input("वर्क ऑर्डर राशि", value=float(row['wo_amount'] or 0.0))
                e_pro = c3.number_input("WO 4% Prorata राशि", value=float(row['wo_prorata'] or 0.0))
                col_u, col_d = st.columns(2)
                if col_u.form_submit_button("💾 अपडेट करें"):
                    c.execute("UPDATE tenders SET work_name=?, contractor_name=?, amount=?, wo_amount=?, wo_prorata=? WHERE id=?",
                              (e_work, e_firm, e_amt, e_wo, e_pro, rec_id))
                    conn.commit()
                    st.success("रिकॉर्ड और Prorata अपडेट हो गया!")
                    st.rerun()
                if col_d.form_submit_button("🗑️ डिलीट करें"):
                    c.execute("DELETE FROM tenders WHERE id=?", (rec_id,))
                    conn.commit()
                    st.warning("डिलीट हो गया!")
                    st.rerun()

    elif table_choice == "कार्य मास्टर (Works Master)":
        df_w = pd.read_sql_query("SELECT * FROM works_master", conn)
        if not df_w.empty:
            st.dataframe(df_w, use_container_width=True)
            w_id = st.selectbox(
                "कार्य चुनें (Work Name):",
                df_w['id'].tolist(),
                format_func=lambda x: f"{df_w[df_w['id']==x]['work_name'].values[0]}"
            )
            if st.button("🗑️ चयनित कार्य डिलीट करें"):
                c.execute("DELETE FROM works_master WHERE id=?", (w_id,))
                conn.commit()
                st.warning("कार्य डिलीट हो गया!")
                st.rerun()
