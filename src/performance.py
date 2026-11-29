"""Metrics for the selected observation window. Rates are percentages."""
import numpy as np
import pandas as pd

FUNNEL = ["visit","signup","login_success","product_view","add_to_cart","checkout","purchase"]
CART = ["add_to_cart","checkout","payment","purchase"]


def pct(n, d):
    return 100 * n / d if d else np.nan


def select(df, start, end, dimensions):
    mask = df.event_timestamp.ge(pd.Timestamp(start)) & df.event_timestamp.lt(pd.Timestamp(end) + pd.Timedelta(days=1))
    for key, values in dimensions.items():
        if values:
            mask &= df[key].isin(values)
    return df.loc[mask].sort_values(["event_timestamp","event_id"])


def ordered(df, steps=FUNNEL, identity="user_id"):
    """First eligible occurrence of each step per identity, strictly later in time."""
    counts = []
    reached = None
    for name in steps:
        candidates = df.loc[df.event_name.eq(name), [identity,"event_timestamp"]]
        if reached is not None and reached.empty:
            candidates = candidates.iloc[:0]
        elif reached is not None:
            candidates = candidates[candidates.event_timestamp.gt(candidates[identity].map(reached))]
        reached = candidates.groupby(identity).event_timestamp.min()
        counts.append(len(reached))
    result = pd.DataFrame({"stage":steps,"reached":counts})
    previous = result.reached.shift()
    result["lost"] = previous - result.reached
    result["step conversion %"] = 100 * result.reached / previous.replace(0,np.nan)
    result["drop-off %"] = 100 - result["step conversion %"]
    result["overall %"] = result.reached * pct(1, counts[0])
    return result


def logins(df):
    starts = df[df.event_name.eq("login_started")].set_index("session_id")
    terminal = df[df.event_name.isin(["login_success","login_failed","login_abandoned"])].set_index("session_id")
    attempts = starts[["login_method","event_timestamp"]].join(terminal[["event_name","event_timestamp"]], rsuffix="_end")
    attempts["seconds"] = (attempts.event_timestamp_end - attempts.event_timestamp).dt.total_seconds()
    rows = []
    for method, group in attempts.groupby("login_method"):
        success = group.event_name.eq("login_success")
        failed = group.event_name.eq("login_failed")
        abandoned = group.event_name.eq("login_abandoned")
        rows.append([method,len(group),success.sum(),success.mean()*100,failed.mean()*100,
                     abandoned.mean()*100,group.event_name.isna().sum(),group.loc[success,"seconds"].mean()])
    return pd.DataFrame(rows, columns=["method","attempts","successes","conversion %","failure %",
                                       "abandonment %","open attempts","mean success seconds"])


def sessions(df):
    df = df.sort_values(["event_timestamp","event_id"])
    groups = df.groupby("session_id")
    visits = df.screen_name.ne(groups.screen_name.shift())
    table = groups.agg(user=("user_id","first"),start=("event_timestamp","min"),end=("event_timestamp","max"),
                       last_screen=("screen_name","last"),events=("event_id","size"))
    table["seconds"] = (table.end - table.start).dt.total_seconds()
    table["screen_views"] = visits.groupby(df.session_id).sum()
    screens = df.loc[visits].groupby("screen_name").agg(views=("session_id","size"),sessions=("session_id","nunique"))
    screens["exits"] = table.last_screen.value_counts().reindex(screens.index,fill_value=0)
    screens["exit %"] = 100 * screens.exits / screens.sessions
    return table, screens


def retention(df, end, windows):
    signup = df[df.event_name.eq("signup")].set_index("user_id").event_timestamp.dt.normalize()
    activity = df[["user_id","event_timestamp"]].copy()
    if signup.empty:
        return pd.DataFrame(columns=["signup month","interval","eligible","returned","retention %"])
    activity["age"] = (activity.event_timestamp.dt.normalize() - activity.user_id.map(signup)).dt.days
    rows = []
    for label, low, high in windows:
        eligible = signup[signup + pd.Timedelta(days=high) <= pd.Timestamp(end)]
        returned = activity.loc[activity.age.between(low,high),"user_id"]
        for cohort, dates in eligible.groupby(eligible.dt.to_period("M")):
            rows.append([str(cohort),label,len(dates),dates.index.isin(returned).sum()])
    result = pd.DataFrame(rows,columns=["signup month","interval","eligible","returned"])
    result["retention %"] = 100 * result.returned / result.eligible
    return result


WINDOWS = [("D1",1,1),("D7",7,7),("D30",30,30),("Week 1",7,13),("Week 2",14,20),
           ("Month 1",30,59),("Month 2",60,89)]


def heatmap(clicks):
    edges = np.linspace(0,1,11)
    return np.histogram2d(clicks.y_coordinate,clicks.x_coordinate,bins=(edges,edges))[0].astype(int)

