"""Read-only, dependency-free aggregation over the original SQLite event dataset."""
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from statistics import median

DATABASE = Path(__file__).resolve().parents[1] / "data" / "performance.sqlite"
DIMENSIONS = {"device":"device_type","channel":"acquisition_channel","segment":"user_segment","method":"login_method"}
FUNNEL = ("visit","signup","login_success","product_view","add_to_cart","checkout","purchase")
CART = ("add_to_cart","checkout","payment","purchase")
WINDOWS = (("D1",1,1),("D7",7,7),("D30",30,30),("Week 1",7,13),("Week 2",14,20),
           ("Month 1",30,59),("Month 2",60,89))
# Screens on which the source simulator emits click instrumentation (see src/telemetry.py).
TRACKED = frozenset(("Home","Cart","Checkout","Payment","Confirmation","Login"))


def db():
    return sqlite3.connect(DATABASE.as_uri()+"?mode=ro&immutable=1",uri=True)


@lru_cache(maxsize=1)
def metadata():
    with closing(db()) as conn:
        start,end = conn.execute("SELECT min(event_timestamp),max(event_timestamp) FROM telemetry").fetchone()
        result = {"start":start[:10],"end":end[:10]}
        for name, column in {**DIMENSIONS,"screen":"screen_name"}.items():
            result[name] = [r[0] for r in conn.execute(f"SELECT DISTINCT {column} FROM telemetry ORDER BY 1")]
        return result


def parse(params):
    meta = metadata()
    allowed = {*DIMENSIONS,"report","screen","start","end","question"}
    if params.keys()-allowed:
        raise ValueError("Unsupported filter.")
    def scalar(key, default):
        value = params.get(key,default)
        if isinstance(value,list) and len(value)==1:
            value = value[0]
        if not isinstance(value,str):
            raise ValueError(f"Invalid {key}.")
        return value
    report = scalar("report","overview")
    if report not in {"overview","login","funnel","cart","retention","sessions","touchpoints","assistant"}:
        raise ValueError("Unknown report.")
    start, end = scalar("start",meta["start"]),scalar("end",meta["end"])
    try:
        d1, d2 = date.fromisoformat(start),date.fromisoformat(end)
        if d1.isoformat()!=start or d2.isoformat()!=end or d1>d2 or d2.year==9999:
            raise ValueError
    except ValueError:
        raise ValueError("Choose an inclusive date range in YYYY-MM-DD format.") from None
    selection = {}
    for name in DIMENSIONS:
        values = params.get(name,[])
        if isinstance(values,str):
            values = [values]
        if not isinstance(values,list) or any(not isinstance(v,str) or v not in meta[name] for v in values):
            raise ValueError(f"Unknown {name} option.")
        selection[name] = tuple(sorted(set(values)))
    screen = scalar("screen","Home")
    if screen not in meta["screen"]:
        raise ValueError("Unknown screen.")
    question = scalar("question","").strip()
    if len(question)>450:
        raise ValueError("Questions may contain up to 450 characters.")
    return report,start,end,tuple(selection.values()),screen,question


def pct(n,d):
    return 100*n/d if d else None


def remaining(rate):
    return None if rate is None else 100-rate


class Ordered:
    def __init__(self,steps):
        self.steps = steps
        self.state = {}
        self.counts = [0]*len(steps)

    def observe(self,key,stamp,event):
        i,last = self.state.get(key,(0,""))
        if i<len(self.steps) and event==self.steps[i] and stamp>last:
            self.counts[i] += 1
            self.state[key] = i+1,stamp

    def rows(self):
        rows = []
        for i,(name,count) in enumerate(zip(self.steps,self.counts)):
            previous = self.counts[i-1] if i else None
            conversion = pct(count,previous)
            rows.append(dict(stage=name,reached=count,lost=previous-count if i else None,
                             conversion=conversion,dropoff=remaining(conversion),overall=pct(count,self.counts[0])))
        return rows


def login_summary(attempts):
    totals = defaultdict(Counter)
    for method, start, outcome, stop in attempts.values():
        acc = totals[method]
        acc["attempts"] += 1
        acc[outcome] += 1
        if outcome=="login_success":
            acc["seconds"] += (stop-start).total_seconds()
    rows = []
    for method,acc in sorted(totals.items()):
        n,success = acc["attempts"],acc["login_success"]
        rows.append(dict(method=method,attempts=n,successes=success,conversion=pct(success,n),
                         failure=pct(acc["login_failed"],n),abandonment=pct(acc["login_abandoned"],n),
                         open=acc["open"],mean_seconds=acc["seconds"]/success if success else None))
    return rows


def retention_summary(signups,activity,end):
    results = defaultdict(Counter)
    for uid, day in signups.items():
        ages = {active-day for active in activity[uid]}
        for label, low, high in WINDOWS:
            if end-day>=high:
                acc = results[date.fromordinal(day).isoformat()[:7],label]
                acc["eligible"] += 1
                if any(low<=age<=high for age in ages):
                    acc["returned"] += 1
    return [dict(month=month,interval=label,eligible=acc["eligible"],returned=acc["returned"],
                 rate=pct(acc["returned"],acc["eligible"])) for (month,label),acc in sorted(results.items())]


