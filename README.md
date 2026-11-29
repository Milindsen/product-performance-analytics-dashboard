# Fieldnote · Product analytics

[Open the live dashboard](https://fieldnote-product-analytics.vercel.app/)

Fieldnote is an interactive product analytics workspace for a **simulated commerce dataset**. Explore the ordered acquisition funnel, compare OTP and Truecaller, investigate cart losses, inspect retention and screen exits, and see which touchpoints were instrumented. All eight reports use the same active cohort filters. The reference archive presents the original full-period business reports.

![Fieldnote product overview](screenshots/fieldnote-overview-1440.png)

## Run the web edition

~~~sh
python tools/serve_web.py
~~~

Open http://127.0.0.1:8502. The web edition uses the committed SQLite database, the Python standard library and browser-native charts. It runs independently of Streamlit. The assistant ranks calculated evidence locally by default.

## Hosting and verification

The public frontend and its read-only Python function run in the same Vercel project. To prepare source for deployment, run python tools/stage_web.py with an empty directory outside the checkout as its argument. Deploy that directory to Vercel using the Other framework preset. This copies the web source, synthetic database and MIT license, and omits account credentials and the Streamlit environment. The private GitHub repository and public site have independent visibility. See the [design brief](docs/DESIGN_BRIEF.md) and [verification results](docs/FIELDNOTE_QA.md).

## Run the original Streamlit workspace locally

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

