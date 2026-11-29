# Architecture and feature map

~~~mermaid
flowchart LR
    CSV[Original users, events, orders and products] --> Loader[CSVDataSource]
    Loader --> Legacy[Original metrics and recommendations]
    Legacy --> Pages[Original seven reports]
    Loader --> Builder[Seeded telemetry enrichment and validation]
    Builder --> DB[(SQLite telemetry)]
    DB --> Reader[SQLiteDataSource]
    Reader --> Filters[Date and segment selection]
    Filters --> Metrics[Pure Pandas and NumPy calculations]
    Metrics --> App[Streamlit and Plotly reports]
    Metrics --> Rules[Aggregate findings and investigation rules]
    Rules --> Assistant[Local ranking or Gemini evidence selection]
    Assistant --> App
~~~

| Requirement | Upstream baseline | Extension and entry point |
|---|---|---|
| Executive dashboard | Users, activation, orders and sales | Overview adds sessions, ordered conversion, abandonment, login success and D7 retention with joint filters |
| Login | No authentication telemetry | Login compares synthetic OTP and Truecaller attempts, terminal outcomes and duration |
| Ordered funnel | Four separately counted stages | Funnel enforces seven strictly ordered timestamps per identity |
| Cart | Cart and purchase events | Cart checks checkout and payment progression per session, with device/category breakdown |
| Retention | Weekly cohort, churn and RFM reports | Retention adds exact days, complete follow-up windows, monthly intervals and new/returning daily activity |
| Sessions | Source session IDs | Sessions reports observed duration, transition-based views, last screen and exits |
| Touchpoints | No normalized click locations | Touchpoints includes a fixed 10 by 10 grid with empty cells, element counts and clicks per screen view |
| Gemini | Rule-based recommendations | Assistant selects grounded evidence via Gemini REST or local ranking |
| Dataset and validation | Four seeded CSVs | telemetry.py links existing users, orders and events, checks timestamps, session ownership, duplicates and coordinates |
| Optimization | Channel, product and churn recommendations | advisor.py reports observations, investigation hypotheses and follow-up measures |
| Verification | Nine upstream tests | Extended exact-value tests, browser screenshots and report checks |

The original checkout contains 7,888 registered users, 90,839 event rows, 6,187 order lines and 42 products. The report list in the upstream README says eight pages; the source contains one overview and six detail pages. The original top-of-funnel visit count uses anonymous sessions while later stages count users independently. The upstream event schema has no screen, authentication outcome, checkout, payment or click coordinates. Weekly activity is generated primarily for users who added to cart. Interpret retention and conversion in light of this selection.