def session_summary(states,screen_views,screen_sessions,num_users):
    durations = [(last-first).total_seconds() for first,last,_,_ in states.values()]
    exits = Counter(screen for _,_,screen,_ in states.values())
    screens = [dict(screen=name,views=count,sessions=len(screen_sessions[name]),exits=exits[name],
                    exit_rate=pct(exits[name],len(screen_sessions[name]))) for name,count in sorted(screen_views.items())]
    sizes = [0]*9
    bounds = (0,1,10,30,60,120,300,900,1800)
    from bisect import bisect_right
    for duration in durations:
        sizes[bisect_right(bounds,duration)-1] += 1
    hist = [dict(min=low,max=bounds[i+1] if i+1<len(bounds) else None,count=sizes[i]) for i,low in enumerate(bounds)]
    n = len(states)
    return dict(kpis=dict(mean_seconds=sum(durations)/n if n else None,
                          median_seconds=median(durations) if n else None,
                          per_user=n/num_users if num_users else None,views_per_session=sum(screen_views.values())/n if n else None,
                          single_event=sum(count==1 for _,_,_,count in states.values())),screens=screens,histogram=hist)


@lru_cache(maxsize=16)
def aggregate(start,end,dimensions):
    clauses = ["event_timestamp>=?","event_timestamp<?"]
    args = [start,(date.fromisoformat(end)+timedelta(days=1)).isoformat()]
    for column,values in zip(DIMENSIONS.values(),dimensions):
        if values:
            clauses.append(f"{column} IN ({','.join('?' for _ in values)})")
            args.extend(values)
    sql = """SELECT user_id,session_id,event_timestamp,event_name,screen_name,login_method,device_type,
             category,interaction_type,element_id,x_coordinate,y_coordinate FROM telemetry WHERE """
    visits, carts = Ordered(FUNNEL), Ordered(CART)
    segmented = defaultdict(lambda:Ordered(CART))
    signups, states, attempts = {}, {}, {}
    users, accounts = set(), set()
    daily, daily_accounts, active_days = defaultdict(set),defaultdict(set),defaultdict(set)
    screen_views, click_counts, element_counts = Counter(),Counter(),defaultdict(Counter)
    screen_sessions = defaultdict(set)
    grids = defaultdict(lambda:[[0]*10 for _ in range(10)])
    purchases = 0
    with closing(db()) as conn:
        global_signup = dict(conn.execute("SELECT user_id,substr(event_timestamp,1,10) FROM telemetry WHERE event_name='signup'"))
        rows = conn.execute(sql+" AND ".join(clauses)+" ORDER BY event_timestamp,event_id",args)
        for uid,sid,stamp,event,screen,method,device,category,interaction,element,x,y in rows:
            when = datetime.fromisoformat(stamp)
            day = stamp[:10]
            users.add(uid)
            daily[day].add(uid)
            if uid>0:
                accounts.add(uid)
                active_days[uid].add(when.toordinal())
                status = "New" if global_signup.get(uid)==day else "Returning"
                daily_accounts[day,status].add(uid)
            if event=="signup":
                signups[uid] = when.toordinal()
            visits.observe(uid,stamp,event)
            if event in CART:
                carts.observe(sid,stamp,event)
                if category:
                    segmented[device,category].observe(sid,stamp,event)
            purchases += event=="purchase"
            if event=="login_started":
                attempts[sid] = [method,when,"open",None]
            elif event in ("login_success","login_failed","login_abandoned") and sid in attempts:
                attempts[sid][2:] = [event,when]
            previous = states.get(sid)
            if previous is None or previous[2]!=screen:
                screen_views[screen] += 1
                screen_sessions[screen].add(sid)
            states[sid] = (previous[0] if previous else when,when,screen,previous[3]+1 if previous else 1)
            if interaction=="click":
                click_counts[screen] += 1
                element_counts[screen][element] += 1
                grids[screen][min(9,int(y*10))][min(9,int(x*10))] += 1

    funnel,cart = visits.rows(),carts.rows()
    login = login_summary(attempts)
    session = session_summary(states,screen_views,screen_sessions,len(users))
    retained = retention_summary(signups,active_days,date.fromisoformat(end).toordinal())
    d7 = [r for r in retained if r["interval"]=="D7"]
    kpis = dict(users=len(users),active=len(accounts),sessions=len(states),mean_seconds=session["kpis"]["mean_seconds"],
                conversion=funnel[-1]["overall"],cart_abandonment=remaining(cart[-1]["overall"]),
                login_success=pct(sum(r["successes"] for r in login),len(attempts)),purchases=purchases,
                retention=pct(sum(r["returned"] for r in d7),sum(r["eligible"] for r in d7)))
    segments = [dict(device=device,category=category,carts=seq.counts[0],abandonment=remaining(pct(seq.counts[-1],seq.counts[0])))
                for (device,category),seq in sorted(segmented.items()) if seq.counts[0]]
    touch_screens = [dict(screen=r["screen"],views=r["views"],clicks=click_counts[r["screen"]],
                         tracked=r["screen"] in TRACKED,clicks_per_view=click_counts[r["screen"]]/r["views"])
                     for r in session["screens"]]
    return {
        "overview":{"kpis":kpis,"stages":funnel,"daily":[dict(date=d,users=len(v)) for d,v in sorted(daily.items())]},
        "funnel":{"stages":funnel},"login":{"rows":login},
        "cart":{"stages":cart,"segments":segments,"abandonment":{
            key:remaining(pct(carts.counts[-1],carts.counts[i])) for i,key in enumerate(("cart","checkout","payment"))}},
        "retention":{"cohorts":retained,"daily":[dict(date=d,status=s,users=len(v)) for (d,s),v in sorted(daily_accounts.items())]},
        "sessions":session,"touchpoints":{"screens":touch_screens,"grids":dict(grids),
            "elements":{name:[dict(element=e,clicks=c) for e,c in counts.most_common()] for name,counts in element_counts.items()}}
    }


