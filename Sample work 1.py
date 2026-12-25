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

# --- BUILT-IN WATCHLISTS ---
NIFTY_50 = [
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK",
    "BAJAJ-AUTO", "BAJFINANCE", "BAJAJFINSV", "BEL", "BPCL",
    "BHARTIARTL", "BRITANNIA", "CIPLA", "COALINDIA", "DRREDDY",
    "EICHERMOT", "GRASIM", "HCLTECH", "HDFCBANK", "HDFCLIFE",
    "HEROMOTOCO", "HINDALCO", "HINDUNILVR", "ICICIBANK", "INDUSINDBK",
    "INFY", "ITC", "JSWSTEEL", "KOTAKBANK", "LT",
    "M&M", "MARUTI", "NESTLEIND", "NTPC", "ONGC",
    "POWERGRID", "RELIANCE", "SBILIFE", "SHRIRAMFIN", "SBIN",
    "SUNPHARMA", "TCS", "TATACONSUM", "TATAMOTORS", "TATASTEEL",
    "TECHM", "TITAN", "TRENT", "ULTRACEMCO", "WIPRO",
]

MUTUAL_FUNDS = {
    "UTI Nifty 50 Index": "120716",
    "HDFC Index Nifty 50": "119063",
    "ICICI Prudential Bluechip": "120586",
    "SBI Bluechip": "119598",
    "Mirae Asset Large Cap": "118825",
    "Nippon India Large Cap": "118632",
    "Parag Parikh Flexi Cap": "122639",
    "HDFC Flexi Cap": "118955",
    "Kotak Flexi Cap": "120166",
    "Quant Active": "120823",
    "HDFC Mid Cap Opportunities": "118989",
    "Kotak Emerging Equity": "119775",
    "Axis Midcap": "120505",
    "SBI Magnum Midcap": "119716",
    "Nippon India Small Cap": "118778",
    "SBI Small Cap": "125497",
    "HDFC Small Cap": "130503",
    "Quant Small Cap": "120828",
    "Mirae Asset ELSS Tax Saver": "135781",
    "HDFC Balanced Advantage": "118968",
}


# --- GOOGLE SHEETS VISITOR LOGGER (IST) ---
def save_visitor(name: str, occupation: str, email: str, contact: str) -> bool:
    """Saves visitor details to Google Sheets without duplicates, using IST."""
    try:
        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_info(
            st.secrets["gcp_service_account"], scopes=scopes
        )
        client = gspread.authorize(creds)
        sheet = client.open_by_key(st.secrets["sheet_id"]).sheet1

        # Indian Standard Time (UTC + 5:30)
        ist = timezone(timedelta(hours=5, minutes=30))
        now_str = datetime.now(ist).strftime("%Y-%m-%d %H:%M:%S")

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


# --- FOOTER HELPER ---
def show_footer():
    st.markdown("---")
    st.caption(
        "Stock & Mutual Fund Guider • Live prices powered by Yahoo Finance (NSE/BSE) & AMFI (`mftool`). "
        "For educational and informational purposes only."
    )


# --- LIVE INDIAN STOCK DATA (NSE/BSE) ---
@st.cache_data(ttl=3600)  # Refreshes every 1 hour
def fetch_stock_data(ticker: str, period: str = "1y"):
    """Fetches daily historical prices for an NSE/BSE ticker (e.g., 'TCS.NS')."""
    df = yf.download(
        ticker,
        period=period,
        interval="1d",
        multi_level_index=False,
        progress=False,
    )
    if df is not None and not df.empty:
        df = df.reset_index()
        latest_price = round(float(df["Close"].iloc[-1]), 2)
        prev_price = round(float(df["Close"].iloc[-2]), 2) if len(df) > 1 else latest_price
        return df, latest_price, prev_price
    return pd.DataFrame(), None, None


# --- LIVE INDIAN MUTUAL FUND NAV (AMFI) ---
@st.cache_data(ttl=21600)  # Refreshes every 6 hours (NAV updates once daily)
def fetch_mf_data(scheme_code: str):
    """Fetches the latest NAV and daily historical NAV using an AMFI scheme code."""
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
        return quote, hist_df
    return None, pd.DataFrame()


