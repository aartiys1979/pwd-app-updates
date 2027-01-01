import streamlit as st
import pandas as pd
import io
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

def get_office_name(conn):
    try:
        cur = conn.cursor()
        cur.execute("SELECT office_name_en, city_en, office_name FROM office_profile LIMIT 1")
        row = cur.fetchone()
        if row:
            if row[0] and str(row[0]).strip():
                city = f", {row[1]}" if (len(row) > 1 and row[1] and str(row[1]).strip()) else ""
                return f"Office of the Executive Engineer, {str(row[0]).strip()}{city}"
            if len(row) > 2 and row[2] and str(row[2]).strip():
                return str(row[2]).strip()
    except Exception:
        pass
    return "Public Works / Water Resources Department"

def format_budget_heads(row, cols):
    vals = []
    for c in cols:
        if c in row.index and pd.notna(row[c]):
            v = str(row[c]).strip()
            if v and v not in ['', 'None', 'nan', '-- हेड चुनें --', '-', '0']:
                if v not in vals:
                    vals.append(v)
    return ", ".join(vals) if vals else "-"

def prepare_master_data(conn):
    works_df = pd.read_sql_query(
        "SELECT * FROM tenders WHERE status IN ('Allotted', 'Old_Work') ORDER BY id DESC",
        conn
    )
    bills_df = pd.read_sql_query("SELECT * FROM running_bills", conn)

    if works_df.empty:
        return pd.DataFrame(), bills_df

    wo_head_cols = [c for c in ['wo_head_1', 'wo_head_2', 'wo_head_3'] if c in works_df.columns]
    works_df['Budget Head'] = works_df.apply(lambda r: format_budget_heads(r, wo_head_cols), axis=1)

    for num_c in ['wo_amount', 'wo_prorata', 'wo_amt_1', 'wo_amt_2', 'wo_amt_3', 'wo_pro_1', 'wo_pro_2', 'wo_pro_3', 'af_amount', 'ts_amount']:
        if num_c not in works_df.columns:
            works_df[num_c] = 0.0
        works_df[num_c] = pd.to_numeric(works_df[num_c], errors='coerce').fillna(0.0)

    works_df['WO Total (With Prorata)'] = works_df['wo_amount'] + works_df['wo_prorata']

    if not bills_df.empty and 'work_name' in bills_df.columns:
        b_clean = bills_df.copy()
        for col in ['bill_amount', 'prorata_amount', 'head_1_amount', 'head_2_amount', 'head_3_amount']:
            if col not in b_clean.columns:
                b_clean[col] = 0.0
            b_clean[col] = pd.to_numeric(b_clean[col], errors='coerce').fillna(0.0)

        b_head_cols = [c for c in ['budget_head_1', 'budget_head_2', 'budget_head_3', 'head_1', 'head_2', 'head_3', 'wo_head_1', 'wo_head_2', 'wo_head_3'] if c in b_clean.columns]
        b_clean['Bill_Budget_Head'] = b_clean.apply(lambda r: format_budget_heads(r, b_head_cols), axis=1)

        works_df['work_key'] = works_df['work_name'].astype(str).str.strip()
        b_clean['work_key'] = b_clean['work_name'].astype(str).str.strip()

        bill_summary = b_clean.groupby(['work_key'], as_index=False).agg({
            'bill_amount': 'sum',
            'prorata_amount': 'sum',
            'head_1_amount': 'sum',
            'head_2_amount': 'sum',
            'head_3_amount': 'sum',
            'Bill_Budget_Head': lambda x: ", ".join(dict.fromkeys([v for v in x if v != "-"])) or "-"
        }).rename(columns={
            'bill_amount': 'Expenditure Up To Date',
            'prorata_amount': 'Prorata Expenditure',
            'head_1_amount': 'Head 1 Exp.',
            'head_2_amount': 'Head 2 Exp.',
            'head_3_amount': 'Head 3 Exp.'
        })

        master_df = pd.merge(works_df, bill_summary, on=['work_key'], how='left')
        master_df['Budget Head'] = master_df.apply(
            lambda r: r['Bill_Budget_Head'] if (r['Budget Head'] == "-" and pd.notna(r.get('Bill_Budget_Head')) and r['Bill_Budget_Head'] != "-") else r['Budget Head'],
            axis=1
        )
        master_df.drop(columns=['Bill_Budget_Head', 'work_key'], inplace=True, errors='ignore')
    else:
        master_df = works_df.copy()
        for col in ['Expenditure Up To Date', 'Prorata Expenditure', 'Head 1 Exp.', 'Head 2 Exp.', 'Head 3 Exp.']:
            master_df[col] = 0.0

    for col in ['Expenditure Up To Date', 'Prorata Expenditure', 'Head 1 Exp.', 'Head 2 Exp.', 'Head 3 Exp.']:
        master_df[col] = pd.to_numeric(master_df[col], errors='coerce').fillna(0.0)

    master_df['Exp. Total (With Prorata)'] = master_df['Expenditure Up To Date'] + master_df['Prorata Expenditure']
    master_df['Balance Amount'] = master_df['wo_amount'] - master_df['Expenditure Up To Date']

    drop_deposit = [c for c in master_df.columns if any(k in c.lower() for k in ['grn', 'deposit_date', 'amount', 'emd', 'security', 'refund', 'tender_fee']) and c not in ['wo_amount', 'boq_amount', 'af_amount', 'ts_amount', 'WO Total (With Prorata)', 'Exp. Total (With Prorata)', 'Balance Amount']]
    master_df.drop(columns=drop_deposit, inplace=True, errors='ignore')

    return master_df, bills_df

