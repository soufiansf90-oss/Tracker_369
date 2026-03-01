import streamlit as st
import pandas as pd
import numpy as np
import sqlite3
import plotly.express as px
from datetime import datetime

# --- 1. CONFIGURATION & NEON STYLE ---
st.set_page_config(page_title="369 Tracker Pro", layout="wide", initial_sidebar_state="collapsed")

st.markdown("""
    <style>
    .main { background-color: #0b0e11; color: #eaecef; }
    div[data-testid="stMetric"] { 
        background-color: #1e2329; border: 1px solid #30363d; 
        border-radius: 12px; padding: 20px; text-align: center;
        box-shadow: 0 4px 15px rgba(0,0,0,0.3);
    }
    .logo-text {
        color: #00d4ff; font-size: 38px; font-weight: 900;
        letter-spacing: 3px; text-shadow: 0 0 20px rgba(0, 212, 255, 0.8);
        text-align: center; padding: 20px 0; font-family: 'Orbitron', sans-serif;
    }
    .stProgress > div > div > div > div { background-color: #00d4ff; }
    .stTabs [data-baseweb="tab-list"] { gap: 10px; }
    .stTabs [data-baseweb="tab"] {
        background-color: #1e2329; border-radius: 8px;
        color: #8b949e; padding: 12px 20px; font-weight: bold;
    }
    .stTabs [aria-selected="true"] {
        color: #00d4ff !important; border-bottom: 3px solid #00d4ff !important;
    }
    </style>
    """, unsafe_allow_html=True)

st.markdown('<div class="logo-text">369 tracker</div>', unsafe_allow_html=True)

# --- 2. DATABASE ENGINE ---
conn = sqlite3.connect('tracker_369_v9_ultimate.db', check_same_thread=False)
c = conn.cursor()
c.execute('CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY, name TEXT, balance REAL)')
c.execute('''CREATE TABLE IF NOT EXISTS trades 
             (id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INTEGER, pair TEXT, profit REAL, 
              risk_p REAL, rr REAL, date TEXT, setup TEXT, emotion TEXT, rule_compliance TEXT)''')
conn.commit()

# --- 3. ACCOUNTS MANAGEMENT (Sidebar) ---
st.sidebar.markdown("### 🏦 Accounts Manager")
accounts = pd.read_sql_query("SELECT * FROM accounts", conn)

if accounts.empty:
    with st.form("init_acc"):
        st.info("👋 Welcome! Create your first trading account to start.")
        acc_name = st.text_input("Account Name (e.g. FTMO 100k)")
        acc_bal = st.number_input("Starting Capital ($)", value=10000.0)
        if st.form_submit_button("Launch Journal"):
            c.execute("INSERT INTO accounts (name, balance) VALUES (?,?)", (acc_name, acc_bal))
            conn.commit()
            st.rerun()
    st.stop()

active_acc_name = st.sidebar.selectbox("🎯 Select Account", accounts['name'].tolist())
acc_row = accounts[accounts['name'] == active_acc_name]
acc_id = acc_row['id'].values[0]
starting_bal = acc_row['balance'].values[0]

if st.sidebar.button("➕ Create Another Account"):
    c.execute("DELETE FROM accounts WHERE id = -1") # Dummy to trigger refresh logic if needed
    st.sidebar.info("Refresh page to add new account form.") # Simplified for UI flow

# --- 4. DATA PROCESSING & ANALYTICS ENGINE ---
df = pd.read_sql_query(f"SELECT * FROM trades WHERE account_id = {acc_id}", conn)

def calculate_metrics(df, capital):
    if df.empty: return None
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date')
    df['profit_pct'] = (df['profit'] / capital) * 100
    df['cum_pct'] = df['profit_pct'].cumsum()
    
    wins = df[df['profit'] > 0]
    losses = df[df['profit'] < 0]
    
    # Advanced Stats
    win_rate = (len(wins) / len(df)) * 100
    pf = wins['profit'].sum() / abs(losses['profit'].sum()) if not losses.empty else 10.0
    expectancy = ((len(wins)/len(df)) * (wins['profit'].mean() if not wins.empty else 0)) - \
                 ((len(losses)/len(df)) * (abs(losses['profit'].mean()) if not losses.empty else 0))
    
    # Drawdown Calculation
    df['cum_val'] = capital + df['profit'].cumsum()
    df['peak'] = df['cum_val'].cummax()
    df['drawdown'] = (df['cum_val'] - df['peak']) / df['peak'] * 100
    max_dd = df['drawdown'].min()

    # Scores (Dynamic Logic)
    bad_emotions = ["Fear", "Greed", "Revenge trading", "Fomo"]
    psych_score = (len(df[~df['emotion'].isin(bad_emotions)]) / len(df)) * 100
    disc_score = (len(df[df['rule_compliance'] == "Yes"]) / len(df)) * 100
    
    return {
        "wr": win_rate, "pf": pf, "exp": expectancy, "mdd": max_dd,
        "psych": psych_score, "disc": disc_score, "data": df
    }