# =========================================================
# STEP 1: VISITOR LOGIN GATE
# =========================================================
if not st.session_state["logged_in"]:
    st.title("📈 Stock & Mutual Fund Guider")
    st.write("Please enter your details below to access the live dashboard.")

    with st.form("visitor_login_form"):
        v_name = st.text_input("Full Name")
        v_occupation = st.text_input("Occupation (e.g., Student, Investor, Working Professional)")
        v_email = st.text_input("Email Address")
        v_contact = st.text_input("Contact Number")
        submitted = st.form_submit_button("Enter Dashboard")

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
# STEP 2: MAIN DASHBOARD
# =========================================================
with st.sidebar:
    st.success(f"Welcome, **{st.session_state['visitor_name']}**!")
    section = st.radio(
        "Choose Market",
        [
            "Stocks (NSE / BSE)",
            "Mutual Funds (AMFI)",
            "Live Price Summary & Graphs",
        ],
    )
    if st.button("Log out"):
        st.session_state["logged_in"] = False
        st.session_state["visitor_name"] = ""
        st.rerun()

st.title("📊 Live Stock & Mutual Fund Dashboard")

# --- SECTION 1: STOCKS (ORIGINAL ORDER) ---
if section == "Stocks (NSE / BSE)":
    st.subheader("Live Indian Stock Tracker")

    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        symbol = st.text_input(
            "Enter NSE/BSE Symbol (e.g., TCS, RELIANCE, INFY, HDFCBANK)", value="TCS"
        )
    with col2:
        exchange = st.selectbox("Exchange", ["NSE (.NS)", "BSE (.BO)"])
    with col3:
        period = st.selectbox("Time Period", ["1mo", "3mo", "6mo", "1y", "2y", "5y"], index=3)

    suffix = ".NS" if "NSE" in exchange else ".BO"
    ticker = f"{symbol.strip().upper()}{suffix}"

    if st.button("Fetch Live Stock Data", type="primary") or symbol:
        with st.spinner(f"Fetching live data for {ticker}..."):
            df, latest, prev = fetch_stock_data(ticker, period=period)

        if not df.empty and latest is not None:
            change = round(latest - prev, 2)
            pct = round((change / prev) * 100, 2) if prev else 0.0

            m1, m2, m3 = st.columns(3)
            m1.metric("Latest Close Price", f"₹{latest:,.2f}", f"{change:+.2f} ({pct:+.2f}%)")
            m2.metric("Period High", f"₹{df['High'].max():,.2f}")
            m3.metric("Period Low", f"₹{df['Low'].min():,.2f}")

            fig = px.line(
                df,
                x="Date",
                y="Close",
                title=f"{ticker} Closing Price ({period})",
                labels={"Close": "Price (₹)", "Date": "Date"},
            )
            st.plotly_chart(fig, use_container_width=True)

            with st.expander("View Recent Price Table"):
                st.dataframe(df.sort_values("Date", ascending=False).head(30), use_container_width=True)
        else:
            st.warning(f"No data found for **{ticker}**. Check the ticker spelling and try again.")

# --- SECTION 2: MUTUAL FUNDS (ORIGINAL ORDER) ---
elif section == "Mutual Funds (AMFI)":
    st.subheader("Live Indian Mutual Fund (AMFI) Tracker")

    mf_query = st.text_input(
        "Enter AMFI Scheme Code (e.g., 120503 for Axis Bluechip, 119551 for SBI Bluechip)",
        value="120503",
    )

    if st.button("Fetch Live Mutual Fund Data", type="primary") or mf_query:
        with st.spinner(f"Fetching NAV history for scheme {mf_query.strip()}..."):
            quote, hist_df = fetch_mf_data(mf_query.strip())

        if quote and not hist_df.empty:
            scheme_name = quote.get("scheme_name", f"Scheme {mf_query}")
            latest_nav = float(quote.get("nav", hist_df["NAV"].iloc[-1]))
            last_updated = quote.get("last_updated", str(hist_df["Date"].iloc[-1].date()))

            st.markdown(f"### {scheme_name}")
            m1, m2, m3 = st.columns(3)
            m1.metric("Latest NAV", f"₹{latest_nav:,.4f}")
            m2.metric("Last Updated", last_updated)
            m3.metric("Records Loaded", f"{len(hist_df):,}")

            fig = px.line(
                hist_df,
                x="Date",
                y="NAV",
                title=f"{scheme_name} — Historical NAV",
                labels={"NAV": "NAV (₹)", "Date": "Date"},
            )
            st.plotly_chart(fig, use_container_width=True)

            with st.expander("View Recent NAV Table"):
                st.dataframe(
                    hist_df.sort_values("Date", ascending=False).head(30),
                    use_container_width=True,
                )
        else:
            st.warning("Could not fetch data for that AMFI scheme code. Double-check the code and try again.")