def is_numeric_column(col_name):
    if col_name == 'Expenditure Up To Date':
        return True
    c = str(col_name).lower()
    if 'no.' in c or 'date' in c:
        return False
    return any(k in c for k in ['amount', 'expenditure', 'balance', 'allocation', 'exp', 'prorata', 'total', 't.p.'])
def generate_excel_bytes(df, report_title):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Custom_Report', startrow=2)
        ws = writer.sheets['Custom_Report']

        max_col = len(df.columns)
        max_row = len(df) + 3

        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
        title_cell = ws.cell(row=1, column=1, value=report_title)
        title_cell.font = Font(name='Arial', size=13, bold=True, color='1B365D')
        title_cell.alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 24

        thin_side = Side(border_style="thin", color="000000")
        border_all = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
        header_fill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
        total_fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")

        ws.row_dimensions[3].height = 28
        for col_idx, col_name in enumerate(df.columns, 1):
            cell = ws.cell(row=3, column=col_idx)
            cell.font = Font(name='Arial', size=10, bold=True, color='FFFFFF')
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            cell.border = border_all

        for r_idx in range(4, max_row + 1):
            is_grand_total = (r_idx == max_row)
            for c_idx, col_name in enumerate(df.columns, 1):
                cell = ws.cell(row=r_idx, column=c_idx)
                cell.border = border_all
                cell.font = Font(name='Arial', size=10, bold=is_grand_total)
                if is_grand_total:
                    cell.fill = total_fill

                col_low = str(col_name).lower()
                if col_low == 'sr. no.':
                    cell.alignment = Alignment(horizontal='center', vertical='center')
                elif is_numeric_column(col_name):
                    cell.alignment = Alignment(horizontal='right', vertical='center')
                else:
                    cell.alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)

        for c_idx, col_name in enumerate(df.columns, 1):
            col_letter = ws.cell(row=3, column=c_idx).column_letter
            col_low = str(col_name).lower().strip()
            if col_low == 'sr. no.':
                ws.column_dimensions[col_letter].width = 8
            elif 'name of work' in col_low or col_low == 'work_name':
                ws.column_dimensions[col_letter].width = 45
            elif 'contractor' in col_low:
                ws.column_dimensions[col_letter].width = 26
            elif 'head' in col_low and 'exp' not in col_low and 'allocation' not in col_low:
                ws.column_dimensions[col_letter].width = 30
            else:
                ws.column_dimensions[col_letter].width = 18

        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0

    return output.getvalue()
