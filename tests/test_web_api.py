"""Check the hosted aggregate API against the original Pandas calculations."""
import numpy as np
import pandas as pd
import pytest

from src import performance as m
from src.data_loader import SQLiteDataSource
from src.web_metrics import DATABASE, dashboard, metadata


@pytest.fixture(scope="module")
def events():
    df = SQLiteDataSource(DATABASE).load("telemetry")
    df["event_timestamp"] = pd.to_datetime(df.event_timestamp)
    return df


@pytest.mark.parametrize("params", [
    {},
    dict(start="2026-02-01",end="2026-04-30",device=["mobile"],channel=["email","organic"],
         method=["OTP"],segment=["Account"]),
])
def test_parity(events,params):
    meta = metadata()
    end = params.get("end",meta["end"])
    dims = {"device_type":params.get("device"),"acquisition_channel":params.get("channel"),
            "login_method":params.get("method"),"user_segment":params.get("segment")}
    df = m.select(events,params.get("start",meta["start"]),end,dims)
    def report(section,**extra):
        return dashboard(dict(params,report=section,**extra))["data"]
    kpis = report("overview")["kpis"]
    assert (kpis["users"],kpis["active"],kpis["sessions"],kpis["purchases"]) == (
        df.user_id.nunique(),df.loc[df.user_id.gt(0),"user_id"].nunique(),df.session_id.nunique(),df.event_name.eq("purchase").sum())
    for dims in [("funnel",m.FUNNEL,"user_id"),("cart",m.CART,"session_id")]:
        section,steps,key = dims
        rows = report(section)["stages"]
        reference = m.ordered(df,steps,key)
        assert [r["reached"] for r in rows] == reference.reached.tolist()
        assert [r["conversion"] for r in rows[1:]] == pytest.approx(reference["step conversion %"].iloc[1:].tolist())
    for actual,(_,expected) in zip(report("login")["rows"],m.logins(df).iterrows(),strict=True):
        assert actual["method"] == expected["method"]
        for field,col in [("successes","successes"),("attempts","attempts"),("open","open attempts"),
                          ("mean_seconds","mean success seconds"),("abandonment","abandonment %"),("failure","failure %")]:
            assert actual[field] == pytest.approx(expected[col])
    table,screens = m.sessions(df)
    session = report("sessions")
    assert sum(b["count"] for b in session["histogram"]) == len(table)
    assert session["kpis"]["mean_seconds"] == pytest.approx(table.seconds.mean())
    assert session["kpis"]["median_seconds"] == pytest.approx(table.seconds.median())
    assert session["kpis"]["views_per_session"] == pytest.approx(table.screen_views.mean())
    for r in session["screens"]:
        expected = screens.loc[r["screen"]]
        for key,col in [("exit_rate","exit %"),("views","views"),("exits","exits"),("sessions","sessions")]:
            assert r[key] == pytest.approx(expected[col])
        clicks = df[df.interaction_type.eq("click") & df.screen_name.eq(r["screen"])]
        touch = report("touchpoints",screen=r["screen"])
        np.testing.assert_array_equal(touch["grid"],m.heatmap(clicks))
    reference = m.retention(df,end,m.WINDOWS)
    expected = {(r["signup month"],r["interval"]):(r["eligible"],r["returned"]) for _,r in reference.iterrows()}
    actual = {(r["month"],r["interval"]):(r["eligible"],r["returned"]) for r in report("retention")["cohorts"]}
    assert actual==expected
    assert report("assistant")["findings"]


def test_empty_invalid_and_untracked():
    response = dashboard({"start":"2027-01-01","end":"2027-02-01"})
    assert response["empty"]
    assert response["data"]["kpis"]["conversion"] is None
    assert response["data"]["kpis"]["users"]==0
    for params in [{"report":"raw"},{"device":["mobile' OR 1=1"]},{"start":"2026-04-31"},{"end":["x","y"]},
                   {"method":{}},{"screen":"secret"},{"question":"foo"},{"raw":"true"}]:
        with pytest.raises(ValueError):
            dashboard(params)
    assert dashboard({"report":"touchpoints","screen":"Signup"})["data"]["tracked"] is False


def test_assistant_uses_report_evidence(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    all_rows = dashboard({"report":"assistant"})["data"]["findings"]
    reply = dashboard({"report":"assistant","question":"OTP login conversion"},allow_question=True)
    assert reply["data"]["mode"]=="local"
    assert 0<len(reply["data"]["findings"])<=3
    assert all(row in all_rows for row in reply["data"]["findings"])
