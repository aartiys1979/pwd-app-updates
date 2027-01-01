import sqlite3
import pandas as pd
import streamlit as st

def get_connection():
    conn = sqlite3.connect('pwd_accounts.db', timeout=30.0, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn

def init_db():
    conn = get_connection()
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS budget_heads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    head_code TEXT UNIQUE,
                    description TEXT
                )''')
    c.execute('''CREATE TABLE IF NOT EXISTS contractors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    firm_name TEXT UNIQUE,
                    address TEXT
                )''')
    c.execute('''CREATE TABLE IF NOT EXISTS works_master (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    work_name TEXT UNIQUE,
                    financial_year TEXT,
                    af_no TEXT DEFAULT '',
                    af_date TEXT DEFAULT '',
                    af_amount REAL DEFAULT 0.0,
                    ts_amount REAL DEFAULT 0.0
                )''')
    c.execute('''CREATE TABLE IF NOT EXISTS tenders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    work_name TEXT,
                    financial_year TEXT,
                    contractor_name TEXT,
                    contractor_address TEXT,
                    grn_tv_no TEXT,
                    deposit_date TEXT,
                    amount REAL,
                    status TEXT DEFAULT 'Pending',
                    cashbook_page TEXT DEFAULT '',
                    cashbook_vr TEXT DEFAULT ''
                )''')
    c.execute('''CREATE TABLE IF NOT EXISTS running_bills (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    work_name TEXT,
                    contractor_name TEXT,
                    bill_type TEXT,
                    bill_amount REAL,
                    deposit_2nd REAL,
                    deposit_5th REAL,
                    other_deduction REAL,
                    bill_date TEXT
                )''')

    tender_cols = [
        ("wo_no", "TEXT DEFAULT ''"), ("wo_date", "TEXT DEFAULT ''"),
        ("wo_amount", "REAL DEFAULT 0.0"), ("wo_prorata", "REAL DEFAULT 0.0"),
        ("wo_head_1", "TEXT DEFAULT ''"), ("wo_amt_1", "REAL DEFAULT 0.0"),
        ("wo_head_2", "TEXT DEFAULT ''"), ("wo_amt_2", "REAL DEFAULT 0.0"),
        ("wo_head_3", "TEXT DEFAULT ''"), ("wo_amt_3", "REAL DEFAULT 0.0"),
        ("cashbook_page", "TEXT DEFAULT ''"), ("cashbook_vr", "TEXT DEFAULT ''")
    ]
    for col, dtype in tender_cols:
        try: c.execute(f"ALTER TABLE tenders ADD COLUMN {col} {dtype}")
        except sqlite3.OperationalError: pass

    bill_cols = [
        ("prorata_amount", "REAL DEFAULT 0.0"),
        ("budget_head_1", "TEXT DEFAULT ''"), ("head_1_amount", "REAL DEFAULT 0.0"),
        ("budget_head_2", "TEXT DEFAULT ''"), ("head_2_amount", "REAL DEFAULT 0.0"),
        ("budget_head_3", "TEXT DEFAULT ''"), ("head_3_amount", "REAL DEFAULT 0.0")
    ]
    for col, dtype in bill_cols:
        try: c.execute(f"ALTER TABLE running_bills ADD COLUMN {col} {dtype}")
        except sqlite3.OperationalError: pass

    work_cols = [
        ("af_no", "TEXT DEFAULT ''"), ("af_date", "TEXT DEFAULT ''"),
        ("af_amount", "REAL DEFAULT 0.0"), ("ts_amount", "REAL DEFAULT 0.0")
    ]
    for col, dtype in work_cols:
        try: c.execute(f"ALTER TABLE works_master ADD COLUMN {col} {dtype}")
        except sqlite3.OperationalError: pass

    conn.commit()
    return conn

def get_head_options(conn):
    df_h = pd.read_sql_query("SELECT head_code, description FROM budget_heads", conn)
    return ["-- हेड चुनें --"] + [f"{r.head_code} ({r.description})" if r.description else r.head_code for r in df_h.itertuples()]

def get_contractor_dict(conn):
    df_c = pd.read_sql_query("SELECT firm_name, address FROM contractors", conn)
    return dict(zip(df_c['firm_name'], df_c['address']))

def get_works_dict(conn):
    df_w = pd.read_sql_query("SELECT work_name, financial_year FROM works_master", conn)
    return dict(zip(df_w['work_name'], df_w['financial_year']))


def render_wrapped_table(df, col_widths):
    if df.empty:
        st.info("अभी कोई रिकॉर्ड उपलब्ध नहीं है।")
        return
    lt, gt = chr(60), chr(62)
    html = f'{lt}table style="width:100%; border-collapse:collapse; font-family:Arial, sans-serif; font-size:13px; background:white; color:black;"{gt}'
    html += f'{lt}thead{gt}{lt}tr style="background-color:#f0f2f6; border-bottom:2px solid #ccc;"{gt}'
    for col, width in zip(df.columns, col_widths):
        html += f'{lt}th style="width:{width}; padding:7px 6px; text-align:left; border:1px solid #ddd;"{gt}{col}{lt}/th{gt}'
    html += f'{lt}/tr{gt}{lt}/thead{gt}{lt}tbody{gt}'
    for row in df.itertuples(index=False):
        html += f'{lt}tr style="border-bottom:1px solid #ddd;"{gt}'
        for val, width in zip(row, col_widths):
            html += f'{lt}td style="width:{width}; padding:6px; border:1px solid #ddd; white-space:normal; word-wrap:break-word; vertical-align:top;"{gt}{val}{lt}/td{gt}'
        html += f'{lt}/tr{gt}'
    html += f'{lt}/tbody{gt}{lt}/table{gt}{lt}br{gt}'
    st.markdown(html, unsafe_allow_html=True)
def init_office_profile(conn):
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS office_profile (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            dept_name TEXT,
            office_name_en TEXT,
            office_name_hi TEXT,
            city_hi TEXT,
            xen_name_hi TEXT,
            xen_desig_hi TEXT,
            aen_seal_hi TEXT
        )
    """)
    c.execute("SELECT COUNT(*) FROM office_profile WHERE id = 1")
    if c.fetchone()[0] == 0:
        c.execute("""
            INSERT INTO office_profile (
                id, dept_name, office_name_en, office_name_hi, city_hi,
                xen_name_hi, xen_desig_hi, aen_seal_hi
            ) VALUES (
                1,
                'Government of Rajasthan - Public Works / Water Resources Department',
                'Office of the Executive Engineer, W.R. Division',
                'भाखड़ा सिद्धमुख रेगुलेशन खण्ड',
                'हनुमानगढ़',
                '(सुनील काजला)',
                'अधिशाषी अभियन्ता',
                'सहायक अभियन्ता\nज. सं. रेगुलेशन उपखण्ड द्वितीय\nहनुमानगढ़'
            )
        """)
    conn.commit()

def get_office_profile(conn):
    init_office_profile(conn)
    c = conn.cursor()
    c.execute("SELECT dept_name, office_name_en, office_name_hi, city_hi, xen_name_hi, xen_desig_hi, aen_seal_hi FROM office_profile WHERE id = 1")
    row = c.fetchone()
    return {
        "dept_name": row[0] or "",
        "office_name_en": row[1] or "",
        "office_name_hi": row[2] or "",
        "city_hi": row[3] or "",
        "xen_name_hi": row[4] or "",
        "xen_desig_hi": row[5] or "",
        "aen_seal_hi": row[6] or ""
    }
