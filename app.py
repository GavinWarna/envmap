import os
from typing import List

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="EnvMap — Environmental Explorer", page_icon="🌍", layout="wide")

INTRO = """
EnvMap lets you explore environmental trends globally over time — using a reliable OWID backend only.
- Our World in Data (OWID) CO₂ & GHG dataset (fast, stable, curated)
- Animation with per-frame **robust** color scaling, or a **locked** scale across years
"""

# -------------------- OWID data --------------------

OWID_URL = "https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv"

# Friendly labels for the UI
OWID_COLUMNS = {
    "co2": "CO₂ emissions (Mt)",
    "co2_per_capita": "CO₂ per capita (t)",
    "ghg_excluding_lucf": "GHG excl. land-use (MtCO₂e)",
    "ghg_per_capita": "GHG per capita (tCO₂e)",
    "methane": "Methane (MtCO₂e)",
    "methane_per_capita": "Methane per capita (tCO₂e)",
    "nitrous_oxide": "Nitrous oxide (MtCO₂e)",
    "nitrous_oxide_per_capita": "Nitrous oxide per capita (tCO₂e)",
    "coal_co2": "Coal CO₂ (Mt)",
    "oil_co2": "Oil CO₂ (Mt)",
    "gas_co2": "Gas CO₂ (Mt)",
    "flaring_co2": "Flaring CO₂ (Mt)",
    "cement_co2": "Cement CO₂ (Mt)",
    "share_global_co2": "Share of global CO₂ (%)",
}

PALETTES = ["Viridis", "Plasma", "Cividis", "Inferno", "Magma"]

@st.cache_data(show_spinner=False, ttl=24 * 3600)
def owid_fetch() -> pd.DataFrame:
    df = pd.read_csv(OWID_URL, low_memory=False)
    # Drop OWID aggregates (keep Kosovo if present)
    iso = df["iso_code"].fillna("").astype(str)
    mask_agg = iso.str.startswith("OWID_") & (iso != "OWID_KOS")
    df = df[~mask_agg].copy()

    df = df.rename(columns={"iso_code": "countryiso3code", "year": "date"})
    df["countryiso3code"] = df["countryiso3code"].astype(str).str.strip().str.upper()
    df["date"] = pd.to_numeric(df["date"], errors="coerce").astype("Int64")
    return df

def owid_as_series(df: pd.DataFrame, col: str) -> pd.DataFrame:
    out = (
        df[["countryiso3code", "country", "date", col]]
        .rename(columns={col: "value"})
        .copy()
    )
    out["value"] = pd.to_numeric(out["value"], errors="coerce")
    return out.dropna(subset=["value"])

# -------------------- helpers --------------------

