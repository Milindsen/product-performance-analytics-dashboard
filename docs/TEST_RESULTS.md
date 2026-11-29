# Verification results

Tested locally on Windows with Python 3.12 and the versions in requirements.txt.

- Pytest: 19 passed, 2 warnings. Nine existing tests and ten new test cases. The warnings concern Pandas join suffix deprecation and the intentionally invalid timestamp fixture.
- Regression checks cover strict event ordering, tied timestamps, open attempts, date boundaries and joint filters, single-event sessions, screen exits, retention eligibility, coordinate boundaries, invalid data, and assistant response validation.
- The generated SQLite database contains 164,431 simulated events. Its 3,122 purchase events reconcile per account to the 3,122 distinct orders in the upstream order lines.
- All eight performance reports rendered in a Chromium browser. Their screenshots are in screenshots/performance-*.png. All eight also ran with mobile, email, Account and OTP selected together. The seven original reports passed Streamlit startup checks.
- Gemini request construction, valid evidence selection and invalid responses were tested using a mocked endpoint. The no-key fallback was tested locally. A live Gemini response requires a working API key and was not verified.
- The upstream MIT license matches the source revision byte for byte.