def compute_smart_pdf_widths(df, page_width):
    weights = []
    for col in df.columns:
        c = str(col).lower().strip()
        if c == 'sr. no.':
            weights.append(0.45)
        elif is_numeric_column(col):
            weights.append(1.22)
        elif 'name of work' in c or c == 'work_name':
            weights.append(3.6)
        elif 'contractor' in c:
            weights.append(1.8)
        elif 'head' in c:
            weights.append(1.9)
        else:
            weights.append(1.0)

    total_w = sum(weights)
    return [(w / total_w) * page_width for w in weights]

def generate_pdf_bytes(df, report_title, office_name):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=18, leftMargin=18, topMargin=22, bottomMargin=18
    )
    elements = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'OfficeTitle', parent=styles['Heading2'], alignment=TA_CENTER,
        fontSize=11, spaceAfter=3, textColor=colors.HexColor("#1B365D")
    )
    sub_style = ParagraphStyle(
        'ReportTitle', parent=styles['Heading3'], alignment=TA_CENTER,
        fontSize=9.5, spaceAfter=8, textColor=colors.black
    )
    header_style = ParagraphStyle(
        'HeaderStyle', parent=styles['Normal'], fontSize=7.5, leading=9.5,
        textColor=colors.white, alignment=TA_CENTER
    )
    left_cell = ParagraphStyle('LeftCell', parent=styles['Normal'], fontSize=7.5, leading=9.5, alignment=TA_LEFT)
    center_cell = ParagraphStyle('CenterCell', parent=styles['Normal'], fontSize=7.5, leading=9.5, alignment=TA_CENTER)
    right_cell = ParagraphStyle('RightCell', parent=styles['Normal'], fontSize=7.5, leading=9.5, alignment=TA_RIGHT)

    elements.append(Paragraph(f"<b>{office_name}</b>", title_style))
    elements.append(Paragraph(f"{report_title} (Date: {datetime.now().strftime('%d-%m-%Y')})", sub_style))

    table_data = []
    headers = [Paragraph(f"<b>{str(col)}</b>", header_style) for col in df.columns]
    table_data.append(headers)

    for _, row in df.iterrows():
        is_total = any(str(v) == "GRAND TOTAL" for v in row.values)
        row_cells = []
        for col_name, val in zip(df.columns, row.values):
            txt = "" if pd.isna(val) else str(val)
            c_low = str(col_name).lower()
            if c_low == 'sr. no.':
                st_use = center_cell
            elif is_numeric_column(col_name):
                st_use = right_cell
            else:
                st_use = left_cell
            row_cells.append(Paragraph(f"<b>{txt}</b>" if is_total else txt, st_use))
        table_data.append(row_cells)

    page_width = landscape(A4)[0] - 36
    col_widths = compute_smart_pdf_widths(df, page_width)

    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1B365D")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor("#F4F6F9")]),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#E2E8F0")),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(tbl)
    doc.build(elements)
    return buffer.getvalue()
