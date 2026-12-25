import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime, timedelta, timezone
import yfinance as yf
from mftool import Mftool

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="Stock & Mutual Fund Guider",
    page_icon="📈",
    layout="wide",
)

# --- SESSION STATE ---
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False
if "visitor_name" not in st.session_state:
    st.session_state["visitor_name"] = ""
if "analyzed" not in st.session_state:
    st.session_state["analyzed"] = False
if "top_stocks" not in st.session_state:
    st.session_state["top_stocks"] = []
if "top_mfs" not in st.session_state:
    st.session_state["top_mfs"] = []
if "display_mode" not in st.session_state:
    st.session_state["display_mode"] = "Individual"
if "budget" not in st.session_state:
    st.session_state["budget"] = 10000.0
if "view_slide" not in st.session_state:
    st.session_state["view_slide"] = "Top Recommendations"

# --- WATCHLISTS WITH TRUST / RISK LEVELS & TRUST % ---
STOCKS_CATALOG = [
    # High Trust (Bluechip / Low Volatility)
    {"Symbol": "TCS", "Name": "Tata Consultancy Services", "Trust": "High", "Trust %": 94},
    {"Symbol": "HDFCBANK", "Name": "HDFC Bank", "Trust": "High", "Trust %": 93},
    {"Symbol": "RELIANCE", "Name": "Reliance Industries", "Trust": "High", "Trust %": 92},
    {"Symbol": "INFY", "Name": "Infosys", "Trust": "High", "Trust %": 91},
    {"Symbol": "HINDUNILVR", "Name": "Hindustan Unilever", "Trust": "High", "Trust %": 90},
    {"Symbol": "ITC", "Name": "ITC Limited", "Trust": "High", "Trust %": 89},
    {"Symbol": "ICICIBANK", "Name": "ICICI Bank", "Trust": "High", "Trust %": 90},
    {"Symbol": "SBIN", "Name": "State Bank of India", "Trust": "High", "Trust %": 88},
    {"Symbol": "LT", "Name": "Larsen & Toubro", "Trust": "High", "Trust %": 89},
    {"Symbol": "NESTLEIND", "Name": "Nestle India", "Trust": "High", "Trust %": 91},
    # Medium Trust (Growth / Moderate Volatility)
    {"Symbol": "BHARTIARTL", "Name": "Bharti Airtel", "Trust": "Medium", "Trust %": 82},
    {"Symbol": "AXISBANK", "Name": "Axis Bank", "Trust": "Medium", "Trust %": 80},
    {"Symbol": "KOTAKBANK", "Name": "Kotak Mahindra Bank", "Trust": "Medium", "Trust %": 81},
    {"Symbol": "MARUTI", "Name": "Maruti Suzuki", "Trust": "Medium", "Trust %": 83},
    {"Symbol": "SUNPHARMA", "Name": "Sun Pharma", "Trust": "Medium", "Trust %": 84},
    {"Symbol": "ASIANPAINT", "Name": "Asian Paints", "Trust": "Medium", "Trust %": 79},
    {"Symbol": "HCLTECH", "Name": "HCL Technologies", "Trust": "Medium", "Trust %": 82},
    {"Symbol": "TITAN", "Name": "Titan Company", "Trust": "Medium", "Trust %": 80},
    {"Symbol": "M&M", "Name": "Mahindra & Mahindra", "Trust": "Medium", "Trust %": 81},
    {"Symbol": "BAJFINANCE", "Name": "Bajaj Finance", "Trust": "Medium", "Trust %": 78},
    # Aggressive (Higher Volatility & Risk)
    {"Symbol": "ADANIENT", "Name": "Adani Enterprises", "Trust": "Aggressive", "Trust %": 62},
    {"Symbol": "ADANIPORTS", "Name": "Adani Ports", "Trust": "Aggressive", "Trust %": 68},
    {"Symbol": "TATAMOTORS", "Name": "Tata Motors", "Trust": "Aggressive", "Trust %": 70},
    {"Symbol": "TATASTEEL", "Name": "Tata Steel", "Trust": "Aggressive", "Trust %": 67},
    {"Symbol": "JSWSTEEL", "Name": "JSW Steel", "Trust": "Aggressive", "Trust %": 69},
    {"Symbol": "TRENT", "Name": "Trent Limited", "Trust": "Aggressive", "Trust %": 66},
    {"Symbol": "BEL", "Name": "Bharat Electronics", "Trust": "Aggressive", "Trust %": 72},
    {"Symbol": "SHRIRAMFIN", "Name": "Shriram Finance", "Trust": "Aggressive", "Trust %": 68},
    {"Symbol": "HINDALCO", "Name": "Hindalco Industries", "Trust": "Aggressive", "Trust %": 65},
    {"Symbol": "INDUSINDBK", "Name": "IndusInd Bank", "Trust": "Aggressive", "Trust %": 64},
]