def findings(reports):
    rows = []
    def add(observation,interpretation,action,monitor):
        rows.append(dict(observation=observation,interpretation=interpretation,action=action,monitor=monitor))
    for key in ("funnel","cart"):
        peak = max(reports[key]["stages"][1:],key=lambda s:s["lost"])
        if peak["lost"]:
            add(f"{key.title()}: {peak['lost']:,} lost before {peak['stage']} ({peak['dropoff']:.1f}%).",
                "Largest stage loss by count in this selection.",f"Inspect the step before {peak['stage']}.","Stage conversion and subsequent purchases.")
    login = reports["login"]["rows"]
    if len(login)>1:
        best, other = sorted(login,key=lambda r:-r["conversion"])[:2]
        add(f"{best['method']} login conversion was {best['conversion']:.1f}% versus {other['conversion']:.1f}% for {other['method']}.",
            "Method cohorts contain different simulated accounts.","Compare the methods within device and acquisition channel.","Login conversion per attempt.")
    for r in login:
        add(f"{r['method']} login: {r['successes']:,} of {r['attempts']:,} attempts succeeded; {r['abandonment']:.1f}% abandoned.",
            "Each attempt is associated with one authentication method.","Inspect authentication and verification latency.","Method-specific login conversion and abandonment.")
    screens = reports["sessions"]["screens"]
    if screens:
        r = max(screens,key=lambda s:(s["exit_rate"],s["sessions"]))
        add(f"{r['screen']}: {r['exits']:,} exits across {r['sessions']:,} visiting sessions ({r['exit_rate']:.1f}%).",
            "Highest observed screen exit rate. A completion screen may be an expected exit.",
            "Inspect whether the screen offers a useful next action.","Exit rate and onward navigation.")
    d7 = [r for r in reports["retention"]["cohorts"] if r["interval"]=="D7"]
    if d7:
        r = d7[-1]
        comparison = f" Previous cohort: {d7[-2]['rate']:.1f}%." if len(d7)>1 else ""
        add(f"D7 retention for {r['month']}: {r['rate']:.1f}% of {r['eligible']:,} eligible accounts."+comparison,
            "Exact-day returns measure repeat engagement.","Examine onboarding and the first reason to return.","Mature-cohort D7 retention.")
    for r in reports["touchpoints"]["screens"]:
        if r["tracked"] and r["clicks_per_view"]<0.4:
            add(f"{r['screen']}: {r['clicks_per_view']:.2f} tracked clicks per screen view.",
                "The instrumented screen receives relatively few clicks per view.","Review the placement of its primary action.","Clicks per view and onward conversion.")
    return rows


def dashboard(params,allow_question=False):
    from src.advisor import answer
    section,start,end,dims,screen,question = parse(params)
    if question and (not allow_question or section!="assistant"):
        raise ValueError("Submit questions to the assistant using POST.")
    reports = aggregate(start,end,dims)
    if section=="touchpoints":
        touch = reports[section]
        data = dict(screens=touch["screens"],screen=screen,tracked=screen in TRACKED,
                    grid=touch["grids"].get(screen,[[0]*10 for _ in range(10)]),elements=touch["elements"].get(screen,[]))
    elif section=="assistant":
        rows = findings(reports)
        mode = "local"
        if question:
            keys = ("observation","interpretation","action","monitor")
            label, selected = answer(question,[tuple(r[k] for k in keys) for r in rows])
            mode = "gemini" if label.startswith("Gemini") else "local"
            rows = [dict(zip(keys,record)) for record in selected]
        data = dict(mode=mode,findings=rows)
    else:
        data = reports[section]
    return dict(report=section,filters=metadata(),selection=dict(start=start,end=end,**dict(zip(DIMENSIONS,dims))),
                empty=reports["overview"]["kpis"]["users"]==0,data=data,synthetic=True)
