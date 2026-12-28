from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="OEE Analytics Dashboard", layout="wide")


def load():
    df = pd.read_csv(Path(__file__).parent / "oee_data.csv")
    df = df.dropna(how="all")
    text = df["Date"].astype(str).str.strip().str.replace("/", "-")
    iso = pd.to_datetime(text, format="ISO8601", errors="coerce")
    dmy = pd.to_datetime(text, format="%d-%m-%Y", errors="coerce")
    df["Date"] = iso.fillna(dmy)
    bad = df["Date"].isna()
    if bad.any():
        rows = ", ".join(str(i + 2) for i in df.index[bad])
        st.warning(f"Skipped rows with an unreadable date: {rows}")
    return df[~bad]
          
df = load()
loss_cols = [c for c in df.columns if c.endswith("(min)") and c != "Cycle Time (min/part)"]
rates = ["Availability Rate", "Performance Rate", "Quality Rate", "OEE"]
df["Month"] = df.Date.dt.strftime("%Y-%m")

st.title("OEE Analytics Dashboard")
for label, col in [("Machine", "Machine"), ("Shift", "Shift"), ("Month", "Month")]:
    pick = st.sidebar.multiselect(label, sorted(load()[col].unique() if col != "Month" else df[col].unique()))
    if pick:
        df = df[df[col].isin(pick)]

if df.empty:
    st.info("No data matches these filters. Remove a filter to see results.")
    st.stop()

for box, col in zip(st.columns(4), rates):
    box.metric(col.replace(" Rate", ""), f"{df[col].mean():.1%}")
st.caption(f"Daily averages. {len(df)} records, {df['Parts Produced'].sum():,.0f} parts, "
           f"{df['Rejected Qty'].sum():,.0f} rejected.")

def show(fig, box=st):
    box.plotly_chart(fig, config={"staticPlot": True})

overview, losses, compare = st.tabs(["Overview", "Losses", "Machines and shifts"])

with overview:
    daily = df.groupby("Date", as_index=False).OEE.mean()
    fig = px.line(daily, x="Date", y="OEE", title="Daily OEE", markers=True)
    fig.update_yaxes(tickformat=".0%")
    show(fig)
    by_machine = df.groupby("Machine", as_index=False).agg({"OEE": "mean", "Parts Produced": "sum"})
    a, b = st.columns(2)
    fig = px.bar(by_machine, x="Machine", y="OEE", title="OEE by machine")
    fig.update_yaxes(tickformat=".0%")
    show(fig, a)
    show(px.bar(by_machine, x="Machine", y="Parts Produced", title="Parts produced by machine"), b)

with losses:
    total = df[loss_cols].sum().sort_values(ascending=False)
    total.index = total.index.str.replace(" (min)", "", regex=False)
    top = total.head(6)
    fig = px.bar(x=top.values, y=top.index, orientation="h", title="Top 6 losses",
                 labels={"x": "Minutes", "y": ""})
    fig.update_yaxes(autorange="reversed")
    show(fig)
    st.caption(f"These make up {top.sum() / total.sum():.0%} of all lost minutes.")
    st.table(pd.DataFrame({"Minutes": total, "Cumulative %": (total.cumsum() / total.sum() * 100).round(1)}))

with compare:
    by_shift = df.groupby("Shift", as_index=False).agg({"OEE": "mean", "Rejected Qty": "sum"})
    a, b = st.columns(2)
    show(px.pie(by_shift, names="Shift", values="Rejected Qty", hole=0.5, title="Rejected parts by shift"), a)
    fig = px.bar(by_shift, x="Shift", y="OEE", title="OEE by shift")
    fig.update_yaxes(tickformat=".0%")
    show(fig, b)
    heat = df.groupby("Shift")[loss_cols].sum().T
    heat.index = heat.index.str.replace(" (min)", "", regex=False)
    show(px.imshow(heat, text_auto=True, aspect="auto", color_continuous_scale="Reds",
                   title="Loss minutes by shift", height=520))