MFS_CATALOG = [
    # High Trust (Index & Large Cap)
    {"Name": "UTI Nifty 50 Index", "Code": "120716", "Trust": "High", "Trust %": 95},
    {"Name": "HDFC Index Nifty 50", "Code": "119063", "Trust": "High", "Trust %": 95},
    {"Name": "ICICI Prudential Bluechip", "Code": "120586", "Trust": "High", "Trust %": 92},
    {"Name": "SBI Bluechip", "Code": "119598", "Trust": "High", "Trust %": 91},
    {"Name": "Mirae Asset Large Cap", "Code": "118825", "Trust": "High", "Trust %": 90},
    {"Name": "Nippon India Large Cap", "Code": "118632", "Trust": "High", "Trust %": 89},
    {"Name": "HDFC Balanced Advantage", "Code": "118968", "Trust": "High", "Trust %": 90},
    # Medium Trust (Flexi Cap, Mid Cap & ELSS)
    {"Name": "Parag Parikh Flexi Cap", "Code": "122639", "Trust": "Medium", "Trust %": 85},
    {"Name": "HDFC Flexi Cap", "Code": "118955", "Trust": "Medium", "Trust %": 83},
    {"Name": "Kotak Flexi Cap", "Code": "120166", "Trust": "Medium", "Trust %": 82},
    {"Name": "HDFC Mid Cap Opportunities", "Code": "118989", "Trust": "Medium", "Trust %": 81},
    {"Name": "Kotak Emerging Equity", "Code": "119775", "Trust": "Medium", "Trust %": 80},
    {"Name": "Axis Midcap", "Code": "120505", "Trust": "Medium", "Trust %": 79},
    {"Name": "SBI Magnum Midcap", "Code": "119716", "Trust": "Medium", "Trust %": 78},
    {"Name": "Mirae Asset ELSS Tax Saver", "Code": "135781", "Trust": "Medium", "Trust %": 82},
    # Aggressive (Small Cap & Quant)
    {"Name": "Quant Active", "Code": "120823", "Trust": "Aggressive", "Trust %": 66},
    {"Name": "Nippon India Small Cap", "Code": "118778", "Trust": "Aggressive", "Trust %": 71},
    {"Name": "SBI Small Cap", "Code": "125497", "Trust": "Aggressive", "Trust %": 70},
    {"Name": "HDFC Small Cap", "Code": "130503", "Trust": "Aggressive", "Trust %": 69},
    {"Name": "Quant Small Cap", "Code": "120828", "Trust": "Aggressive", "Trust %": 64},
]


# --- SAFE TRUST % FORMATTER ---
def format_trust(item: dict) -> tuple[str, int]:
    """Safely extracts Trust % even if missing from older session state."""
    val = item.get("Trust %")
    if isinstance(val, (int, float)):
        return f"{val}%", int(val)
    return "N/A", 0


# --- GOOGLE SHEETS VISITOR LOGGER (IST, 12-HOUR AM/PM) ---
def save_visitor(name: str, occupation: str, email: str, contact: str) -> bool:
    """Saves visitor details to Google Sheets without duplicates, using IST 12-hour format."""
    try:
        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_info(
            st.secrets["gcp_service_account"], scopes=scopes
        )
        client = gspread.authorize(creds)
        sheet = client.open_by_key(st.secrets["sheet_id"]).sheet1

        ist = timezone(timedelta(hours=5, minutes=30))
        now_str = datetime.now(ist).strftime("%Y-%m-%d %I:%M:%S %p")

        clean_name = name.strip()
        clean_occ = occupation.strip()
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
                [[now_str, clean_name, clean_occ, clean_email, clean_contact]],
            )
        else:
            sno = max(1, len(records))
            sheet.append_row([sno, now_str, clean_name, clean_occ, clean_email, clean_contact])
        return True
    except Exception as e:
        st.error(f"Could not save to Google Sheets ({type(e).__name__}): {repr(e)}")
        return False


