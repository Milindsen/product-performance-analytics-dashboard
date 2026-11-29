"""Build reproducible telemetry from the four original CSVs."""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from src.data_loader import CSVDataSource, DATA_DIR


def build(source):
    users, events, orders, products = [source.load(t) for t in ("users", "events", "orders", "products")]
    rng = np.random.default_rng(42)
    accounts = users.set_index("user_id")
    signup = events.query("event_type == 'signup'").set_index("session_id").user_id
    events["user_id"] = events.user_id.fillna(events.session_id.map(signup)).fillna(-events.session_id).astype(int)
    methods = dict(zip(users.user_id, rng.choice(["OTP", "Truecaller"], len(users))))
    carts = set(events.loc[events.event_type.eq("add_to_cart"), "user_id"])
    order_lines = orders.drop_duplicates("order_id")
    purchases = {(r.user_id, r.order_date): r.product_id for r in order_lines.itertuples()}
    categories = products.set_index("product_id").category.to_dict()
    rows = []
    for r in events.sort_values(["session_id", "event_time", "event_id"]).itertuples():
        uid, sid, t = r.user_id, r.session_id, r.event_time
        method = methods.get(uid, "Unselected")
        device = accounts.at[uid, "device"] if uid > 0 else rng.choice(["mobile", "desktop", "tablet"])
        segment = "Account" if uid > 0 else "Anonymous"
        def emit(name, screen, offset=0, product=None, element=None):
            x, y = (np.clip(rng.normal([.53, .72], [.18, .12]), 0, 1) if element else (None, None))
            rows.append((uid, sid, t + pd.Timedelta(seconds=offset), name, screen, method, device,
                         product, "click" if element else None, element, x, y, r.channel, segment,
                         categories.get(product), r.event_id))
        if r.event_type == "visit":
            emit("visit", "Home")
            if uid < 0 and rng.random() < .32:
                emit("browse", "Home", 9, element="browse_catalog")
            if (uid, t) in purchases:
                product = purchases[uid, t]
                for i, (name, screen) in enumerate(CART_PATH):
                    emit(name, screen, i + 1, product, name)
        elif r.event_type == "signup":
            emit("signup", "Signup", 1)
            emit("login_started", "Login", 2)
            emit("login_method_selected", "Login", 4, element=method)
            otp = method == "OTP"
            if otp:
                emit("otp_requested", "Login", 6)
            end = int(rng.integers(18, 65) if otp else rng.integers(8, 24))
            success = uid in carts or rng.random() < (.71 if otp else .86)
            if success:
                emit("otp_verified" if otp else "truecaller_auth_success", "Login", end)
                emit("login_success", "Login", end + 1)
                emit("product_view", "Product", end + 3, rng.choice(products.product_id))
            else:
                emit(rng.choice(["login_failed", "login_abandoned"]), "Login", end)
        elif r.event_type == "add_to_cart":
            emit("add_to_cart", "Cart", product=None, element="add_to_cart")
        elif r.event_type == "purchase":
            emit("purchase", "Confirmation", product=purchases[uid, t])
    columns = ["user_id","session_id","event_timestamp","event_name","screen_name","login_method",
               "device_type","product_id","interaction_type","element_id","x_coordinate","y_coordinate",
               "acquisition_channel","user_segment","category","source_event_id"]
    df = pd.DataFrame(rows, columns=columns)
    bought = df.query("event_name == 'purchase'").set_index("session_id").product_id
    extra = []
    for idx, row in df[df.event_name.eq("add_to_cart") & df.product_id.isna()].iterrows():
        sid = row.session_id
        product = bought.get(sid, rng.choice(products.product_id))
        df.loc[idx, ["product_id","category"]] = [product, categories[product]]
        if sid in bought.index or rng.random() < .69:
            for offset, (name, screen) in enumerate(CART_PATH[1:3], 1):
                if offset == 2 and sid not in bought.index and rng.random() > .73:
                    break
                extra.append(dict(row, event_name=name, screen_name=screen, product_id=product,
                                  category=categories[product], element_id=name,
                                  event_timestamp=row.event_timestamp + pd.Timedelta(seconds=offset*10)))
    df = pd.concat([df, pd.DataFrame(extra)], ignore_index=True)
    df = df.sort_values(["event_timestamp","source_event_id"], kind="stable").reset_index(drop=True)
    df.insert(0, "event_id", df.index + 1)
    validate(df)
    return df


CART_PATH = [("add_to_cart","Cart"), ("checkout","Checkout"), ("payment","Payment"), ("purchase","Confirmation")]


def validate(df):
    if df.event_id.duplicated().any() or df.duplicated(["session_id","event_timestamp","event_name"]).any():
        raise ValueError("Duplicate telemetry event")
    if pd.to_datetime(df.event_timestamp, errors="coerce").isna().any():
        raise ValueError("Invalid timestamp")
    if df.groupby("session_id").user_id.nunique().gt(1).any():
        raise ValueError("Session links multiple users")
    clicks = df[df.interaction_type.notna()]
    if not all(clicks[c].between(0, 1).all() for c in ["x_coordinate","y_coordinate"]):
        raise ValueError("Interaction outside normalized screen")


def write_database(path=DATA_DIR / "performance.sqlite"):
    df = build(CSVDataSource())
    temporary = Path(path).with_suffix(".building")
    with sqlite3.connect(temporary) as conn:
        df.to_sql("telemetry", conn, index=False, if_exists="replace")
        conn.execute("CREATE UNIQUE INDEX event_key ON telemetry(event_id)")
    conn.close()
    temporary.replace(path)


if __name__ == "__main__":
    write_database()
