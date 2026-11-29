"""Gemini selects evidence and investigation suggestions from validated options."""
import json
import os
import re
from urllib import request


def answer(question, findings):
    words = set(re.findall(r"\w+", question.lower()))
    ranked = sorted(range(len(findings)), key=lambda i: len(words & set(re.findall(
        r"\w+", " ".join(findings[i]).lower()))), reverse=True)
    selected = ranked[:3]
    mode = "Local evidence summary"
    key = os.getenv("GEMINI_API_KEY")
    if key and findings:
        model = os.getenv("GEMINI_MODEL","gemini-2.5-flash")
        if re.fullmatch(r"[A-Za-z0-9._-]+",model):
            try:
                prompt = ("Answer the question by selecting up to three relevant evidence indices in order. "
                          "Return a JSON array of integer indices only. Each evidence record includes an "
                          "observation, interpretation, investigation, and follow-up metric.\n" +
                          json.dumps({"question":question,"evidence":dict(enumerate(findings))}))
                payload = {"contents":[{"parts":[{"text":prompt}]}],
                           "generationConfig":{"responseMimeType":"application/json"}}
                req = request.Request("https://generativelanguage.googleapis.com/v1beta/models/" + model +
                                      ":generateContent",data=json.dumps(payload).encode(),
                                      headers={"Content-Type":"application/json","x-goog-api-key":key})
                with request.urlopen(req,timeout=15) as response:
                    result = json.load(response)
                ids = json.loads(result["candidates"][0]["content"]["parts"][0]["text"])
                if isinstance(ids,list) and 0 < len(ids) <= 3 and all(type(i) is int and 0 <= i < len(findings) for i in ids):
                    selected = list(dict.fromkeys(ids))
                    mode = "Gemini evidence summary"
            except (OSError, ValueError, KeyError, IndexError, TypeError):
                pass
    return mode, [findings[i] for i in selected]


def evidence(funnel, cart, login, screens, retained, clicks, screen_views):
    rows = []
    def add(observed, problem, action, monitor):
        rows.append((observed,problem,action,monitor))
    for label, stages in [("Product funnel",funnel),("Cart / checkout",cart)]:
        valid = stages.dropna(subset=["lost"])
        if not valid.empty and valid.lost.max() > 0:
            r = valid.loc[valid.lost.idxmax()]
            add(f"{label}: {int(r.lost):,} lost before {r.stage} ({r['drop-off %']:.1f}%).",
                "Largest stage loss by count in this selection.",
                f"Inspect journeys immediately before {r.stage} and test one simplification.",
                f"Conversion to {r.stage} and subsequent purchase.")
    if len(login) == 2:
        best, other = login.sort_values("conversion %",ascending=False).to_dict("records")
        gap = best["conversion %"] - other["conversion %"]
        add(f"Login comparison: {best['method']} {best['conversion %']:.1f}% versus {other['method']} {other['conversion %']:.1f}%, a {gap:.1f} percentage-point gap.",
            "Method cohorts include different simulated users.", "Compare methods within the same device and acquisition channel.",
            "Login conversion by method and eligible attempts.")
    if cart.reached.iloc[0] and cart["overall %"].iloc[-1] < 50:
        add(f"Cart abandonment: {100-cart['overall %'].iloc[-1]:.1f}% of {cart.reached.iloc[0]} cart sessions.",
            "More than half of carts ended without a purchase in the window.",
            "Review checkout form length and payment errors before testing a shorter flow.", "Cart-to-purchase conversion.")
    for _, r in login.iterrows():
        add(f"{r.method} login: {int(r.successes)} of {int(r.attempts)} succeeded ({r['conversion %']:.1f}%); "
            f"{r['abandonment %']:.1f}% abandoned.", "Login outcomes vary with the selected population.",
            "Review delivery and verification delays." if r.method == "OTP" else "Inspect consent and authentication failures.",
            "Method-specific login conversion and abandonment.")
    if not screens.empty:
        r = screens.sort_values(["exit %","sessions"],ascending=False).iloc[0]
        add(f"{r.name}: {int(r.exits)} exits across {int(r.sessions)} visiting sessions ({r['exit %']:.1f}%).",
            "Highest observed screen exit rate. Completion screens can be expected exits.",
            "Check whether the screen offers an appropriate next action.", "Screen exit rate and onward navigation.")
    d7 = retained[retained.interval.eq("D7")].sort_values("signup month")
    if len(d7):
        recent = d7.iloc[-1]
        trend = (f" Previous cohort: {d7.iloc[-2]['retention %']:.1f}%." if len(d7)>1 else "")
        add(f"D7 retention for {recent['signup month']}: {recent['retention %']:.1f}% of {int(recent.eligible)} eligible accounts."+trend,
            "Exact-day return measures repeat engagement.", "Compare onboarding and the first repeat-use opportunity.",
            "D7 retention by mature signup cohort.")
    for screen, element in [("Home","browse_catalog"),("Cart","add_to_cart")]:
        if screen in screen_views.index:
            reach = clicks.loc[clicks.element_id.eq(element),"session_id"].nunique()/screen_views.at[screen,"sessions"]
            if reach < .4:
                add(f"{element}: {100*reach:.1f}% of {screen} sessions clicked.",
                    "The CTA reached fewer than 40% of visiting sessions.", "Test CTA visibility and placement.",
                    "CTA click reach and downstream conversion.")
    return rows