# --- FRONT PAGE & GLOBAL FOOTER ---
def show_footer():
    st.markdown("---")
    st.markdown(
        """
        <div style="text-align: center; color: #6c757d; font-size: 0.9rem; padding: 8px 0;">
            <b>Created and Designed by: T R Balachandran</b><br>
            <b>For any issues or feedback:</b> <a href="mailto:trbalachandran06@gmail.com">trbalachandran06@gmail.com</a>
        </div>
        """,
        unsafe_allow_html=True,
    )


# --- LIVE STOCK DATA (LAST 1 WEEK) ---
@st.cache_data(ttl=1800)  # Refreshes every 30 mins
def fetch_stock_week(ticker: str):
    """Fetches recent daily prices (last ~1 week of trading days) for an NSE ticker."""
    df = yf.download(
        ticker,
        period="1mo",
        interval="1d",
        multi_level_index=False,
        progress=False,
    )
    if df is not None and not df.empty:
        df = df.reset_index()
        df["Date"] = pd.to_datetime(df["Date"])
        df = df.sort_values("Date")
        week_df = df.tail(7).copy()
        latest_price = round(float(week_df["Close"].iloc[-1]), 2)
        prev_price = round(float(week_df["Close"].iloc[-2]), 2) if len(week_df) > 1 else latest_price
        week_start = round(float(week_df["Close"].iloc[0]), 2)
        return week_df, latest_price, prev_price, week_start
    return pd.DataFrame(), None, None, None


# --- LIVE MUTUAL FUND DATA (LAST 1 WEEK) ---
@st.cache_data(ttl=21600)  # Refreshes every 6 hours
def fetch_mf_week(scheme_code: str):
    """Fetches the latest NAV and last ~1 week of daily NAV history."""
    mf = Mftool()
    quote = mf.get_scheme_quote(scheme_code)
    hist_df = mf.get_scheme_historical_nav(scheme_code, as_Dataframe=True)
    if hist_df is not None and not hist_df.empty:
        hist_df = hist_df.reset_index()
        if "date" in hist_df.columns:
            hist_df.rename(columns={"date": "Date", "nav": "NAV"}, inplace=True)
        elif "index" in hist_df.columns:
            hist_df.rename(columns={"index": "Date", "nav": "NAV"}, inplace=True)
        hist_df["Date"] = pd.to_datetime(hist_df["Date"], format="%d-%m-%Y", errors="coerce")
        hist_df["NAV"] = pd.to_numeric(hist_df["NAV"], errors="coerce")
        hist_df = hist_df.dropna(subset=["Date", "NAV"]).sort_values("Date")
        week_df = hist_df.tail(7).copy()
        latest_nav = round(float(week_df["NAV"].iloc[-1]), 4)
        prev_nav = round(float(week_df["NAV"].iloc[-2]), 4) if len(week_df) > 1 else latest_nav
        week_start = round(float(week_df["NAV"].iloc[0]), 4)
        return quote, week_df, latest_nav, prev_nav, week_start
    return None, pd.DataFrame(), None, None, None


# --- FILTER & RANK HELPERS ---
def filter_by_trust(catalog: list, trust_level: str, count: int) -> list:
    if trust_level == "High (Safe / Bluechip)":
        tier = "High"
    elif trust_level == "Medium (Balanced Growth)":
        tier = "Medium"
    else:
        tier = "Aggressive"

    primary = [item for item in catalog if item.get("Trust") == tier]
    others = [item for item in catalog if item.get("Trust") != tier]
    combined = primary + others
    return combined[:count]


