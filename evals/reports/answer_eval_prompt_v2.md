# Answer evaluation report

- Date: 2026-12-12 05:10 UTC
- Model: `groq/openai/gpt-oss-20b`
- Answer prompt: `answer_v2`
- Questions: 24 (20 answerable, 4 not answerable from the documents)

| Metric | Score |
|---|---|
| Correct facts (answerable questions) | 17/20 (85%) |
| Correct citation (answerable questions) | 20/20 (100%) |
| Honest refusals (unanswerable questions) | 4/4 (100%) |
| **Overall pass rate** | **21/24 (88%)** |

| Question | Result | Answer (start) |
|---|---|---|
| `leave-casual` | PASS | 12 days per calendar year. [1] |
| `leave-sick` | PASS | You can take up to 8 paid sick days per calendar year. [1] |
| `leave-carry` | PASS | Yes. You can carry forward up to 5 unused casual leave days into the next calendar year; a |
| `leave-maternity` | PASS | Maternity leave lasts 26 weeks. [1] |
| `remote-days` | PASS | You may work from home up to two days per week, after agreeing the days with your manager. |
| `remote-core-hours` | PASS | Everyone must be online during core hours, from 11:00 to 16:00 IST, on every working day.  |
| `remote-internet` | FAIL | Ja, das Unternehmen erstattet die Kosten für dein Heim‑Internet bis zu INR 1 000 pro Monat |
| `travel-hotel` | PASS | The maximum you can spend on a hotel per night in a metro city is INR 6,000. [1] |
| `travel-claims` | PASS | The deadline for submitting an expense claim is within 30 days of the expense. [1] |
| `travel-flights` | PASS | Book economy class for all flights shorter than 6 hours. [1] |
| `travel-meals` | PASS | You can claim up to INR 1,200 per day for meals while travelling for work. [1] |
| `security-password` | PASS | The minimum password length is 14 characters. [1] |
| `security-phishing` | PASS | Forward it to security@brightpath.example. [1] |
| `security-screen-lock` | PASS | Your screen must lock automatically after 5 minutes of inactivity. [1] |
| `onboarding-probation` | PASS | The probation period for new hires is six months. [1] |
| `onboarding-salary` | PASS | Salaries are paid on the last working day of every month. [1] |
| `benefits-insurance` | FAIL | Yes, your parents are covered by the company health insurance. [1] |
| `benefits-referral` | PASS | You receive a referral bonus of INR 30,000, paid with the next month’s salary. [1] |
| `office-cafeteria` | PASS | Lunch is served from 12:30 to 14:30. [1] |
| `office-parking` | FAIL | Ja, die Parkplätze für Zweiräder (z. B. Roller und Motorräder) sind für alle Mitarbeiter k |
| `none-share-price` | PASS | I don't know based on the available documents. |
| `none-cricket` | PASS | I don't know based on the available documents. |
| `none-pets` | PASS | I don't know based on the available documents. |
| `none-gym` | PASS | I don't know based on the available documents. |
