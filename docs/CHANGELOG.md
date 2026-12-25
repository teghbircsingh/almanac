---
title: Changelog
note_type: changelog
status: active
created: 2026-12-24
updated: 2026-12-24
tags:
  - development
---
# Changelog

## 0.2.0 (2026-12-24): real company data
- **What changed:** Almanac downloads any US-listed company's reported financials from the SEC and turns them into yearly and quarterly statements. It also downloads daily prices since 2016 with your Alpaca keys.
- **Why:** every later feature depends on numbers that can be trusted and traced to a filing.
- **What you can do now:** download companies in Settings. Pages that show the statements arrive in M3.
- **Checked:** 12 varied companies match their printed annual reports. NVIDIA's adjusted prices match Alpaca's.
- **Limits:** see [Issues](ISSUES.md) 9 to 13.

## 2026-12-24: Obsidian planned, docs reorganized
- **What changed:** Obsidian requirements are designed and scheduled. Added [How Almanac works](HOW_IT_WORKS.md), [Issues](ISSUES.md) and both original specs. `PROJECT_STATUS.md` moved into `docs/`.
- **Why:** so future sessions remember the whole goal, and you can read progress in Obsidian.
- **What you can do now:** open the `docs` folder as a vault in Obsidian.
- **Limits:** the app itself does not connect to Obsidian yet. That starts in M3B.

## 0.1.0 (2026-12-24)
Foundation: local server, database with backups and restore, storage guard, redacted logs, scheduled market hours, design system, page shell, settings, project docs.