# =========================================================
# STEP 1: FRONT PAGE & VISITOR LOGIN GATE
# =========================================================
if not st.session_state["logged_in"]:
    st.markdown(
        """
        <div style="text-align: center; padding: 12px 0;">
            <h1>📈 Stock &amp; Mutual Fund Guider</h1>
            <p style="font-size: 1.05rem; color: #555;">
                Your smart guide to Indian NSE Stocks &amp; AMFI Mutual Funds with live prices, trust scoring, and budget splitting.
            </p>
            <div style="display: inline-block; background-color: #fff3cd; color: #664d03; padding: 8px 18px; border-radius: 8px; border: 1px solid #ffecb5; font-size: 1rem; margin: 6px 0;">
                <b>⭐ Created and Designed by T R Balachandran</b>
            </div>
            <p style="font-size: 0.95rem; margin-top: 8px;">
                <b>For any issues or feedback:</b> <a href="mailto:trbalachandran06@gmail.com">trbalachandran06@gmail.com</a>
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("---")
    st.write("Please enter your details below to access the live advisor dashboard.")

    with st.form("visitor_login_form"):
        v_name = st.text_input("Full Name")
        v_occupation = st.text_input("Occupation (e.g., Student, Investor, Working Professional)")
        v_email = st.text_input("Email Address")
        v_contact = st.text_input("Contact Number")
        submitted = st.form_submit_button("Enter Dashboard", type="primary")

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


# =========================================================
# SIDEBAR (USER STATUS & NAVIGATION FLOW)
# =========================================================
with st.sidebar:
    st.success(f"Welcome, **{st.session_state['visitor_name']}**!")
    st.markdown("---")
    st.write("**Navigation Flow**")
    if st.button("1️⃣ Selection & Top Companies", use_container_width=True):
        st.session_state["view_slide"] = "Top Recommendations"
        st.rerun()
    if st.button(
        "2️⃣ Live Price & 1-Week Graph",
        use_container_width=True,
        disabled=not st.session_state["analyzed"],
    ):
        st.session_state["view_slide"] = "Price & 1-Week Graph"
        st.rerun()
    st.markdown("---")
    if st.button("Log out", use_container_width=True):
        st.session_state["logged_in"] = False
        st.session_state["visitor_name"] = ""
        st.session_state["analyzed"] = False
        st.session_state["top_stocks"] = []
        st.session_state["top_mfs"] = []
        st.rerun()


# =========================================================
# STEP 2: USER CHOICES & ANALYSE BUTTON (SLIDE 1)
# =========================================================
st.title("📊 Stock & Mutual Fund Guider")

if st.session_state["view_slide"] == "Top Recommendations":
    st.subheader("Step 1: Choose Your Investment Preferences")

    col1, col2, col3 = st.columns(3)
    with col1:
        choice = st.radio(
            "What would you like to invest in?",
            ["Stocks", "Mutual Funds", "Both"],
            horizontal=True,
        )
    with col2:
        num_companies = st.slider(
            "Number of Top Companies / Funds",
            min_value=1,
            max_value=10,
            value=5,
        )
    with col3:
        trust_level = st.selectbox(
            "Trust / Risk Level",
            [
                "High (Safe / Bluechip)",
                "Medium (Balanced Growth)",
                "Aggressive (High Risk / Reward)",
            ],
        )

    display_col, budget_col = st.columns(2)
    with display_col:
        display_mode = st.radio(
            "How would you like the top list displayed?",
            ["Individual", "Mixed"],
            horizontal=True,
            help="Individual shows separate tables for Stocks and Mutual Funds. Mixed combines them and splits your budget.",
        )
    with budget_col:
        if display_mode == "Mixed":
            budget = st.number_input(
                "Enter Your Total Investment Budget (₹)",
                min_value=100.0,
                value=float(st.session_state["budget"]),
                step=500.0,
                help="Splits this budget across your mixed list weighted by Trust %.",
            )
        else:
            budget = st.session_state["budget"]

    if st.button("🔍 Analyse", type="primary", use_container_width=True):
        st.session_state["analyzed"] = True
        st.session_state["display_mode"] = display_mode
        st.session_state["budget"] = budget
        if choice in ("Stocks", "Both"):
            st.session_state["top_stocks"] = filter_by_trust(STOCKS_CATALOG, trust_level, num_companies)
        else:
            st.session_state["top_stocks"] = []

        if choice in ("Mutual Funds", "Both"):
            st.session_state["top_mfs"] = filter_by_trust(MFS_CATALOG, trust_level, num_companies)
        else:
            st.session_state["top_mfs"] = []

    # --- DISPLAY TOP LISTED COMPANIES / FUNDS ---
    if st.session_state["analyzed"]:
        st.markdown("---")
        st.subheader("🏆 Top Listed Recommendations Based on Your Choices")

        enriched_stocks = []
        enriched_mfs = []

        with st.spinner("Fetching live current day prices and returns..."):
            for item in st.session_state["top_stocks"]:
                sym = item["Symbol"]
                trust_str, trust_num = format_trust(item)
                week_df, latest, prev, week_start = fetch_stock_week(f"{sym}.NS")
                if latest is not None and prev:
                    day_ret = round(((latest - prev) / prev) * 100, 2)
                    price_display = f"₹{latest:,.2f}"
                    ret_display = f"{day_ret:+.2f}%"
                else:
                    price_display = "N/A"
                    ret_display = "N/A"

                enriched_stocks.append({
                    "Type": "Stock (NSE)",
                    "Code / Symbol": sym,
                    "Company / Fund Name": item.get("Name", sym),
                    "Trust Level": item.get("Trust", "N/A"),
                    "Trust %": trust_str,
                    "Current Day Price": price_display,
                    "Returns (%)": ret_display,
                    "_sort_trust": trust_num,
                })

            for item in st.session_state["top_mfs"]:
                code = item["Code"]
                trust_str, trust_num = format_trust(item)
                quote, week_df, latest, prev, week_start = fetch_mf_week(code)
                if latest is not None and prev:
                    day_ret = round(((latest - prev) / prev) * 100, 2)
                    price_display = f"₹{latest:,.4f}"
                    ret_display = f"{day_ret:+.2f}%"
                else:
                    price_display = "N/A"
                    ret_display = "N/A"

                enriched_mfs.append({
                    "Type": "Mutual Fund",
                    "Code / Symbol": code,
                    "Company / Fund Name": item.get("Name", code),
                    "Trust Level": item.get("Trust", "N/A"),
                    "Trust %": trust_str,
                    "Current Day Price": price_display,
                    "Returns (%)": ret_display,
                    "_sort_trust": trust_num,
                })

        if st.session_state["display_mode"] == "Mixed" and (enriched_stocks or enriched_mfs):
            st.markdown("#### Combined Top List (Mixed) with Budget Split")
            mixed_df = pd.DataFrame(enriched_stocks + enriched_mfs)
            mixed_df = mixed_df.sort_values("_sort_trust", ascending=False).reset_index(drop=True)

            total_trust = mixed_df["_sort_trust"].sum()
            total_budget = float(st.session_state["budget"])
            if total_trust > 0:
                weights = mixed_df["_sort_trust"] / total_trust
            else:
                weights = 1.0 / len(mixed_df)

            mixed_df["Allocation (%)"] = (weights * 100).round(2).map(lambda x: f"{x:.2f}%")
            mixed_df["Suggested Investment (₹)"] = (weights * total_budget).round(2).map(lambda x: f"₹{x:,.2f}")

            mixed_df = mixed_df.drop(columns=["_sort_trust"])
            mixed_df.index = mixed_df.index + 1
            mixed_df.index.name = "Rank"

            st.caption(
                f"Total Budget: **₹{total_budget:,.2f}** — Split proportionally by **Trust %** "
                "to allocate more toward higher-trust picks while diversifying across your list."
            )
            st.dataframe(mixed_df, use_container_width=True)
        else:
            if enriched_stocks:
                st.markdown("#### Recommended Stocks (NSE)")
                stocks_df = pd.DataFrame(enriched_stocks).drop(columns=["_sort_trust"]).reset_index(drop=True)
                stocks_df.index = stocks_df.index + 1
                stocks_df.index.name = "Rank"
                st.dataframe(stocks_df, use_container_width=True)

            if enriched_mfs:
                st.markdown("#### Recommended Mutual Funds (AMFI Direct Growth)")
                mfs_df = pd.DataFrame(enriched_mfs).drop(columns=["_sort_trust"]).reset_index(drop=True)
                mfs_df.index = mfs_df.index + 1
                mfs_df.index.name = "Rank"
                st.dataframe(mfs_df, use_container_width=True)

        st.markdown("")
        if st.button("➡️ Next: View Current Prices & Last 1-Week Graph", type="primary"):
            st.session_state["view_slide"] = "Price & 1-Week Graph"
            st.rerun()


# =========================================================
# STEP 3: EXTRA SLIDE — CURRENT PRICE & LAST 1-WEEK GRAPH (SLIDE 2)
# =========================================================
else:
    st.subheader("Step 2: Current Price Status & Last 1-Week Data")

    if st.button("⬅️ Back to Choices & Recommendations"):
        st.session_state["view_slide"] = "Top Recommendations"
        st.rerun()

    st.markdown("---")

    # --- STOCKS: CURRENT PRICE + 1-WEEK GRAPH ---
    if st.session_state["top_stocks"]:
        st.markdown("### 📈 Stocks — Current Price & Last 1-Week Trend")
        price_rows = []
        stock_week_dfs = {}

        with st.spinner("Fetching live prices and last 1-week data for your recommended stocks..."):
            for item in st.session_state["top_stocks"]:
                sym = item["Symbol"]
                trust_str, _ = format_trust(item)
                ticker = f"{sym}.NS"
                week_df, latest, prev, week_start = fetch_stock_week(ticker)
                if not week_df.empty and latest is not None:
                    day_chg = round(latest - prev, 2)
                    day_pct = round((day_chg / prev) * 100, 2) if prev else 0.0
                    wk_chg = round(latest - week_start, 2)
                    wk_pct = round((wk_chg / week_start) * 100, 2) if week_start else 0.0
                    last_date = week_df["Date"].iloc[-1].strftime("%d-%b-%Y")

                    price_rows.append({
                        "Symbol": sym,
                        "Company": item.get("Name", sym),
                        "Trust %": trust_str,
                        "Current Price (₹)": latest,
                        "Day Change (₹)": day_chg,
                        "Day Change (%)": f"{day_pct:+.2f}%",
                        "1-Week Change (%)": f"{wk_pct:+.2f}%",
                        "As Of": last_date,
                    })
                    stock_week_dfs[sym] = week_df

        if price_rows:
            st.dataframe(pd.DataFrame(price_rows), use_container_width=True, hide_index=True)

            cols = st.columns(min(len(price_rows), 4))
            for i, row in enumerate(price_rows):
                cols[i % len(cols)].metric(
                    label=row["Symbol"],
                    value=f"₹{row['Current Price (₹)']:,.2f}",
                    delta=f"{row['Day Change (₹)']:+.2f} ({row['Day Change (%)']})",
                )

            st.markdown("#### Last 1-Week Price Graphs")
            for sym, wdf in stock_week_dfs.items():
                fig = px.line(
                    wdf,
                    x="Date",
                    y="Close",
                    markers=True,
                    title=f"{sym} ({sym}.NS) — Last 1 Week Closing Price",
                    labels={"Close": "Price (₹)", "Date": "Date"},
                )
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("Could not fetch live stock prices right now.")

    # --- MUTUAL FUNDS: CURRENT NAV + 1-WEEK GRAPH ---
    if st.session_state["top_mfs"]:
        st.markdown("---")
        st.markdown("### 💼 Mutual Funds — Current NAV & Last 1-Week Trend")
        mf_rows = []
        mf_week_dfs = {}

        with st.spinner("Fetching live NAVs and last 1-week data for your recommended mutual funds..."):
            for item in st.session_state["top_mfs"]:
                name = item.get("Name", item["Code"])
                code = item["Code"]
                trust_str, _ = format_trust(item)
                quote, week_df, latest, prev, week_start = fetch_mf_week(code)
                if not week_df.empty and latest is not None:
                    wk_chg = round(latest - week_start, 4)
                    wk_pct = round((wk_chg / week_start) * 100, 2) if week_start else 0.0
                    last_date = week_df["Date"].iloc[-1].strftime("%d-%b-%Y")

                    mf_rows.append({
                        "Mutual Fund": name,
                        "Scheme Code": code,
                        "Trust %": trust_str,
                        "Current NAV (₹)": latest,
                        "1-Week Change (₹)": wk_chg,
                        "1-Week Change (%)": f"{wk_pct:+.2f}%",
                        "As Of": last_date,
                    })
                    mf_week_dfs[name] = week_df

        if mf_rows:
            st.dataframe(pd.DataFrame(mf_rows), use_container_width=True, hide_index=True)

            cols = st.columns(min(len(mf_rows), 4))
            for i, row in enumerate(mf_rows):
                cols[i % len(cols)].metric(
                    label=row["Mutual Fund"],
                    value=f"₹{row['Current NAV (₹)']:,.4f}",
                    delta=f"{row['1-Week Change (₹)']:+.4f} ({row['1-Week Change (%)']})",
                )

            st.markdown("#### Last 1-Week NAV Graphs")
            for name, wdf in mf_week_dfs.items():
                fig = px.line(
                    wdf,
                    x="Date",
                    y="NAV",
                    markers=True,
                    title=f"{name} — Last 1 Week NAV",
                    labels={"NAV": "NAV (₹)", "Date": "Date"},
                )
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("Could not fetch live mutual fund NAVs right now.")

show_footer()
