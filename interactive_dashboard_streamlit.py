"""
Ireland vs Europe: energy import dependency
Run:  streamlit run app.py     (keep the CSV in the same folder)

Design follows Tufte: one accent colour for Ireland, grey for context, direct labels
instead of legends, no gridline clutter, small multiples with shared axes, sparklines,
dot plots instead of bars, honest axes with clipped outliers flagged in the text.
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots


# Reference groups used throughout the analysis: Ireland is highlighted and EU27 is the benchmark.
FOCUS, EU = "Ireland", "EU27"

# Named colours used for easy usability and consistency

ACCENT, DARK, GREY, BAND = "#1b7f5c", "#2b2b2b", "#cfcfcf", "rgba(160,160,160,0.28)"

#chart limits whereby values outside this range are clipped.
YLIM = (-20, 130)

# Individual energy-product categories used in the fuel-profile analysis.
SPECIFIC = ["Anthracite", "Coking coal", "Crude oil", "Lignite", "Natural gas", "Natural gas liquids",
            "Other bituminous coal", "Peat", "Sub-bituminous coal", "Oil shale and oil sands"]
# Historical economic significant periods highlighted for context; 
SHOCKS = [(2008, 2009.99, "2008 crisis"), (2020, 2020.99, "COVID-19"), (2022, 2022.99, "Energy crisis")]

#Configure the Streamlit page before creating other page elements  
st.set_page_config(page_title="Ireland vs Europe: import dependency", layout="wide")


#caches the result to avoid repeated disk reads
@st.cache_data

def load_data(nrows):
    """Function to load the dataset"""
    data = pd.read_csv("energy_imports_dependency_clean.csv",nrows=nrows)
    return data


def style(fig, h=380):
    """Applies shared formatting so all charts have a consistent, uncluttered style."""
    #avoids repeating the same layout settings for every chart.
    fig.update_layout(template="simple_white", height=h, margin=dict(l=10, r=60, t=30, b=10),
                      showlegend=False, font=dict(size=13), hoverlabel=dict(font_size=12))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(showgrid=False)
    return fig


def sparkline(values, color=ACCENT):
    """Create a compact trend line, with a marker highlighting the latest observation."""
    # Sparklines show direction and pattern with limited space.

    f = go.Figure(go.Scatter(y=values, mode="lines", line=dict(color=color, width=2)))
    f.add_trace(go.Scatter(x=[len(values) - 1], y=[values[-1]], mode="markers", marker=dict(color=color, size=7)))
    f.update_layout(template="simple_white", height=50, margin=dict(l=0, r=0, t=0, b=0), showlegend=False)
    f.update_xaxes(visible=False)
    f.update_yaxes(visible=False)
    return f


def series(df, country, fuel):
    """Return a country's time series for a selected fuel, ordered by year."""
    # Filtering selects the requested country/fuel; setting year as the index supports year lookups.

    return df[(df.country == country) & (df.fuel == fuel)].set_index("year").value.sort_index()

# calls the load_data function above with all the rows.
df = load_data(17316)

# Extract available years and initial default fuel list 
years = sorted(df.year.unique())
BASE = ["Total", "Oil & petroleum products", "Crude oil", "Natural gas", "Solid fossil fuels"]
fuels = BASE + [f for f in SPECIFIC if f in set(df.fuel) and f not in BASE]
# Keep all countries except Ireland and EU27 for the peer-country comparisons.
others = df[~df.country.isin([EU, FOCUS])]

# ------------------------------------------------------------------ sidebar
st.sidebar.header("Controls")
# Sidebar widgets.Changes the fuel and snapshot year interactively.
fuel = st.sidebar.selectbox("Fuel", fuels, index=0)
year = st.sidebar.slider("Snapshot year", int(years[0]), int(years[-1]), int(years[-1]))
st.sidebar.caption("Import dependency = net imports ÷ gross available energy (%). "
                   "Above 100 = stock building; below 0 = net exporter.")
#Dashboard Heading
st.title("Ireland vs Europe: how import-dependent is Ireland's energy?")
tab_over, tab_fuel, tab_gap, tab_sim = st.tabs(
    ["Overview", "Fuel profile", "Gap & shocks", "Similar countries"])