metrics = calculate_metrics(df, starting_bal)

# --- 5. TABS INTERFACE ---
tab_stats, tab_add, tab_journal, tab_yearly = st.tabs(["📊 Stats", "➕ Trade", "📜 Journal", "📅 Yearly"])

# --- TAB 1: ANALYTICS ---
with tab_stats:
    if metrics:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Win Rate", f"{metrics['wr']:.1f}%")
        col2.metric("Profit Factor", f"{metrics['pf']:.2f}")
        col3.metric("Expectancy", f"${metrics['exp']:.2f}")
        col4.metric("Max Drawdown", f"{metrics['mdd']:.2f}%")
        
        st.markdown("---")
        st.subheader("🧲 Professional Edge Scores")
        c1, c2 = st.columns(2)
        with c1:
            st.write(f"🧠 **Psychology Score: {metrics['psych']:.1f}%**")
            st.progress(metrics['psych']/100)
            st.caption("Tracks: Fear, Greed, Revenge, and FOMO impact.")
        with c2:
            st.write(f"📈 **Discipline Score: {metrics['disc']:.1f}%**")
            st.progress(metrics['disc']/100)
            st.caption("Tracks: Rule Compliance & Execution consistency.")
            
        fig = px.area(metrics['data'], x='date', y='cum_pct', title="Equity Growth (%)", template="plotly_dark")
        fig.update_traces(line_color='#00d4ff', fillcolor='rgba(0, 212, 255, 0.1)')
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data yet. Go to 'Add Trade' to start your journey.")

# --- TAB 2: ADD TRADE ---
with tab_add:
    st.subheader("🚀 Log New Position")
    with st.form("entry_form", clear_on_submit=True):
        colA, colB, colC = st.columns(3)
        pair = colA.text_input("Symbol (e.g. NAS100)")
        pnl = colB.number_input("P&L ($ Amount)", step=1.0)
        risk = colC.number_input("Risk Used (%)", value=1.0, step=0.1)
        
        emo = st.selectbox("🧠 Emotion during trade", ["Nothing", "Fear", "Greed", "Revenge trading", "Fomo"])
        rule = st.radio("Did you follow your plan?", ["Yes", "No"], horizontal=True)
        
        colD, colE = st.columns(2)
        t_date = colD.date_input("Trade Date", datetime.now())
        setup = colE.selectbox("Setup Type", ["SMC", "Liquidity Sweep", "Breakout", "Retest", "News"])
        
        if st.form_submit_button("SAVE TO DATABASE"):
            c.execute("""INSERT INTO trades (account_id, pair, profit, risk_p, date, setup, emotion, rule_compliance) 
                         VALUES (?,?,?,?,?,?,?,?)""",
                      (acc_id, pair, pnl, risk, str(t_date), setup, emo, rule))
            conn.commit()
            st.success("✅ Trade logged successfully!")
            st.rerun()

# --- TAB 3: JOURNAL & BACKUP ---
with tab_journal:
    if not df.empty:
        # Export Button (CSV Backup)
        csv = df.to_csv(index=False).encode('utf-8')
        st.download_button("📥 Download Journal Backup (CSV)", data=csv, 
                           file_name=f"369_backup_{active_acc_name}_{datetime.now().strftime('%Y%m%d')}.csv")
        
        st.write("### Recent Trades")
        st.dataframe(df[['date', 'pair', 'profit', 'emotion', 'rule_compliance']].sort_values('date', ascending=False), use_container_width=True)
        
        if st.button("🗑️ Clear All Trades (Danger)"):
            if st.checkbox("Confirm Delete?"):
                c.execute(f"DELETE FROM trades WHERE account_id = {acc_id}")
                conn.commit()
                st.rerun()
    else:
        st.info("Your journal is empty.")

# --- TAB 4: YEARLY PERFORMANCE ---
with tab_yearly:
    if metrics:
        df_y = metrics['data'].copy()
        df_y['Month'] = df_y['date'].dt.strftime('%b')
        df_y['Year'] = df_y['date'].dt.year
        
        st.subheader("🗓 Monthly Performance Grid (%)")
        pivot = df_y.pivot_table(index='Year', columns='Month', values='profit_pct', aggfunc='sum').fillna(0)
        # Order months
        months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        existing_months = [m for m in months if m in pivot.columns]
        pivot = pivot[existing_months]
        
        st.table(pivot.style.background_gradient(cmap='RdYlGn', axis=None).format("{:.2f}%"))
    else:
        st.info("Not enough data for yearly analysis.")