def show(conn):
    st.subheader("📊 कस्टम रिपोर्ट जनरेटर (Custom Report Builder)")
    office_name = get_office_name(conn)

    report_mode = st.radio(
        "रिपोर्ट का आधार चुनें:",
        ["कार्यवार मास्टर रिपोर्ट (Menu 3, 4 व 5 Summary)", "बिलवार विस्तृत रिपोर्ट (Menu 5 Running Bills)"],
        horizontal=True
    )

    master_df, bills_df = prepare_master_data(conn)

    if report_mode == "कार्यवार मास्टर रिपोर्ट (Menu 3, 4 व 5 Summary)":
        df = master_df.copy()
        if df.empty:
            st.info("रिपोर्ट के लिए कार्य/वर्क ऑर्डर डेटा उपलब्ध नहीं है।")
            return

        rename_map = {
            'work_name': 'Name of Work',
            'contractor_name': 'Name of Contractor',
            'contractor_address': 'Contractor Address',
            'financial_year': 'Financial Year',
            'status': 'Work Type',
            'wo_no': 'Work Order No.',
            'wo_date': 'Work Order Date',
            'af_amount': 'A&F Amount',
            'ts_amount': 'TS Amount',
            'boq_amount': 'BOQ Amount',
            'tender_premium': 'T.P. (%)',
            'stipulated_start': 'Stipulated Start Date',
            'stipulated_comp': 'Stipulated Completion Date',
            'actual_start': 'Actual Start Date',
            'actual_comp': 'Actual Completion Date',
            'wo_amount': 'Work Order Amount',
            'wo_prorata': 'WO Prorata',
            'WO Total (With Prorata)': 'WO Total',
            'Prorata Expenditure': 'Exp. Prorata',
            'Exp. Total (With Prorata)': 'Expenditure Total',
            'wo_head_1': 'Budget Head 1',
            'wo_amt_1': 'Head 1 Allocation',
            'wo_pro_1': 'Head 1 Prorata',
            'wo_head_2': 'Budget Head 2',
            'wo_amt_2': 'Head 2 Allocation',
            'wo_pro_2': 'Head 2 Prorata',
            'wo_head_3': 'Budget Head 3',
            'wo_amt_3': 'Head 3 Allocation',
            'wo_pro_3': 'Head 3 Prorata'
        }
        df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})
        df['Balance Total (With Pro.)'] = df['WO Total'] - df['Expenditure Total']

        preferred_order = [
            'Name of Work', 'Name of Contractor', 'Budget Head',
            'Work Order Amount', 'WO Prorata', 'WO Total',
            'Expenditure Up To Date', 'Exp. Prorata', 'Expenditure Total',
            'Balance Amount', 'Balance Total (With Pro.)'
        ]
        ordered_cols = [c for c in preferred_order if c in df.columns] + [c for c in df.columns if c not in preferred_order and c != 'id']
        df = df[ordered_cols]

        default_cols = [c for c in [
            'Name of Work', 'Name of Contractor', 'Budget Head',
            'Work Order Amount', 'WO Prorata', 'WO Total',
            'Expenditure Up To Date', 'Exp. Prorata', 'Expenditure Total',
            'Balance Amount'
        ] if c in df.columns]

    else:
        df = bills_df.copy()
        if df.empty:
            st.info("रिपोर्ट के लिए रनिंग बिल डेटा उपलब्ध नहीं है।")
            return

        for pcol in ['bill_amount', 'prorata_amount', 'head_1_amount', 'head_2_amount', 'head_3_amount', 'head_1_prorata', 'head_2_prorata', 'head_3_prorata']:
            if pcol not in df.columns:
                df[pcol] = 0.0
            df[pcol] = pd.to_numeric(df[pcol], errors='coerce').fillna(0.0)

        df['Bill Total'] = df['bill_amount'] + df['prorata_amount']

        b_head_cols = [c for c in ['budget_head_1', 'budget_head_2', 'budget_head_3', 'head_1', 'head_2', 'head_3'] if c in df.columns]
        df['Budget Head'] = df.apply(lambda r: format_budget_heads(r, b_head_cols), axis=1)

        drop_dep = [c for c in df.columns if any(k in c.lower() for k in ['deposit', 'deduction', 'grn', 'emd', 'security', 'refund'])]
        df.drop(columns=drop_dep, inplace=True, errors='ignore')

        rename_map = {
            'work_name': 'Name of Work',
            'contractor_name': 'Name of Contractor',
            'bill_type': 'Bill No.',
            'bill_no': 'Bill No.',
            'bill_date': 'Bill Date',
            'bill_amount': 'Gross Bill Amount',
            'prorata_amount': 'Bill Prorata',
            'head_1_amount': 'Head 1 Exp.',
            'head_2_amount': 'Head 2 Exp.',
            'head_3_amount': 'Head 3 Exp.'
        }
        df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})
        default_cols = [c for c in [
            'Name of Work', 'Name of Contractor', 'Budget Head', 'Bill No.', 'Bill Date',
            'Gross Bill Amount', 'Bill Prorata', 'Bill Total'
        ] if c in df.columns]

    st.markdown("#### 🔍 डेटा फ़िल्टर करें (Filters)")
    f_col1, f_col2, f_col3 = st.columns(3)

    if 'Name of Work' in df.columns:
        works = ["सभी कार्य (All Works)"] + sorted(df['Name of Work'].dropna().astype(str).unique().tolist())
        sel_work = f_col1.selectbox("कार्य चुनें:", works)
        if sel_work != "सभी कार्य (All Works)":
            df = df[df['Name of Work'].astype(str) == sel_work]

    if 'Name of Contractor' in df.columns:
        firms = ["सभी ठेकेदार (All Contractors)"] + sorted(df['Name of Contractor'].dropna().astype(str).unique().tolist())
        sel_firm = f_col2.selectbox("ठेकेदार/फर्म चुनें:", firms)
        if sel_firm != "सभी ठेकेदार (All Contractors)":
            df = df[df['Name of Contractor'].astype(str) == sel_firm]

    if 'Budget Head' in df.columns:
        heads = ["सभी बजट हेड (All Heads)"] + sorted(df['Budget Head'].dropna().astype(str).unique().tolist())
        sel_head = f_col3.selectbox("बजट हेड चुनें:", heads)
        if sel_head != "सभी बजट हेड (All Heads)":
            df = df[df['Budget Head'].astype(str) == sel_head]

    st.markdown("#### ⚙️ अपनी रिपोर्ट के कॉलम व हेडिंग चुनें")
    c1, c2 = st.columns([3, 1])
    report_title = c1.text_input("रिपोर्ट का शीर्षक (Report Heading):", value="Statement of Works & Expenditure")
    include_sr_no = c2.checkbox("Sr. No. जोड़ें", value=True)

    available_cols = [c for c in df.columns if c != 'id']
    if not default_cols:
        default_cols = available_cols[:6]

    selected_cols = st.multiselect(
        "रिपोर्ट में दिखने वाले कॉलम चुनें (किसी भी कॉलम को x से हटाएं या वापस जोड़ें):",
        options=available_cols,
        default=default_cols
    )

    if not selected_cols:
        st.warning("कृपया रिपोर्ट देखने के लिए कम से कम एक कॉलम चुनें।")
        return

    filtered_df = df[selected_cols].copy().reset_index(drop=True)

    if include_sr_no:
        filtered_df.insert(0, 'Sr. No.', range(1, len(filtered_df) + 1))

    final_cols = filtered_df.columns.tolist()
    total_row = {}
    label_placed = False

    for col in final_cols:
        if is_numeric_column(col):
            filtered_df[col] = pd.to_numeric(filtered_df[col], errors='coerce').fillna(0.0)
            total_row[col] = round(filtered_df[col].sum(), 2)
            filtered_df[col] = filtered_df[col].map(lambda x: f"{x:,.2f}")
        elif not label_placed and col != 'Sr. No.':
            total_row[col] = "GRAND TOTAL"
            label_placed = True
        else:
            total_row[col] = ""

    if not label_placed and final_cols:
        total_row[final_cols[0]] = "GRAND TOTAL"

    for col in final_cols:
        if isinstance(total_row[col], (int, float)):
            total_row[col] = f"{total_row[col]:,.2f}"

    final_df = pd.concat([filtered_df, pd.DataFrame([total_row])], ignore_index=True)

    st.markdown("#### 📋 रिपोर्ट प्रीव्यू (Preview)")
    st.dataframe(final_df, use_container_width=True, hide_index=True)

    st.markdown("#### 📥 रिपोर्ट डाउनलोड करें")
    dl1, dl2 = st.columns(2)

    try:
        excel_data = generate_excel_bytes(final_df, report_title)
        dl1.download_button(
            label="📗 Excel (.xlsx) में डाउनलोड करें",
            data=excel_data,
            file_name=f"Custom_Report_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )
    except Exception as e:
        dl1.error(f"Excel बनाने में त्रुटि: {e}")

    try:
        pdf_data = generate_pdf_bytes(final_df, report_title, office_name)
        dl2.download_button(
            label="📕 Direct PDF (.pdf) में डाउनलोड करें",
            data=pdf_data,
            file_name=f"Custom_Report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
            mime="application/pdf",
            use_container_width=True
        )
    except Exception as e:
        dl2.error(f"PDF बनाने में त्रुटि: {e}")
