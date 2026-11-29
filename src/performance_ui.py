from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

from src import performance as m
from src.advisor import answer, evidence
from src.data_loader import DATA_DIR, SQLiteDataSource


@st.cache_data
def load(path, modified):
    df = SQLiteDataSource(Path(path)).load("telemetry")
    df["event_timestamp"] = pd.to_datetime(df.event_timestamp)
    return df


def cards(pairs):
    for i in range(0,len(pairs),3):
        for column,(label,value) in zip(st.columns(3),pairs[i:i+3]):
            column.metric(label,value)


def fmt(value, unit=""):
    return "—" if pd.isna(value) else f"{value:,.1f}{unit}"


def show():
    st.title("Product performance")
    st.caption("Simulated commerce, authentication and interaction data")
    path = DATA_DIR / "performance.sqlite"
    if not path.exists():
        st.info("Build the event database with python -m src.telemetry, then reload.")
        return
    data = load(str(path),path.stat().st_mtime_ns)
    first, last = data.event_timestamp.min().date(), data.event_timestamp.max().date()
    dates = st.sidebar.date_input("Observation window",(first,last),min_value=first,max_value=last)
    dims = {}
    for label,key in [("Device","device_type"),("Acquisition channel","acquisition_channel"),
                      ("User segment","user_segment"),("Login method cohort","login_method")]:
        dims[key] = st.sidebar.multiselect(label,sorted(data[key].unique()))
    if len(dates) != 2:
        st.info("Choose an end date.")
        return
    df = m.select(data,*dates,dims)
    if df.empty:
        st.info("No events match these filters.")
        return
    funnel,cart = m.ordered(df),m.ordered(df,m.CART,"session_id")
    login = m.logins(df)
    sessions,screens = m.sessions(df)
    retained = m.retention(df,dates[1],m.WINDOWS)
    clicks = df[df.interaction_type.eq("click")]
    findings = evidence(funnel,cart,login,screens,retained,clicks,screens)
    section = st.radio("Report",["Overview","Login","Funnel","Cart","Retention","Sessions","Touchpoints","Assistant"],
                       horizontal=True)
    if section == "Overview":
        accounts = df[df.user_id.gt(0)]
        d7 = retained[retained.interval.eq("D7")]
        cards([("Total users observed",df.user_id.nunique()),("Active accounts",accounts.user_id.nunique()),
               ("Sessions",len(sessions)),("Mean session duration",fmt(sessions.seconds.mean()," s")),
               ("Ordered product conversion",fmt(funnel["overall %"].iloc[-1],"%")),
               ("Cart abandonment",fmt(100-cart["overall %"].iloc[-1],"%")),
               ("Login success",fmt(m.pct(login.successes.sum(),login.attempts.sum()),"%")),
               ("D7 retention",fmt(m.pct(d7.returned.sum(),d7.eligible.sum()),"%")),
               ("Purchases",int(df.event_name.eq("purchase").sum()))])
        daily = df.groupby(df.event_timestamp.dt.date).user_id.nunique()
        st.plotly_chart(px.line(daily,labels={"value":"Users","event_timestamp":"Date"},title="Daily active visitors"))
    elif section == "Login":
        st.dataframe(login,hide_index=True)
        if not login.empty:
            st.plotly_chart(px.bar(login,x="method",y="conversion %",range_y=[0,100]))
            top = login.loc[login["conversion %"].eq(login["conversion %"].max()),"method"]
            st.write("Highest observed conversion: " + ", ".join(top))
    elif section in ["Funnel","Cart"]:
        stages = funnel if section=="Funnel" else cart
        st.plotly_chart(px.funnel(stages,x="reached",y="stage",title="Ordered users" if section=="Funnel" else "Ordered cart sessions"))
        st.dataframe(stages,hide_index=True)
        if stages.lost.max() > 0:
            row = stages.loc[stages.lost.idxmax()]
            st.write(f"Largest count lost before {row.stage}: {int(row.lost):,}.")
        if section=="Cart":
            st.caption("Abandonment measures failure to reach purchase within the selected window.")
            counts = stages.set_index("stage").reached
            cards([(stage+" abandonment",fmt(100-m.pct(counts.purchase,counts[stage]),"%")) for stage in m.CART[:-1]])
            breakdown = []
            for (device,cat),group in df.dropna(subset=["category"]).groupby(["device_type","category"]):
                flow = m.ordered(group,m.CART,"session_id")
                if flow.reached.iloc[0]:
                    breakdown.append({"device":device,"category":cat,"carts":flow.reached.iloc[0],
                                      "cart abandonment %":100-flow["overall %"].iloc[-1]})
            st.dataframe(pd.DataFrame(breakdown),hide_index=True)
    elif section=="Retention":
        st.caption("Signup cohorts within the filter window. Each interval includes accounts with a complete follow-up window.")
        accounts = df[df.user_id.gt(0)].copy()
        first_day = data[data.event_name.eq("signup")].set_index("user_id").event_timestamp.dt.normalize()
        accounts["day"] = accounts.event_timestamp.dt.normalize()
        accounts["status"] = accounts.day.eq(accounts.user_id.map(first_day)).map({True:"New",False:"Returning"})
        daily = accounts.groupby(["day","status"]).user_id.nunique().rename("users").reset_index()
        if not daily.empty:
            st.plotly_chart(px.line(daily,x="day",y="users",color="status",title="Daily account activity"))
        if not retained.empty:
            matrix = retained.pivot(index="signup month",columns="interval",values="retention %")
            st.plotly_chart(px.imshow(matrix.reindex(columns=[w[0] for w in m.WINDOWS]),aspect="auto",range_color=[0,100],
                                      title="Retention by signup month (%)"))
        st.dataframe(retained,hide_index=True)
    elif section=="Sessions":
        cards([("Mean duration",fmt(sessions.seconds.mean()," s")),("Median duration",fmt(sessions.seconds.median()," s")),
               ("Sessions per user",fmt(len(sessions)/df.user_id.nunique())),("Screens per session",fmt(sessions.screen_views.mean())),
               ("Single-event sessions",int(sessions.events.eq(1).sum()))])
        st.plotly_chart(px.histogram(sessions,x="seconds",title="Observed session duration"))
        st.dataframe(screens.sort_values("views",ascending=False))
        st.plotly_chart(px.bar(screens,x=screens.index,y="exits",title="Last observed screen"))
    elif section=="Touchpoints":
        density = screens[["views"]].copy()
        density["clicks"] = clicks.screen_name.value_counts().reindex(density.index,fill_value=0)
        density["clicks per view"] = density.clicks/density.views
        st.dataframe(density)
        screen = st.selectbox("Screen",screens.index)
        selected = clicks[clicks.screen_name.eq(screen)]
        grid = m.heatmap(selected)
        centers = [round((i+.5)/10,2) for i in range(10)]
        st.plotly_chart(px.imshow(grid,x=centers,y=centers,origin="upper",aspect="equal",
                                  labels={"x":"Normalized x","y":"Normalized y","color":"Clicks"},
                                  title=f"{screen} · simulated click density"))
        st.caption(f"Least active cells: {int((grid==grid.min()).sum())} with {grid.min()} clicks each.")
        st.dataframe(selected.element_id.value_counts().rename("clicks"))
    else:
        question = st.text_input("Ask about the selected data",placeholder="Which login method converts better?")
        if st.button("Answer",disabled=not question.strip()):
            mode, result = answer(question,findings)
            st.caption(mode)
            for observation,interpretation,action,monitor in result:
                st.write(observation,interpretation,action,"Monitor:",monitor)
        st.subheader("Optimization recommendations")
        st.dataframe(pd.DataFrame(findings,columns=["Observed metric","Interpretation","Investigate or test","Monitor"]),hide_index=True)
