import os
import subprocess
import webbrowser
import pandas as pd
from datetime import datetime

def get_downloads_path():
    dl_dir = os.path.join(os.path.expanduser("~"), "Downloads")
    os.makedirs(dl_dir, exist_ok=True)
    return dl_dir

def fmt_rs(n):
    try:
        return f"Rs. {float(n or 0):,.2f}"
    except Exception:
        return "Rs. 0.00"

def generate_mobile_pdf(conn):
    df_w = pd.read_sql_query("SELECT * FROM works_master ORDER BY id DESC", conn)
    df_t = pd.read_sql_query("SELECT * FROM tenders", conn)
    df_b = pd.read_sql_query("SELECT * FROM running_bills", conn)

    works_rows = ""
    if not df_w.empty:
        for idx, (_, w) in enumerate(df_w.iterrows(), 1):
            wname = str(w['work_name'] or "")
            t_sub = df_t[(df_t['work_name'] == wname) & (df_t['status'].isin(['Allotted', 'Old_Work']))]
            contractor = str(t_sub.iloc[0]['contractor_name']) if not t_sub.empty else "Pending"
            wo_no = str(t_sub.iloc[0]['wo_no'] or "-") if not t_sub.empty else "-"
            wo_amt = float(t_sub['wo_amount'].fillna(0).max()) if not t_sub.empty else 0.0

            b_sub = df_b[df_b['work_name'] == wname] if not df_b.empty else pd.DataFrame()
            bill_booked = float(b_sub['bill_amount'].fillna(0).sum()) if not b_sub.empty else 0.0
            pro_booked = float(b_sub['prorata_amount'].fillna(0).sum()) if not b_sub.empty else 0.0
            tot_exp = bill_booked + pro_booked
            balance = wo_amt - tot_exp if wo_amt > 0 else 0.0

            works_rows += f"""
            <tr>
                <td style="text-align:center;">{idx}</td>
                <td><b>{wname}</b><br><small>FY: {w['financial_year'] or '-'} | WO: {wo_no}</small></td>
                <td>{contractor}</td>
                <td style="text-align:right;">{fmt_rs(wo_amt)}</td>
                <td style="text-align:right;">{fmt_rs(bill_booked)}<br><small>Pro: {fmt_rs(pro_booked)}</small></td>
                <td style="text-align:right; color:#15803d; font-weight:bold;">{fmt_rs(tot_exp)}</td>
                <td style="text-align:right; color:#b91c1c; font-weight:bold;">{fmt_rs(balance)}</td>
            </tr>
            """
    if not works_rows:
        works_rows = '<tr><td colspan="7" style="text-align:center;">कोई कार्य उपलब्ध नहीं है।</td></tr>'

    head_map = {}
    if not df_t.empty:
        allot_t = df_t[df_t['status'].isin(['Allotted', 'Old_Work'])]
        for _, r in allot_t.iterrows():
            for h_col, a_col in [('wo_head_1', 'wo_amt_1'), ('wo_head_2', 'wo_amt_2'), ('wo_head_3', 'wo_amt_3')]:
                h = str(r.get(h_col) or "").strip()
                amt = float(r.get(a_col) or 0)
                if h:
                    head_map.setdefault(h, {"wo": 0.0, "exp": 0.0})
                    head_map[h]["wo"] += amt

    if not df_b.empty:
        for _, r in df_b.iterrows():
            for h_col, a_col, p_col in [
                ('budget_head_1', 'head_1_amount', 'head_1_prorata'),
                ('budget_head_2', 'head_2_amount', 'head_2_prorata'),
                ('budget_head_3', 'head_3_amount', 'head_3_prorata')
            ]:
                h = str(r.get(h_col) or "").strip()
                amt = float(r.get(a_col) or 0) + float(r.get(p_col) or 0)
                if h:
                    head_map.setdefault(h, {"wo": 0.0, "exp": 0.0})
                    head_map[h]["exp"] += amt
    heads_rows = ""
    for idx, (h_name, v) in enumerate(head_map.items(), 1):
        bal = v["wo"] - v["exp"]
        heads_rows += f"""
        <tr>
            <td style="text-align:center;">{idx}</td>
            <td><b>{h_name}</b></td>
            <td style="text-align:right;">{fmt_rs(v['wo'])}</td>
            <td style="text-align:right; color:#15803d; font-weight:bold;">{fmt_rs(v['exp'])}</td>
            <td style="text-align:right; color:#b91c1c; font-weight:bold;">{fmt_rs(bal)}</td>
        </tr>
        """
    if not heads_rows:
        heads_rows = '<tr><td colspan="5" style="text-align:center;">कोई बजट हेड रिकॉर्ड नहीं है।</td></tr>'

    emd_rows = ""
    if not df_t.empty:
        pend_t = df_t[df_t['status'].isin(['Pending', 'Unallotted'])]
        for idx, (_, r) in enumerate(pend_t.iterrows(), 1):
            emd_rows += f"""
            <tr>
                <td style="text-align:center;">{idx}</td>
                <td><b>{r['contractor_name'] or ''}</b></td>
                <td>{r['work_name'] or ''}</td>
                <td>{r['grn_tv_no'] or ''} ({r['deposit_date'] or ''})</td>
                <td style="text-align:right; font-weight:bold;">{fmt_rs(r['amount'])}</td>
                <td style="text-align:center;">{r['status'] or ''}</td>
            </tr>
            """
    if not emd_rows:
        emd_rows = '<tr><td colspan="6" style="text-align:center;">कोई पेंडिंग EMD नहीं है।</td></tr>'

    gen_time = datetime.now().strftime("%d.%m.%Y %I:%M %p")
    html_doc = f"""<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="UTF-8">
<title>PWD Account Status Report</title>
<style>
  @page {{ size: A4 landscape; margin: 10mm; }}
  body {{ font-family: 'Segoe UI', Arial, sans-serif; color: #0f172a; font-size: 11px; margin: 0; }}
  .top-bar {{ background: #1e3a8a; color: #fff; padding: 10px 14px; border-radius: 5px; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; }}
  .top-bar h2 {{ margin: 0; font-size: 16px; }}
  h3 {{ background: #e2e8f0; padding: 6px 10px; border-left: 4px solid #1e3a8a; margin: 14px 0 6px 0; font-size: 13px; }}
  table {{ width: 100%; border-collapse: collapse; margin-bottom: 10px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 5px 6px; vertical-align: top; }}
  th {{ background: #f1f5f9; font-weight: bold; text-align: left; }}
  tr {{ page-break-inside: avoid; }}
</style>
</head>
<body>
  <div class="top-bar">
    <h2>📊 PWD Account Live Status Report</h2>
    <span>रिपोर्ट दिनांक: {gen_time}</span>
  </div>

  <h3>1. कार्यों की प्रगति व व्यय स्थिति (Works Status)</h3>
  <table>
    <thead>
      <tr>
        <th style="width:4%; text-align:center;">S.No.</th>
        <th style="width:32%;">कार्य का नाम (Work Name)</th>
        <th style="width:18%;">ठेकेदार / फर्म</th>
        <th style="width:11%; text-align:right;">WO राशि</th>
        <th style="width:12%; text-align:right;">कुल बिल + Pro.</th>
        <th style="width:11%; text-align:right;">कुल बुक खर्च</th>
        <th style="width:12%; text-align:right;">शेष बैलेंस</th>
      </tr>
    </thead>
    <tbody>{works_rows}</tbody>
  </table>

  <h3>2. बजट हेड वार आवंटन व व्यय (Budget Head Summary)</h3>
  <table>
    <thead>
      <tr>
        <th style="width:5%; text-align:center;">S.No.</th>
        <th style="width:44%;">बजट हेड (Budget Head)</th>
        <th style="width:17%; text-align:right;">कुल आवंटित (WO)</th>
        <th style="width:17%; text-align:right;">कुल बुक खर्च</th>
        <th style="width:17%; text-align:right;">शेष बैलेंस</th>
      </tr>
    </thead>
    <tbody>{heads_rows}</tbody>
  </table>

  <h3>3. पेंडिंग व असफल टेंडर EMD विवरण (Pending / Unallotted EMD)</h3>
  <table>
    <thead>
      <tr>
        <th style="width:4%; text-align:center;">S.No.</th>
        <th style="width:20%;">ठेकेदार / फर्म</th>
        <th style="width:36%;">कार्य का नाम</th>
        <th style="width:16%;">GRN / TV व दिनांक</th>
        <th style="width:14%; text-align:right;">EMD राशि</th>
        <th style="width:10%; text-align:center;">स्थिति</th>
      </tr>
    </thead>
    <tbody>{emd_rows}</tbody>
  </table>
</body>
</html>"""
    dl_dir = get_downloads_path()
    temp_html = os.path.join(dl_dir, "_temp_pwd_status.html")
    pdf_path = os.path.join(dl_dir, "PWD_Mobile_Status.pdf")

    with open(temp_html, "w", encoding="utf-8") as f:
        f.write(html_doc)

    browser_paths = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    ]
    browser_exe = next((p for p in browser_paths if os.path.exists(p)), None)

    pdf_created = False
    if browser_exe:
        try:
            if os.path.exists(pdf_path):
                os.remove(pdf_path)
            cmd = [
                browser_exe,
                "--headless",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--print-to-pdf={pdf_path}",
                temp_html
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, creationflags=0x08000000)
            if os.path.exists(pdf_path):
                pdf_created = True
                try:
                    os.remove(temp_html)
                except Exception:
                    pass
        except Exception:
            pdf_created = False

    if not pdf_created:
        fallback_html = os.path.join(dl_dir, "PWD_Mobile_Status.html")
        os.replace(temp_html, fallback_html)
        webbrowser.open(fallback_html)
        return fallback_html

    return pdf_path
