import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
import hashlib
import urllib.parse


# --- DATABASE INITIALIZATION ---
def init_db():
    conn = sqlite3.connect('aiverse_hisaab_pro.db', check_same_thread=False)
    c = conn.cursor()
    # User accounts table
    c.execute('CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT)')
    # Contacts table with phone numbers
    c.execute('CREATE TABLE IF NOT EXISTS contacts (id INTEGER PRIMARY KEY, name TEXT, phone TEXT, user_ref TEXT)')
    # Lending/Borrowing transactions (Hisaab)
    c.execute(
        'CREATE TABLE IF NOT EXISTS transactions (id INTEGER PRIMARY KEY, contact_id INTEGER, amount REAL, note TEXT, date TEXT)')
    # Physical Cash Flow tracking
    c.execute(
        'CREATE TABLE IF NOT EXISTS cash_log (id INTEGER PRIMARY KEY, user_ref TEXT, type TEXT, amount REAL, note TEXT, date TEXT)')
    conn.commit()
    return conn, c


conn, c = init_db()


# --- SECURITY UTILITIES ---
def make_hashes(password):
    return hashlib.sha256(str.encode(password)).hexdigest()


def check_hashes(password, hashed_text):
    return make_hashes(password) == hashed_text


# --- SESSION MANAGEMENT ---
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False

st.set_page_config(page_title="Hisaab & Cash Pro", layout="wide")

# --- AUTHENTICATION SCREEN ---
if not st.session_state.logged_in:
    st.title("🚀 Aiverse & Iqbal Structural Solutions")
    tab1, tab2 = st.tabs(["Login", "Register Account"])

    with tab1:
        u = st.text_input("Username")
        p = st.text_input("Password", type='password')
        if st.button("Login"):
            c.execute('SELECT password FROM users WHERE username = ?', (u,))
            res = c.fetchone()
            if res and check_hashes(p, res[0]):
                st.session_state.logged_in = True
                st.session_state.username = u
                st.rerun()
            else:
                st.error("Invalid credentials.")

    with tab2:
        new_u = st.text_input("Choose Username")
        new_p = st.text_input("Choose Password", type='password')
        if st.button("Register"):
            try:
                c.execute('INSERT INTO users VALUES (?,?)', (new_u, make_hashes(new_p)))
                conn.commit()
                st.success("Account created! Go to Login tab.")
            except:
                st.error("Username already exists.")

# --- MAIN APPLICATION ---
else:
    st.sidebar.title(f"👤 {st.session_state.username}")
    menu = ["Dashboard (Hisaab)", "Cash Flow", "Manage Contacts", "Admin Panel"]
    choice = st.sidebar.selectbox("Navigation", menu)

    # 1. DASHBOARD: THE HISAAB LEDGER
    if choice == "Dashboard (Hisaab)":
        st.header("📈 Lending & Borrowing Ledger")
        contacts = pd.read_sql_query("SELECT * FROM contacts WHERE user_ref=?", conn,
                                     params=(st.session_state.username,))

        if not contacts.empty:
            sel_contact = st.selectbox("Select Contact", contacts['name'])
            c_row = contacts[contacts['name'] == sel_contact].iloc[0]

            col1, col2 = st.columns([1, 2])
            with col1:
                st.subheader("Add Record")
                amt = st.number_input("Amount (Owed to you: +, You Owe: -)", value=0.0)
                note = st.text_input("Note (e.g., Raw material, Project Advance)")

                # SMART SYNC FEATURE
                sync_cash = st.checkbox("Also record in Cash Flow?", value=True)

                if st.button("Save Entry"):
                    dt = datetime.now().strftime("%Y-%m-%d %H:%M")
                    # Update Hisaab Table
                    c.execute("INSERT INTO transactions (contact_id, amount, note, date) VALUES (?,?,?,?)",
                              (int(c_row['id']), amt, note, dt))

                    # If sync is checked, automatically update the physical cash log
                    if sync_cash:
                        # If you get paid (amount is negative in hisaab), it's Cash In.
                        # If you pay someone (amount is negative to clear debt), it's Cash Out.
                        c_type = "Cash In" if amt < 0 else "Cash Out"
                        c.execute("INSERT INTO cash_log (user_ref, type, amount, note, date) VALUES (?,?,?,?,?)",
                                  (st.session_state.username, c_type, abs(amt), f"Hisaab: {sel_contact} ({note})", dt))

                    conn.commit()
                    st.success("Transaction Synced!")
                    st.rerun()

            with col2:
                ledger = pd.read_sql_query("SELECT amount, note, date FROM transactions WHERE contact_id=?", conn,
                                           params=(int(c_row['id']),))
                st.dataframe(ledger, use_container_width=True)
                balance = ledger['amount'].sum()
                st.metric("Net Balance", f"Rs. {balance}")

            # WhatsApp Feature
            st.divider()
            st.subheader("📲 WhatsApp Notification")
            msg = f"Asalam-o-Alaikum {sel_contact}, the current hisaab balance is Rs. {balance}. Please check."
            if st.button("Send to WhatsApp"):
                link = f"https://wa.me/{c_row['phone']}?text={urllib.parse.quote(msg)}"
                st.markdown(f'<a href="{link}" target="_blank">Open WhatsApp Chat</a>', unsafe_allow_html=True)
        else:
            st.info("Please add contacts in the 'Manage Contacts' section first.")

    # 2. CASH FLOW MANAGER
    elif choice == "Cash Flow":
        st.header("💵 Cash Flow (Physical Money)")
        cash_df = pd.read_sql_query("SELECT * FROM cash_log WHERE user_ref=?", conn,
                                    params=(st.session_state.username,))

        if not cash_df.empty:
            in_val = cash_df[cash_df['type'] == "Cash In"]['amount'].sum()
            out_val = cash_df[cash_df['type'] == "Cash Out"]['amount'].sum()

            st.metric("Total Cash on Hand", f"Rs. {in_val - out_val}")
            st.dataframe(cash_df.sort_values(by='id', ascending=False), use_container_width=True)
        else:
            st.info("No cash movements recorded yet.")

    # 3. CONTACT MANAGEMENT
    elif choice == "Manage Contacts":
        st.header("👤 Contact Directory")
        with st.form("add_c"):
            name = st.text_input("Full Name")
            phone = st.text_input("WhatsApp Number (e.g., 923364987786)")
            if st.form_submit_button("Add Contact"):
                c.execute("INSERT INTO contacts (name, phone, user_ref) VALUES (?,?,?)",
                          (name, phone, st.session_state.username))
                conn.commit()
                st.success(f"Added {name} to your directory.")

    # 4. ADMIN PANEL
    elif choice == "Admin Panel":
        if st.session_state.username.lower() == "admin":
            st.header("👑 Admin Controls")
            users = pd.read_sql_query("SELECT username FROM users", conn)
            st.write("Registered Users:")
            st.table(users)
        else:
            st.error("Restricted access.")

    if st.sidebar.button("Logout"):
        st.session_state.logged_in = False
        st.rerun()