# ------------------------------------------------------------------ overview
with tab_over:
    # OVERVIEW: compare Ireland with EU27 and with the distribution of other countries.
    # Retrieve the two benchmark time series for the currently selected fuel.

    ie, eu = series(df, FOCUS, fuel), series(df, EU, fuel)
    snap = df[(df.fuel == fuel) & (df.year == year) & (df.country != EU)]
    rank = int(snap.value.rank(ascending=False)[snap.country == FOCUS].iloc[0]) if (snap.country == FOCUS).any() else None

    c1, c2, c3 = st.columns(3)  # Three columns summarise Ireland, its gap from EU27, and its country ranking for a given year default being latest 2024.
    if year in ie.index and year in eu.index:
        c1.metric(f"Ireland, {fuel}, {year}", f"{ie[year]:.1f}%")
        c1.plotly_chart(sparkline(ie.values), width="stretch", config={"displayModeBar": False})
        c2.metric("Gap to EU27 (pts)", f"{ie[year] - eu[year]:+.1f}", help=f"EU27: {eu[year]:.1f}%")
        c2.plotly_chart(sparkline((ie - eu).dropna().values, DARK), width="stretch", config={"displayModeBar": False})
        c3.metric("Rank (1 = most dependent)", f"{rank} of {len(snap)}" if rank else "n/a")
        c3.plotly_chart(sparkline(
            df[(df.fuel == fuel) & (df.country != EU)].assign(r=lambda x: x.groupby("year").value.rank(ascending=False))
            .query("country == @FOCUS").sort_values("year").r.values * -1, DARK),
            width="stretch", config={"displayModeBar": False})
    else:
        st.info(f"No Ireland or EU27 data for {fuel} in {year}.")

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Ireland against every other country")
        fig = go.Figure()
        for c, g in others[others.fuel == fuel].groupby("country"):
            fig.add_trace(go.Scatter(x=g.year, y=g.value, mode="lines", line=dict(color=GREY, width=1),
                                     name=c, hovertemplate=f"{c}: %{{y:.0f}}%<extra>%{{x}}</extra>"))
        fig.add_trace(go.Scatter(x=eu.index, y=eu.values, mode="lines", line=dict(color=DARK, width=2.5), name=EU))
        fig.add_trace(go.Scatter(x=ie.index, y=ie.values, mode="lines", line=dict(color=ACCENT, width=3.5), name=FOCUS))
        for s, name, col in [(ie, FOCUS, ACCENT), (eu, EU, DARK)]:
            if len(s):
                fig.add_annotation(x=s.index[-1], y=s.values[-1], text=f" {name}", showarrow=False,
                                   xanchor="left", font=dict(color=col, size=13))
        fig.update_yaxes(range=YLIM, title="% dependency")
        st.plotly_chart(style(fig, 420), width="stretch")
        st.caption(f"Axis clipped to {YLIM[0]} to {YLIM[1]}%. Strong net exporters (e.g. Norway) run off the bottom.")
    with right:
        st.subheader(f"Ranking, {year}")
        s = snap.sort_values("value")
        fig = go.Figure(go.Scatter(
            x=s.value.clip(YLIM[0], YLIM[1]), y=s.country, mode="markers",
            marker=dict(size=[11 if c == FOCUS else 7 for c in s.country],
                        color=[ACCENT if c == FOCUS else "#8a8a8a" for c in s.country]),
            customdata=s.value, hovertemplate="%{y}: %{customdata:.1f}%<extra></extra>"))
        if year in eu.index:
            fig.add_vline(x=eu[year], line=dict(color=DARK, width=1, dash="dot"),
                          annotation_text=EU, annotation_position="top")
        fig.update_yaxes(showgrid=True, gridcolor="#eeeeee", tickfont=dict(size=11))
        fig.update_xaxes(range=YLIM)
        st.plotly_chart(style(fig, max(420, 17 * len(s))), width="stretch")

