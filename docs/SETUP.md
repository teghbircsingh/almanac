---
title: Setup
note_type: guide
status: active
created: 2026-12-24
updated: 2026-12-24
tags:
  - development
---
# Setup

## Start
Double-click `start.command`, or in Terminal:

```bash
./start.command
```

Your browser opens Almanac. Keep the Terminal window open while you use it. Press Control-C there to stop.

## New Mac
Install [Homebrew](https://brew.sh), then:

```bash
brew install uv node
```

`start.command` installs the rest, including Python 3.12.

## Download company data
1. In **Settings**, save a contact email for the SEC. It is sent only to sec.gov.
2. Under **Company data**, type a ticker and choose **Download**.

## Add prices (optional, free)
1. Create a free account at [alpaca.markets](https://alpaca.markets) and open its **paper** (practice) dashboard. You do not need to add money.
2. Generate API keys there. The secret is shown once.
3. Paste both into Almanac's **Settings**, never into a chat. Almanac tests them, then saves them in your Keychain.

## Back up and restore
Almanac backs up when it starts if the last backup is over a day old, and keeps seven. They are in `data/backups`. Those copies are on the same disk, so also copy one elsewhere sometimes.

To restore, stop Almanac, then:

```bash
./start.command restore data/backups/FILENAME.db
```

Your current database is saved first.

## Read these docs in Obsidian
In Obsidian, choose **Open folder as vault** and pick the project's `docs` folder. Start with `PROJECT_STATUS`. Your research vault will be a separate one, set up in M3B.

## Problems
- **"Another program is using port 8765":** run `ALMANAC_PORT=8766 ./start.command`
- **macOS blocks the file:** right-click it, choose Open.
- **Anything else:** look at the last lines of `data/logs/almanac.log`.