# --- SECTION 3: EXTRA PAGE — LIVE PRICE SUMMARY & GRAPHS ---
else:
    st.subheader("Live Price Summary & Comparison Graphs")
    tab_stocks, tab_mfs = st.tabs(["Selected Stocks", "Selected Mutual Funds"])

    # Tab 1: Multiple Nifty 50 Stocks
    with tab_stocks:
        col1, col2 = st.columns([3, 1])
        with col1:
            selected_stocks = st.multiselect(
                "Choose one or more Nifty 50 Stocks:",
                options=NIFTY_50,
                default=["TCS", "RELIANCE"],
            )
        with col2:
            period = st.selectbox(
                "Chart Period", ["1mo", "3mo", "6mo", "1y", "2y", "5y"], index=3, key="summary_period"
            )

        if selected_stocks:
            st.markdown("### Prices of Your Selected Stocks")
            price_rows = []
            stock_dfs = {}

            with st.spinner("Fetching latest prices for your selected stocks..."):
                for sym in selected_stocks:
                    ticker = f"{sym}.NS"
                    df, latest, prev = fetch_stock_data(ticker, period=period)
                    if not df.empty and latest is not None:
                        change = round(latest - prev, 2)
                        pct = round((change / prev) * 100, 2) if prev else 0.0
                        last_date = pd.to_datetime(df["Date"].iloc[-1]).strftime("%d-%b-%Y")
                        price_rows.append({
                            "Stock": sym,
                            "Ticker": ticker,
                            "Latest Price (₹)": latest,
                            "Change (₹)": change,
                            "Change (%)": f"{pct:+.2f}%",
                            "Last Updated": last_date,
                        })
                        stock_dfs[sym] = df

            if price_rows:
                st.dataframe(pd.DataFrame(price_rows), use_container_width=True, hide_index=True)

                cols = st.columns(min(len(price_rows), 4))
                for i, row in enumerate(price_rows):
                    cols[i % len(cols)].metric(
                        label=row["Stock"],
                        value=f"₹{row['Latest Price (₹)']:,.2f}",
                        delta=f"{row['Change (₹)']:+.2f} ({row['Change (%)']})",
                    )

                st.markdown("---")
                chart_choice = st.selectbox("View Trend Chart For:", list(stock_dfs.keys()), key="stock_chart_pick")
                fig = px.line(
                    stock_dfs[chart_choice],
                    x="Date",
                    y="Close",
                    title=f"{chart_choice} ({chart_choice}.NS) — Closing Price ({period})",
                    labels={"Close": "Price (₹)", "Date": "Date"},
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.warning("Could not fetch price data for the selected stocks right now.")
        else:
            st.info("Select at least one stock above to see its latest price and graph.")

    # Tab 2: Multiple Mutual Funds
    with tab_mfs:
        selected_mfs = st.multiselect(
            "Choose one or more Mutual Funds:",
            options=list(MUTUAL_FUNDS.keys()),
            default=["Parag Parikh Flexi Cap", "UTI Nifty 50 Index"],
        )

        if selected_mfs:
            st.markdown("### Latest NAV of Your Selected Mutual Funds")
            mf_rows = []
            mf_dfs = {}

            with st.spinner("Fetching latest NAVs for your selected Mutual Funds..."):
                for mf_name in selected_mfs:
                    code = MUTUAL_FUNDS[mf_name]
                    quote, hist_df = fetch_mf_data(code)
                    if quote and not hist_df.empty:
                        latest_nav = round(float(quote.get("nav", hist_df["NAV"].iloc[-1])), 4)
                        last_updated = quote.get(
                            "last_updated", hist_df["Date"].iloc[-1].strftime("%d-%b-%Y")
                        )
                        mf_rows.append({
                            "Mutual Fund": mf_name,
                            "Scheme Code": code,
                            "Latest NAV (₹)": latest_nav,
                            "Last Updated": last_updated,
                        })
                        mf_dfs[mf_name] = hist_df

            if mf_rows:
                st.dataframe(pd.DataFrame(mf_rows), use_container_width=True, hide_index=True)

                cols = st.columns(min(len(mf_rows), 4))
                for i, row in enumerate(mf_rows):
                    cols[i % len(cols)].metric(
                        label=row["Mutual Fund"],
                        value=f"₹{row['Latest NAV (₹)']:,.4f}",
                        delta=f"As of {row['Last Updated']}",
                        delta_color="off",
                    )

                st.markdown("---")
                chart_choice = st.selectbox("View NAV History For:", list(mf_dfs.keys()), key="mf_chart_pick")
                fig = px.line(
                    mf_dfs[chart_choice],
                    x="Date",
                    y="NAV",
                    title=f"{chart_choice} — Historical NAV",
                    labels={"NAV": "NAV (₹)", "Date": "Date"},
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.warning("Could not fetch NAV data for the selected mutual funds right now.")
        else:
            st.info("Select at least one mutual fund above to see its latest NAV and graph.")

show_footer()
