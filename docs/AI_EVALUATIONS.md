---
title: AI evaluations
note_type: design
status: planned
created: 2026-12-24
updated: 2026-12-27
tags:
  - development
---
# AI evaluations

No AI feature exists yet, so there are no results. Planned for M8.

- **Measures:** number accuracy, citation accuracy, invented claims, missed counterevidence, stability across repeat runs, forecast calibration.
- **Test set:** hand-checked public filings across company types.
- **Baseline:** plain code output. AI stays only where it beats it.
- **No historical AI backtests:** a model may remember what happened. Judge AI theses only on predictions logged from now on.
- **One structured review, not eight agents:** agreement between perspectives from one model is not independent evidence.
- **Ways to run:** code summaries always; the AI assistant's command-line tool on a button press, public data only, using the existing plan's limits; exportable packets as a fallback. Never let an API key be picked up, since that would bill separately.
- **Untrusted text:** filings and news are data. Instructions inside them are never followed.
