import gspread
from google.oauth2.service_account import Credentials
import os
import glob
from datetime import datetime
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import datetime, timedelta, timezone
import yfinance as yf
from mftool import Mftool

# --- LIVE INDIAN STOCK DATA (NSE/BSE) ---
@st.cache_data(ttl=3600)  # Refreshes every 1 hour
def fetch_stock_data(ticker: str, period: str = "1y"):
    """Fetches daily historical prices for an NSE/BSE ticker (e.g., 'TCS.NS')."""
    df = yf.download(ticker, period=period, interval="1d", multi_level_index=False, progress=False)
    if not df.empty:
        df = df.reset_index()
        latest_price = round(float(df["Close"].iloc[-1]), 2)
        return df, latest_price
    return pd.DataFrame(), None

# --- LIVE INDIAN MUTUAL FUND NAV (AMFI) ---
@st.cache_data(ttl=21600)  # Refreshes every 6 hours (NAV updates once daily)
def fetch_mf_data(scheme_code: str):
    """Fetches the latest NAV and full daily history using an AMFI scheme code."""
    mf = Mftool()
    quote = mf.get_scheme_quote(scheme_code)
    hist_df = mf.get_scheme_historical_nav(scheme_code, as_Dataframe=True)
    if hist_df is not None and not hist_df.empty:
        hist_df = hist_df.reset_index()
        hist_df.rename(columns={"index": "Date", "nav": "NAV"}, inplace=True)
        hist_df["Date"] = pd.to_datetime(hist_df["Date"], format="%d-%m-%Y", errors="coerce")
        hist_df["NAV"] = pd.to_numeric(hist_df["NAV"], errors="coerce")
        hist_df = hist_df.dropna().sort_values("Date")
        return quote, hist_df
    return None, pd.DataFrame()


# --- FOLDERS & VISITOR LOG FILE ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STOCK_FOLDER = os.path.join(BASE_DIR, "stocks")
MF_FOLDER = os.path.join(BASE_DIR, "mfs")
VISITOR_LOG_FILE = os.path.join(BASE_DIR, "visitors.xlsx")

# --- PAGE SETUP ---
st.set_page_config(
    page_title="Stock and MF investment guider",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="auto",
)

