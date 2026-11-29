import numpy as np
import pandas as pd
import pytest

from src import performance as m
from src.advisor import answer
from src.telemetry import validate


def journey(names, seconds, uid=1, sid=1):
    return pd.DataFrame(dict(event_id=range(1,len(names)+1), event_name=names,
        event_timestamp=pd.Timestamp("2026-01-01")+pd.to_timedelta(seconds,unit="s"),
        user_id=uid,session_id=sid,screen_name="Login",login_method="OTP",
        device_type="mobile",acquisition_channel="email",user_segment="Account"))


def test_order_and_cart():
    good = journey(m.FUNNEL,range(7))
    early = journey(["purchase","visit","signup","login_success","product_view","add_to_cart","checkout"],
                    range(7),2,2)
    result = m.ordered(pd.concat([early,good]).sample(frac=1,random_state=42))
    assert result.reached.tolist() == [2,2,2,2,2,2,1]
    assert result.iloc[-1]["drop-off %"] == 50
    cart = m.ordered(journey(m.CART,range(4)),m.CART,"session_id")
    assert cart.iloc[-1]["overall %"] == 100
    assert m.ordered(journey(["visit","signup"],[0,0])).reached.iloc[1] == 0


def test_filters_and_session_boundaries():
    df = journey(["visit","signup","browse"],[0,10,86400])
    df["screen_name"] = ["Home","Login","Login"]
    dims = dict(device_type=["mobile"],acquisition_channel=["email"],user_segment=["Account"],login_method=["OTP"])
    selected = m.select(df,"2026-01-01","2026-01-01",dims)
    assert len(selected)==2
    assert m.select(df,"2026-01-01","2026-01-01",dict(dims,device_type=["desktop"])).empty
    table,screens = m.sessions(selected)
    assert table.iloc[0].seconds == 10 and table.iloc[0].screen_views == 2
    assert screens.loc["Login","exit %"] == 100 and screens.loc["Home","exit %"] == 0
    assert m.sessions(selected.head(1))[0].iloc[0].seconds == 0


def test_attempt_outcomes():
    frames = [journey(["login_started",terminal],[0,delay],i,i) for i,(terminal,delay) in
              enumerate([("login_success",17),("login_failed",22),("login_abandoned",45)],1)]
    frames.append(journey(["login_started"],[0],4,4))
    r = m.logins(pd.concat(frames)).iloc[0]
    assert list(r[["attempts","successes","conversion %","failure %","abandonment %","open attempts","mean success seconds"]]) == [4,1,25,25,25,1,17]


def test_retention_eligibility():
    df = pd.concat([journey(["signup","visit","visit"],[0,7*86400,7*86400+2]),
                    journey(["signup"],[0],2,2),journey(["signup"],[6*86400],3,3)])
    result = m.retention(df,"2026-01-08",m.WINDOWS).set_index("interval")
    assert list(result.loc["D7",["eligible","returned","retention %"]]) == [2,1,50]
    assert "D30" not in result.index


def test_coordinate_edges_and_validation():
    df = journey(["visit","signup"],[0,1]).assign(interaction_type="click",x_coordinate=[0,1],y_coordinate=[0,1])
    grid = m.heatmap(df)
    assert grid[0,0] == grid[-1,-1] == 1 and grid.sum() == 2
    validate(df)
    for bad in [pd.concat([df,df]),df.assign(event_timestamp="invalid"),df.assign(x_coordinate=np.inf)]:
        with pytest.raises(ValueError):
            validate(bad)


def test_local_assistant(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    records = [("Cart abandonment 50%","Checkout friction","Inspect checkout","Conversion"),
               ("OTP login 80%","Authentication","Inspect delivery","Login")]
    mode,result = answer("OTP login",records)
    assert mode.startswith("Local") and result[0]==records[1]


@pytest.mark.parametrize("selection,expected", [("[1]","Gemini"),("[999]","Local"),('["invented 99%"]',"Local")])
def test_gemini_accepts_only_existing_evidence(monkeypatch,selection,expected):
    import io
    import json
    from src import advisor
    records = [("Login 50%","Mixed outcomes","Inspect timing","Conversion"),
               ("Cart 25%","Lost carts","Inspect checkout","Purchases")]
    monkeypatch.setenv("GEMINI_API_KEY","test")
    def respond(req,timeout):
        assert "Cart 25%" in req.data.decode()
        body = {"candidates":[{"content":{"parts":[{"text":selection}]}}]}
        return io.BytesIO(json.dumps(body).encode())
    monkeypatch.setattr(advisor.request,"urlopen",respond)
    mode, result = answer("Checkout",records)
    assert mode.startswith(expected) and all(row in records for row in result)


def test_shipped_database_matches_source_orders():
    from src.data_loader import CSVDataSource, SQLiteDataSource, DATA_DIR
    events = SQLiteDataSource(DATA_DIR/"performance.sqlite").load("telemetry")
    orders = CSVDataSource().load("orders").drop_duplicates("order_id")
    validate(events)
    observed = events.loc[events.event_name.eq("purchase")].groupby("user_id").size()
    pd.testing.assert_series_equal(observed,orders.groupby("user_id").size())