def iso_countries_only(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only proper ISO-3 countries and finite values."""
    d = df.copy()
    d["countryiso3code"] = d["countryiso3code"].astype(str)
    mask_iso = d["countryiso3code"].str.fullmatch(r"[A-Z]{3}")
    vals = pd.to_numeric(d["value"], errors="coerce").replace([np.inf, -np.inf], np.nan)
    return d[mask_iso & vals.notna()].assign(value=vals)

def robust_range(series: pd.Series, q_low: float, q_high: float) -> List[float]:
    s = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    if s.empty:
        return [0.0, 1.0]
    lo, hi = float(s.quantile(q_low)), float(s.quantile(q_high))
    if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
        pad = 1e-6 if hi == 0 else max(1e-6, abs(hi) * 0.01)
        lo, hi = float(lo - pad), float(hi + pad)
    return [lo, hi]

def build_static_map(df_year: pd.DataFrame, label: str, colorscale: str,
                     q_low: float, q_high: float) -> go.Figure:
    zmin, zmax = robust_range(df_year["value"], q_low, q_high)
    chor = go.Choropleth(
        locations=df_year["countryiso3code"],
        z=df_year["value"],
        text=df_year["country"],
        hovertemplate="%{text}<br>%{z:.3g}<extra></extra>",
        locationmode="ISO-3",
        zmin=zmin, zmax=zmax,
        colorscale=colorscale,
        colorbar=dict(title=label),
        marker_line_color="white",
        marker_line_width=0.2,
    )
    fig = go.Figure(chor)
    fig.update_geos(projection_type="natural earth", showcountries=True, showcoastlines=False)
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0))
    return fig

def build_animated_map(df: pd.DataFrame, label: str, colorscale: str,
                       q_low: float, q_high: float, lock_scale: bool,
                       speed_ms: int) -> go.Figure:
    years = [int(y) for y in sorted(df["date"].dropna().unique())]
    if not years:
        return go.Figure()

    # Global z-range if locked
    global_zmin, global_zmax = None, None
    if lock_scale:
        global_zmin, global_zmax = robust_range(df["value"], q_low, q_high)

    frames = []
    first_trace = None

    for i, y in enumerate(years):
        d = df[df["date"] == y]
        if d.empty:
            continue
        zmin, zmax = (global_zmin, global_zmax) if lock_scale else robust_range(d["value"], q_low, q_high)
        trace = go.Choropleth(
            locations=d["countryiso3code"],
            z=d["value"],
            text=d["country"],
            hovertemplate="%{text}<br>%{z:.3g}<extra></extra>",
            locationmode="ISO-3",
            zmin=zmin, zmax=zmax,
            colorscale=colorscale,
            colorbar=dict(title=label),
            marker_line_color="white",
            marker_line_width=0.2,
        )
        if first_trace is None:
            first_trace = trace
        frames.append(go.Frame(data=[trace], name=str(y)))

    fig = go.Figure(data=[first_trace], frames=frames)
    fig.update_geos(projection_type="natural earth", showcountries=True, showcoastlines=False)
    fig.update_layout(
        margin=dict(l=0, r=0, t=0, b=0),
        updatemenus=[dict(
            type="buttons", showactive=False, x=0.05, y=-0.08, xanchor="left",
            buttons=[
                dict(label="▶ Play", method="animate",
                     args=[None, {"frame": {"duration": speed_ms, "redraw": False},
                                  "fromcurrent": True,
                                  "transition": {"duration": max(0, speed_ms//2)}}]),
                dict(label="⏸ Pause", method="animate",
                     args=[[None], {"frame": {"duration": 0, "redraw": False},
                                    "mode": "immediate",
                                    "transition": {"duration": 0}}]),
            ]
        )],
        sliders=[dict(
            active=0, x=0.18, y=-0.06, len=0.7, xanchor="left",
            currentvalue={"prefix": "Year: ", "xanchor": "right"},
            transition={"duration": max(0, speed_ms//2)},
            steps=[dict(label=str(y), method="animate",
                        args=[[str(y)], {"frame": {"duration": speed_ms, "redraw": False},
                                         "mode": "immediate",
                                         "transition": {"duration": max(0, speed_ms//2)}}])
                   for y in years]
        )]
    )
    return fig

# -------------------- UI --------------------

st.title("EnvMap — Environmental Trends Explorer")
st.write(INTRO)
st.caption("Source: Our World in Data — co2-data.")

# Controls
with st.sidebar.expander("Map options", expanded=True):
    lock_scale = st.checkbox("Lock color scale across years", value=True)
    q_low, q_high = st.slider("Robust scale (quantiles)", 0.0, 1.0, (0.05, 0.95), 0.01,
                              help="Trim extremes so outliers don't flatten colors.")
    palette = st.selectbox("Color palette", PALETTES, index=0)
    animate = st.checkbox("Animate by year", value=True)
    speed_label = st.selectbox("Animation speed", ["Slow", "Normal", "Fast", "Very fast"], index=1)
    speed_ms = {"Slow": 1200, "Normal": 600, "Fast": 300, "Very fast": 120}[speed_label]

with st.sidebar.expander("OWID settings", expanded=True):
    metric_label = st.selectbox("Metric", list(OWID_COLUMNS.values()), index=10)  # default Gas CO₂ (Mt)
    inv = {v: k for k, v in OWID_COLUMNS.items()}
    metric = inv[metric_label]

with st.spinner("Loading OWID dataset..."):
    base = owid_fetch()

# Pull the series and clean
series = owid_as_series(base, metric)
series = iso_countries_only(series)

# Guard for sparse metrics (e.g., GHG excl has fewer early years)
if series.empty:
    st.error("No data available for this metric. Try a different one or a later year.")
    st.stop()

# Limit the available years to where the metric actually exists
avail_years = sorted(series["date"].dropna().unique().tolist())
min_year, max_year = int(avail_years[0]), int(avail_years[-1])
default_year = min(max(2019, min_year), max_year)

st.subheader("Global Map")

if animate:
    fig = build_animated_map(series, metric_label, palette, q_low, q_high, lock_scale, speed_ms)
    st.plotly_chart(fig, use_container_width=True)
else:
    year = st.slider("Select year", min_value=min_year, max_value=max_year, value=default_year, step=1)
    year_df = series[series["date"] == year].copy()
    if year_df.empty:
        st.info("No data for that year; try another.")
    else:
        fig = build_static_map(year_df, metric_label, palette, q_low, q_high)
        st.plotly_chart(fig, use_container_width=True)

# Drill-down chart
st.subheader("Drill-down: Country trends")
defaults = [c for c in ["United States", "China", "India"] if c in series["country"].unique()]
selected = st.multiselect("Countries", sorted(series["country"].unique()), default=defaults)
if selected:
    dd = series[series["country"].isin(selected)].copy()
    # tidy line chart
    import plotly.express as px
    fig_ts = px.line(dd, x="date", y="value", color="country", markers=True,
                     labels={"date": "Year", "value": metric_label, "country": "Country"},
                     title=None)
    fig_ts.update_layout(margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig_ts, use_container_width=True)
