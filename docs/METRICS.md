# Data and metric definitions

All tables describe a simulation. The four CSVs retain the upstream schema. Users holds one registered account per user_id, products one catalog item per product_id, orders one line per order/product, and events one upstream activity per event_id. The SQLite telemetry table holds one enriched event per event_id and includes an index enforcing uniqueness.

| Telemetry field | Meaning |
|---|---|
| event_id, source_event_id | Unique enriched row and originating upstream event |
| user_id, session_id | Positive account ID or negative anonymous visit ID; original session boundary |
| event_timestamp, event_name | Simulation clock (no timezone conversion) and event type |
| device_type, acquisition_channel | Account device or seeded anonymous device; original acquisition source |
| user_segment, login_method | Account/Anonymous and assigned account method cohort; anonymous visits are Unselected |
| product_id, category | Catalog key and category when available; multi-item orders use the first line for event attribution |
| screen_name, element_id, interaction_type | Observed screen and optional clicked element |
| x_coordinate, y_coordinate | Seeded click location from 0 to 1, measured from the top-left corner |

The generator uses seed 42. Signup joins an anonymous acquisition visit through the source session ID. It adds a one-second offset to separate simultaneous source visit/signup events. Each account attempts login once in its signup session. Existing cart users must authenticate successfully so the extension preserves their original commerce history. Repeat-order sessions use the original order timestamp as the seed of a short simulated cart-to-purchase path. The seeded method assignment, click locations and probabilities are modeling choices. The generator produces one purchase per distinct order in the supplied dataset.

## Denominators and observation windows

- Every filter on the performance dashboard applies before calculation. Date selection includes both calendar dates. An event outside the window cannot complete a stage inside it. Incomplete windows may increase observed abandonment. A dash or blank represents an undefined denominator.
- Total users counts distinct observed identities including anonymous visitors. Active accounts counts distinct registered identities with any observed event. Purchase total counts purchase events.
- Product funnel counts each identity once per step. Take the earliest qualifying timestamp strictly later than the previous qualifying step. Journeys may span sessions. Step conversion equals reached / previous reached. Overall conversion equals reached / initial visits. Drop-off count equals previous reached minus reached. Biggest bottleneck uses the largest count lost.
- Cart uses the same ordered rule within session ID. Cart, checkout and payment abandonment equal one minus ordered purchases divided by the respective stage count. The model contains one cart journey per cart session. A product category is assigned to the cart, including abandoned carts.
- Login attempts begin with login_started. Successful, failed and explicitly abandoned shares divide their respective terminal counts by all starts in scope. A missing terminal event leaves the attempt open. Mean completion time uses successful attempts only.
- Retention uses signup calendar day as age zero. D1, D7 and D30 require activity on that exact day. Week 1 covers ages 7–13, week 2 covers 14–20. Month 1 covers ages 30–59, month 2 covers 60–89. Each eligible account contributes once per interval. The denominator includes signups inside the window with the entire interval observable by the selected end date. Cohort rows group by signup month. The headline pools eligible counts across cohorts. Daily new accounts are active on their signup date; returning accounts are active on a later date.
- Sessions follow the original session_id. Duration is the last observed timestamp minus the first within the selected window. Single-event sessions contribute zero. The final observed screen is the exit proxy. Duration is a lower bound when entry or exit is missing. Consecutive events on the same screen count as one view. Exit rate divides sessions ending on a screen by distinct sessions visiting it.
- Touchpoint density counts clicks per normalized grid cell. Element totals count clicks; screen density divides clicks by observed screen views. Zero-count cells are visible. Exposure and screen layouts are simulated, so any proposed placement change needs independent testing.
- Recommendations identify count losses, relative performance or explicit rule thresholds. Compare an experiment or before/after measurements to establish impact.