# ------------------------------------------------------------------ small multiples
with tab_fuel:
    # FUEL PROFILE: small multiples use identical axes to make fuel-to-fuel comparisons fair and easier to make at a glance.

    st.subheader("Same axes, one panel per fuel")
    pick = st.multiselect("Fuels", fuels, default=["Total", "Oil & petroleum products","Solid fossil fuels"])
    st.caption("Green = Ireland, dark = EU27, grey band = middle 50% of the other countries.")
    if pick:
        ncol = min(3, len(pick))
        nrow = -(-len(pick) // ncol)
        fig = make_subplots(rows=nrow, cols=ncol, shared_xaxes=True, shared_yaxes=True,
                            subplot_titles=pick, vertical_spacing=0.12)
        for i, f in enumerate(pick):
            r, c = divmod(i, ncol)
            r, c = r + 1, c + 1
            g_ = others[others.fuel == f].groupby("year").value
            q = pd.DataFrame({"lo": g_.quantile(0.25), "hi": g_.quantile(0.75)})
            fig.add_trace(go.Scatter(x=q.index, y=q["hi"], mode="lines", line=dict(width=0)), row=r, col=c)
            fig.add_trace(go.Scatter(x=q.index, y=q["lo"], mode="lines", line=dict(width=0),
                                     fill="tonexty", fillcolor=BAND), row=r, col=c)
            e = series(df, EU, f)
            fig.add_trace(go.Scatter(x=e.index, y=e.values, mode="lines", line=dict(color=DARK, width=1.8)), row=r, col=c)
            s_ie = series(df, FOCUS, f)
            fig.add_trace(go.Scatter(x=s_ie.index, y=s_ie.values, mode="lines", line=dict(color=ACCENT, width=3)), row=r, col=c)
        fig.update_yaxes(range=YLIM)
        st.plotly_chart(style(fig, 330 * nrow), width="stretch")

# ------------------------------------------------------------------ gap & shocks
with tab_gap:
 # GAP & SHOCKS: positive values mean Ireland is above EU27; negative values mean below.
    st.subheader(f"Ireland minus EU27: {fuel}")
    gap = (series(df, FOCUS, fuel) - series(df, EU, fuel)).dropna()
    fig = go.Figure(go.Scatter(x=gap.index, y=gap.values, mode="lines+markers",
                               line=dict(color=ACCENT, width=3), marker=dict(size=5)))
    fig.add_hline(y=0, line=dict(color=DARK, width=1))
    for x0, x1, label in SHOCKS:
        fig.add_vrect(x0=x0, x1=x1, fillcolor="grey", opacity=0.12, line_width=0,
                      annotation_text=label, annotation_position="top left", annotation_font_size=11)
    fig.update_yaxes(title="percentage points above (+) or below (-) EU27")
    st.plotly_chart(style(fig, 420), width="stretch")
    if len(gap):
        st.write(f"Ireland was above the EU27 in **{(gap > 0).sum()} of {len(gap)}** years. "
                 f"Largest gap: **{gap.max():+.1f}** pts ({gap.idxmax()}); smallest: **{gap.min():+.1f}** pts ({gap.idxmin()}).")

# ------------------------------------------------------------------ similar countries
with tab_sim:
# SIMILAR COUNTRIES: compare average fuel profiles over a user-selected time window.
    st.subheader("Which countries have a fuel profile closest to Ireland's?")
    y0, y1 = st.slider("Years averaged", int(years[0]), int(years[-1]), (2015, int(years[-1])))
    prof = (df[df.fuel.isin(SPECIFIC) & df.year.between(y0, y1) & (df.country != EU)]
            .assign(v=lambda x: x.value.clip(0, 100)).pivot_table(index="country", columns="fuel", values="v").dropna())
    if FOCUS in prof.index:
        dist = ((prof - prof.loc[FOCUS]) ** 2).sum(axis=1).pow(0.5).drop(FOCUS).sort_values()
        tot = df[(df.fuel == "Total") & df.year.between(y0, y1)].groupby("country").value.mean()
        out = pd.DataFrame({"Distance to Ireland": dist.round(1), "Avg total dependency %": tot.reindex(dist.index).round(1)})
        st.dataframe(out.head(10), width="stretch")
        st.caption("Distance = Euclidean distance across the ten specific fuels (values clipped to 0-100%). "
                   "Smaller = more similar. Countries missing any fuel in the window are excluded.")
    else:
        st.info("Ireland has incomplete data in this window.")


