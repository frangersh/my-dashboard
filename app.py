import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

st.set_page_config(page_title="Dummy Dashboard", layout="wide")

# -----------------------------
# Sidebar controls
# -----------------------------
st.sidebar.title("Controls")
mode = st.sidebar.radio("Data mode", ["Use dummy data", "Upload CSV"], index=0)

st.sidebar.markdown("---")
n_rows = st.sidebar.slider("Dummy rows", 50, 2000, 300, step=50)
seed = st.sidebar.number_input("Random seed", value=1, step=1)

# -----------------------------
# Data loading
# -----------------------------
@st.cache_data
def make_dummy_data(n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range(end=pd.Timestamp.today().normalize(), periods=n, freq="D")
    df = pd.DataFrame({
        "date": dates,
        "sales": np.maximum(0, rng.normal(200, 40, n).round(0)),
        "cost": np.maximum(0, rng.normal(120, 25, n).round(0)),
        "region": rng.choice(["North", "South", "East", "West"], size=n, replace=True),
        "category": rng.choice(["A", "B", "C"], size=n, replace=True),
    })
    df["profit"] = df["sales"] - df["cost"]
    df["margin_pct"] = np.where(df["sales"] > 0, df["profit"] / df["sales"], 0.0)
    return df

def load_csv(file) -> pd.DataFrame:
    # tries utf-8 then falls back
    try:
        return pd.read_csv(file)
    except Exception:
        return pd.read_csv(file, encoding="latin1")

df = None
if mode == "Use dummy data":
    df = make_dummy_data(n_rows, int(seed))
else:
    uploaded = st.sidebar.file_uploader("Upload a CSV", type=["csv"])
    if uploaded is not None:
        df = load_csv(uploaded)

# -----------------------------
# Layout
# -----------------------------
st.title("📊 Dummy Dashboard")
st.caption("A simple shareable demo dashboard: KPIs, filters, charts, and a data table.")

if df is None or df.empty:
    st.info("Choose **Use dummy data** or upload a CSV from the sidebar.")
    st.stop()

# Standardize date if present
if "date" in df.columns:
    df["date"] = pd.to_datetime(df["date"], errors="coerce")

# Filters (only show if those columns exist)
with st.sidebar.expander("Filters", expanded=True):
    filtered = df.copy()

    if "region" in filtered.columns:
        regions = sorted([x for x in filtered["region"].dropna().unique().tolist()])
        pick_regions = st.multiselect("Region", regions, default=regions)
        filtered = filtered[filtered["region"].isin(pick_regions)]

    if "category" in filtered.columns:
        cats = sorted([x for x in filtered["category"].dropna().unique().tolist()])
        pick_cats = st.multiselect("Category", cats, default=cats)
        filtered = filtered[filtered["category"].isin(pick_cats)]

    if "date" in filtered.columns and filtered["date"].notna().any():
        dmin = filtered["date"].min()
        dmax = filtered["date"].max()
        start, end = st.date_input("Date range", value=(dmin.date(), dmax.date()))
        filtered = filtered[(filtered["date"] >= pd.to_datetime(start)) & (filtered["date"] <= pd.to_datetime(end))]

# -----------------------------
# KPI row
# -----------------------------
def safe_sum(col):
    return float(pd.to_numeric(filtered.get(col, pd.Series(dtype=float)), errors="coerce").fillna(0).sum())

def safe_mean(col):
    s = pd.to_numeric(filtered.get(col, pd.Series(dtype=float)), errors="coerce")
    return float(s.mean()) if len(s) else 0.0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Rows", f"{len(filtered):,}")
c2.metric("Total Sales", f"{safe_sum('sales'):,.0f}")
c3.metric("Total Profit", f"{safe_sum('profit'):,.0f}")
c4.metric("Avg Margin %", f"{safe_mean('margin_pct')*100:,.1f}%")

st.markdown("---")

# -----------------------------
# Charts
# -----------------------------
left, right = st.columns([2, 1])

with left:
    st.subheader("Trend")
    if "date" in filtered.columns and filtered["date"].notna().any():
        # pick a numeric y
        numeric_cols = [c for c in filtered.columns if pd.api.types.is_numeric_dtype(filtered[c])]
        y = st.selectbox("Y metric", numeric_cols, index=numeric_cols.index("sales") if "sales" in numeric_cols else 0)
        agg = (filtered.dropna(subset=["date"])
                     .groupby(pd.Grouper(key="date", freq="W"))[y]
                     .sum()
                     .reset_index())
        fig = px.line(agg, x="date", y=y, markers=True, title=f"Weekly {y}")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No usable 'date' column for a time trend. Upload a CSV with a date column or use dummy data.")

with right:
    st.subheader("Breakdown")
    if "region" in filtered.columns and "sales" in filtered.columns:
        fig = px.pie(filtered, names="region", values="sales", title="Sales by Region")
        st.plotly_chart(fig, use_container_width=True)
    else:
        # fallback: histogram on first numeric column
        num_cols = [c for c in filtered.columns if pd.api.types.is_numeric_dtype(filtered[c])]
        if num_cols:
            col = st.selectbox("Histogram column", num_cols)
            fig = px.histogram(filtered, x=col, nbins=30, title=f"Distribution of {col}")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No numeric columns available for charts.")

st.markdown("---")

# -----------------------------
# Data table + download
# -----------------------------
st.subheader("Data")
st.dataframe(filtered, use_container_width=True, height=380)

csv_bytes = filtered.to_csv(index=False).encode("utf-8")
st.download_button("Download filtered CSV", data=csv_bytes, file_name="filtered.csv", mime="text/csv")