# --- CUSTOM STYLING ---
st.markdown(
    """
    <style>
        .hero-box {
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
            padding: 24px 30px;
            border-radius: 14px;
            color: white;
            margin-bottom: 20px;
            box-shadow: 0 4px 14px rgba(0, 0, 0, 0.12);
        }
        .hero-box h1 {
            margin: 0;
            font-size: 2.1rem;
            color: #ffffff;
        }
        .hero-box p {
            margin: 8px 0 0 0;
            font-size: 1rem;
            color: #dbeafe;
        }
        .author-badge {
            display: inline-block;
            margin-top: 12px;
            padding: 4px 12px;
            background-color: rgba(255, 255, 255, 0.16);
            border: 1px solid rgba(255, 255, 255, 0.3);
            border-radius: 20px;
            font-size: 0.88rem;
            font-weight: 600;
            color: #f8fafc;
        }
        .footer {
            text-align: center;
            color: #64748b;
            font-size: 0.9rem;
            padding: 18px 0 8px 0;
            border-top: 1px solid #e2e8f0;
            margin-top: 32px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- HEADER BANNER ---
st.markdown(
    """
    <div class="hero-box">
        <h1>📈 Stock and MF investment guider</h1>
        <p>Analyze historical Indian NSE stocks & AMFI mutual funds with risk-adjusted ranking and smart budget allocation.</p>
        <div class="author-badge">CREATED AND DESIGNED BY: T R Balachandran</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- VISITOR LOG HELPER (NO DUPLICATES + AUTO-WIDTH EXCEL + STRING & LOCK FIX) ---
def save_visitor(name: str, occupation: str, email: str, contact: str):
    """Saves visitor details to Google Sheets without duplicates."""
    try:
        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_info(
            st.secrets["gcp_service_account"], scopes=scopes
        )
        client = gspread.authorize(creds)
        sheet = client.open_by_key(st.secrets["sheet_id"]).sheet1

        ist = timezone(timedelta(hours=5, minutes=30))
        now_str = datetime.now(ist).strftime("%Y-%m-%d %H:%M:%S")
        clean_name = name.strip()
        clean_email = email.strip()
        clean_contact = contact.strip()

        records = sheet.get_all_values()
        found_row = None
        for i, row in enumerate(records[1:], start=2):
            existing_name = row[2].strip().lower() if len(row) > 2 else ""
            existing_email = row[4].strip().lower() if len(row) > 4 else ""
            if existing_email == clean_email.lower() or existing_name == clean_name.lower():
                found_row = i
                break

        if found_row:
            sheet.update(
                f"B{found_row}:F{found_row}",
                [[now_str, clean_name, occupation.strip(), clean_email, clean_contact]],
            )
        else:
            sno = max(1, len(records))
            sheet.append_row([sno, now_str, clean_name, occupation.strip(), clean_email, clean_contact])
        return True
    except Exception as e:
        st.error(f"Could not save to Google Sheets ({type(e).__name__}): {repr(e)}")
        return False
# --- FOOTER HELPER ---
def show_footer():
    st.markdown(
        """
        <div class="footer">
            <strong>Stock and MF investment guider</strong> • Done by <strong>T R Balachandran</strong><br>
            <small>For any issue, problem, or advice, contact: <a href="mailto:trbalachandran06@gmail.com">trbalachandran06@gmail.com</a></small>
        </div>
        """,
        unsafe_allow_html=True,
    )

# --- SESSION STATE DEFAULTS ---
defaults = {
    "logged_in": False,
    "visitor_name": "",
    "analyzed": False,
    "asset_choice": "Both",
    "budget": 10000,
    "min_trust": 70,
    "stock_share": 50,
    "stock_mode": "Mixed (Diversified)",
    "stock_count": 5,
    "mf_mode": "Mixed (Diversified)",
    "mf_count": 5,
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val

# =====================================================================
# STEP 1: VISITOR LOGIN GATE
# =====================================================================
if not st.session_state["logged_in"]:
    col_left, col_mid, col_right = st.columns([1, 1.4, 1])
    with col_mid:
        st.subheader("🔐 Visitor Login")
        st.write("Please enter your details below to access the investment guider.")

        with st.form("visitor_login_form", clear_on_submit=False):
            v_name = st.text_input("Full Name *", placeholder="e.g., Arjun Kumar")
            v_occupation = st.text_input("Occupation *", placeholder="e.g., Student, Engineer, Business")
            v_email = st.text_input("Email Address *", placeholder="e.g., arjun@example.com")
            v_contact = st.text_input("Contact Number *", placeholder="e.g., 9876543210")
            submitted = st.form_submit_button("Enter Dashboard", type="primary", use_container_width=True)

        if submitted:
            if not all([v_name.strip(), v_occupation.strip(), v_email.strip(), v_contact.strip()]):
                st.error("Please fill in all four fields before continuing.")
            elif "@" not in v_email or "." not in v_email:
                st.error("Please enter a valid email address.")
            elif not v_contact.strip().replace("+", "").replace("-", "").replace(" ", "").isdigit():
                st.error("Please enter a valid contact number.")
            else:
                if save_visitor(v_name, v_occupation, v_email, v_contact):
                    st.session_state["logged_in"] = True
                    st.session_state["visitor_name"] = v_name.strip()
                    st.rerun()
    show_footer()
    st.stop()

# =====================================================================
# LOAD STOCK & MUTUAL FUND DATA
# =====================================================================
@st.cache_data
def load_folder(folder: str, asset_type: str):
    if not os.path.exists(folder):
        return []

    results = []
    for filepath in glob.glob(os.path.join(folder, "*.csv")):
        try:
            df = pd.read_csv(filepath)
        except Exception:
            continue

        cols = {str(c).lower().strip(): c for c in df.columns}
        date_col = cols.get("date")
        price_col = cols.get("close") if asset_type == "Stock" else cols.get("nav")

        if not date_col or not price_col:
            continue

        clean = df[[date_col, price_col]].copy()
        clean[date_col] = pd.to_datetime(clean[date_col], errors="coerce")
        clean[price_col] = pd.to_numeric(clean[price_col], errors="coerce")
        clean = clean.dropna().sort_values(date_col).drop_duplicates(subset=[date_col], keep="last")

        if len(clean) < 252:
            continue

        prices = clean[price_col]
        daily_ret = prices.pct_change().dropna()
        years = max((clean[date_col].iloc[-1] - clean[date_col].iloc[0]).days / 365.25, 1.0)
        cagr = ((prices.iloc[-1] / prices.iloc[0]) ** (1 / years)) - 1
        volatility = daily_ret.std() * np.sqrt(252)
        max_drawdown = ((prices / prices.cummax()) - 1).min()

        rolling_1y = prices.pct_change(periods=252).dropna()
        trust_pct = (rolling_1y > 0).mean() * 100 if len(rolling_1y) > 0 else 50.0

        name = os.path.splitext(os.path.basename(filepath))[0].replace("_", " ")
        results.append({
            "Name": name,
            "Type": asset_type,
            "Years of Data": round(years, 1),
            "Latest Price/NAV (₹)": round(float(prices.iloc[-1]), 2),
            "Annualized Return (%)": round(cagr * 100, 2),
            "Trust % (Positive 1Y History)": round(trust_pct, 1),
            "Volatility (%)": round(volatility * 100, 2),
            "Worst Past Drop (%)": round(max_drawdown * 100, 2),
        })
    return results

def pick_assets(df: pd.DataFrame, budget: float, mode: str, min_trust: int, max_picks: int):
    if df.empty or budget <= 0:
        return pd.DataFrame()

    qualified = df[df["Trust % (Positive 1Y History)"] >= min_trust]
    pool = qualified if not qualified.empty else df

    sorted_df = pool.sort_values(
        by=["Trust % (Positive 1Y History)", "Annualized Return (%)"],
        ascending=[False, False],
    )

    count = 1 if mode == "Single Company / Fund" else min(max_picks, len(sorted_df))
    picks = sorted_df.head(count).copy()
    picks["Suggested Invest (₹)"] = round(budget / len(picks), 2)
    return picks

records = load_folder(STOCK_FOLDER, "Stock") + load_folder(MF_FOLDER, "Mutual Fund")

if not records:
    st.error("No valid CSVs found. Make sure 'stocks/' and 'mfs/' exist inside F:\\STOCK PREDICTION\\SAMPLE\\.")
    raise SystemExit(0)

all_df = pd.DataFrame(records)
stocks_df = all_df[all_df["Type"] == "Stock"]
mfs_df = all_df[all_df["Type"] == "Mutual Fund"]

# =====================================================================
# STEP 2: SELECTIONS FIRST (Main Screen — Before Clicking Analyse)
# =====================================================================
if not st.session_state["analyzed"]:
    st.subheader(f"Welcome, {st.session_state['visitor_name']}! Please fill in your investment details:")

    col1, col2 = st.columns(2)
    with col1:
        asset_choice = st.radio(
            "1. What would you like to invest in?",
            ["Both", "Stocks", "Mutual Funds"],
            index=["Both", "Stocks", "Mutual Funds"].index(st.session_state["asset_choice"]),
        )
        budget = st.number_input(
            "2. Your total budget (₹):",
            min_value=500,
            value=int(st.session_state["budget"]),
            step=500,
        )
    with col2:
        min_trust = st.slider(
            "3. Minimum Historical Trust (%):",
            50, 95, int(st.session_state["min_trust"]),
        )
        stock_share = st.session_state["stock_share"]
        if asset_choice == "Both":
            stock_share = st.slider(
                "4. Budget split — Stocks (%):",
                10, 90, int(st.session_state["stock_share"]), step=5,
            )
            st.caption(
                f"Stocks: **₹{budget * stock_share / 100:,.0f}** ({stock_share}%) • "
                f"Mutual Funds: **₹{budget * (100 - stock_share) / 100:,.0f}** ({100 - stock_share}%)"
            )

    st.markdown("### Investment Style")
    s_col, m_col = st.columns(2)

    stock_mode = st.session_state["stock_mode"]
    stock_count = st.session_state["stock_count"]
    mf_mode = st.session_state["mf_mode"]
    mf_count = st.session_state["mf_count"]

    if asset_choice in ["Both", "Stocks"] and not stocks_df.empty:
        with s_col:
            st.markdown("**Stocks**")
            stock_mode = st.radio(
                "Stock investment style:",
                ["Mixed (Diversified)", "Single Company / Fund"],
                index=["Mixed (Diversified)", "Single Company / Fund"].index(stock_mode),
                key="setup_stock_mode",
            )
            if stock_mode == "Mixed (Diversified)":
                max_s = max(2, min(15, len(stocks_df)))
                stock_count = st.slider("Number of stocks:", 2, max_s, min(stock_count, max_s))

    if asset_choice in ["Both", "Mutual Funds"] and not mfs_df.empty:
        with m_col:
            st.markdown("**Mutual Funds**")
            mf_mode = st.radio(
                "Mutual Fund investment style:",
                ["Mixed (Diversified)", "Single Company / Fund"],
                index=["Mixed (Diversified)", "Single Company / Fund"].index(mf_mode),
                key="setup_mf_mode",
            )
            if mf_mode == "Mixed (Diversified)":
                max_m = max(2, min(15, len(mfs_df)))
                mf_count = st.slider("Number of mutual funds:", 2, max_m, min(mf_count, max_m))

    st.write("")
    if st.button("🔍 Analyse", type="primary", use_container_width=True):
        st.session_state["asset_choice"] = asset_choice
        st.session_state["budget"] = budget
        st.session_state["min_trust"] = min_trust
        st.session_state["stock_share"] = stock_share
        st.session_state["stock_mode"] = stock_mode
        st.session_state["stock_count"] = stock_count
        st.session_state["mf_mode"] = mf_mode
        st.session_state["mf_count"] = mf_count
        st.session_state["analyzed"] = True
        st.rerun()

    show_footer()
    st.stop()

# =====================================================================
# STEP 3: RESULTS VIEW (After Clicking Analyse — Controls Move to Left)
# =====================================================================
with st.sidebar:
    st.success(f"Welcome, **{st.session_state['visitor_name']}**!")
    col_b1, col_b2 = st.columns(2)
    with col_b1:
        if st.button("← Back", use_container_width=True):
            st.session_state["analyzed"] = False
            st.rerun()
    with col_b2:
        if st.button("Log out", use_container_width=True):
            st.session_state["logged_in"] = False
            st.session_state["visitor_name"] = ""
            st.session_state["analyzed"] = False
            st.rerun()

    st.divider()
    st.header("⚙️ Plan Settings")
    asset_choice = st.radio(
        "1. Investment type:",
        ["Both", "Stocks", "Mutual Funds"],
        index=["Both", "Stocks", "Mutual Funds"].index(st.session_state["asset_choice"]),
    )
    budget = st.number_input(
        "2. Total budget (₹):",
        min_value=500,
        value=int(st.session_state["budget"]),
        step=500,
    )
    min_trust = st.slider(
        "3. Minimum Historical Trust (%):",
        50, 95, int(st.session_state["min_trust"]),
    )

    stock_share = st.session_state["stock_share"]
    if asset_choice == "Both":
        stock_share = st.slider(
            "4. Budget split — Stocks (%):",
            10, 90, int(st.session_state["stock_share"]), step=5,
        )
        st.caption(
            f"Stocks: **₹{budget * stock_share / 100:,.0f}** ({stock_share}%)  \n"
            f"Mutual Funds: **₹{budget * (100 - stock_share) / 100:,.0f}** ({100 - stock_share}%)"
        )

    st.divider()
    st.subheader("Investment Style")

    stock_mode = st.session_state["stock_mode"]
    stock_count = st.session_state["stock_count"]
    mf_mode = st.session_state["mf_mode"]
    mf_count = st.session_state["mf_count"]

    if asset_choice in ["Both", "Stocks"] and not stocks_df.empty:
        stock_mode = st.radio(
            "Stocks style:",
            ["Mixed (Diversified)", "Single Company / Fund"],
            index=["Mixed (Diversified)", "Single Company / Fund"].index(stock_mode),
            key="side_stock_mode",
        )
        if stock_mode == "Mixed (Diversified)":
            max_s = max(2, min(15, len(stocks_df)))
            stock_count = st.slider("Number of stocks:", 2, max_s, min(stock_count, max_s))

    if asset_choice in ["Both", "Mutual Funds"] and not mfs_df.empty:
        mf_mode = st.radio(
            "Mutual Funds style:",
            ["Mixed (Diversified)", "Single Company / Fund"],
            index=["Mixed (Diversified)", "Single Company / Fund"].index(mf_mode),
            key="side_mf_mode",
        )
        if mf_mode == "Mixed (Diversified)":
            max_m = max(2, min(15, len(mfs_df)))
            mf_count = st.slider("Number of mutual funds:", 2, max_m, min(mf_count, max_m))

    st.session_state["asset_choice"] = asset_choice
    st.session_state["budget"] = budget
    st.session_state["min_trust"] = min_trust
    st.session_state["stock_share"] = stock_share
    st.session_state["stock_mode"] = stock_mode
    st.session_state["stock_count"] = stock_count
    st.session_state["mf_mode"] = mf_mode
    st.session_state["mf_count"] = mf_count

    st.divider()
    st.caption(f"Database loaded: **{len(stocks_df)}** stocks • **{len(mfs_df)}** mutual funds")

# --- BUILD FINAL PLAN ---
parts = []
if asset_choice == "Stocks":
    parts.append(pick_assets(stocks_df, budget, stock_mode, min_trust, stock_count))
elif asset_choice == "Mutual Funds":
    parts.append(pick_assets(mfs_df, budget, mf_mode, min_trust, mf_count))
else:
    stock_budget = budget * (stock_share / 100)
    mf_budget = budget - stock_budget
    parts.append(pick_assets(stocks_df, stock_budget, stock_mode, min_trust, stock_count))
    parts.append(pick_assets(mfs_df, mf_budget, mf_mode, min_trust, mf_count))

ranked = pd.concat([p for p in parts if not p.empty], ignore_index=True)

# --- TOP KPI METRIC CARDS ---
avg_return = ranked["Annualized Return (%)"].mean() if not ranked.empty else 0.0
avg_trust = ranked["Trust % (Positive 1Y History)"].mean() if not ranked.empty else 0.0

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Budget", f"₹{budget:,.0f}")
k2.metric("Selected Picks", f"{len(ranked)}")
k3.metric("Avg Annualized Return", f"{avg_return:.1f}%")
k4.metric("Avg Historical Trust", f"{avg_trust:.1f}%")

st.write("")

# --- MAIN TABS ---
tab_plan, tab_charts, tab_explorer = st.tabs(
    ["📋 Suggested Plan", "📊 Visual Charts", "🔍 Explore All Data"]
)

with tab_plan:
    st.subheader(f"Recommended Allocation ({len(ranked)} Pick{'s' if len(ranked) != 1 else ''})")
    st.dataframe(
        ranked[[
            "Name", "Type", "Latest Price/NAV (₹)", "Annualized Return (%)",
            "Trust % (Positive 1Y History)", "Worst Past Drop (%)",
            "Years of Data", "Suggested Invest (₹)"
        ]],
        use_container_width=True,
        hide_index=True,
    )
    st.info(
        "Historical Trust % measures how often past rolling 1-year periods finished positive. "
        "Past performance is helpful for comparison, though future returns can be higher or lower."
    )

with tab_charts:
    c1, c2 = st.columns(2)
    with c1:
        fig_bar = px.bar(
            ranked,
            x="Name",
            y=["Annualized Return (%)", "Trust % (Positive 1Y History)"],
            barmode="group",
            title="Annualized Return (%) vs Historical Trust (%)",
        )
        fig_bar.update_layout(legend_title_text="Metric")
        st.plotly_chart(fig_bar, use_container_width=True)

    with c2:
        fig_pie = px.pie(
            ranked,
            names="Name",
            values="Suggested Invest (₹)",
            title=f"Budget Split for ₹{budget:,.0f}",
            hole=0.42,
        )
        st.plotly_chart(fig_pie, use_container_width=True)

with tab_explorer:
    st.subheader("Full Dataset Overview")
    filter_type = st.selectbox("Filter by type:", ["All", "Stock", "Mutual Fund"])
    view_df = all_df if filter_type == "All" else all_df[all_df["Type"] == filter_type]
    st.dataframe(
        view_df.sort_values(by=["Trust % (Positive 1Y History)", "Annualized Return (%)"], ascending=[False, False]),
        use_container_width=True,
        hide_index=True,
    )
    

show_footer()
