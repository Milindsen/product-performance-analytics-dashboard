# Product Performance Analytics Dashboard

A Streamlit application for exploring **simulated e-commerce journeys**. The landing page connects eight reports to one observation window and four segment selectors. The sidebar also provides the seven original business reports, with their original definitions and controls.

![Product performance overview](screenshots/performance-overview.png)

## Run locally

Use Python 3.12. From the repository root on Windows:

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m streamlit run app.py
~~~

On macOS or Linux use python3.12 to create the environment and .venv/bin/python for subsequent commands. The committed SQLite file is ready to use. To reproduce it from the four upstream CSV files, stop the server and run the following with your environment active:

~~~sh
python -m src.telemetry
python -m pytest
~~~

## Explore the dashboard

Select a date range, device, acquisition channel, account/anonymous segment and login-method cohort. An empty multiselect includes every value. For example, pick mobile and OTP, then compare Login and Funnel. The login denominator starts at authentication attempts. The product funnel starts at acquisition visits, so the two rates answer different questions.

For Gemini, set GEMINI_API_KEY in the environment that starts Streamlit. Optionally set GEMINI_MODEL to a generateContent-capable model available to your account (default gemini-2.5-flash). Only the question and filtered aggregate findings go to Google when you press Answer. Gemini chooses evidence records; Python renders every number, interpretation and investigation. Invalid responses, network failures and missing credentials activate the local summary.

## Design and evidence

- [Architecture, upstream audit and requirement mapping](docs/IMPLEMENTATION.md)
- [Data dictionary, metric definitions and simulation limits](docs/METRICS.md)
- [Test results](docs/TEST_RESULTS.md)
- [Dashboard screenshots](screenshots/)
- [Original README](docs/UPSTREAM_README.md)

## Attribution

Derived from [sheikarzuman/product-analytics-dashboard](https://github.com/sheikarzuman/product-analytics-dashboard), commit 22cc816b4d29f18089d8d47ae5b62ce72732f438. The original code, input data, licence and Git history are included. Copyright (c) 2026 Siddhiq. See [LICENSE](LICENSE).
