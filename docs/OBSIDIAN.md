---
title: Obsidian second brain
note_type: design
status: active
created: 2026-12-24
updated: 2026-12-28
tags:
  - development
---
# Obsidian second brain

**In one sentence:** Almanac stays the research engine and the source of truth for numbers; Obsidian becomes the permanent, readable memory and the home of your own writing.

**Status:** the foundation (M3B) is built. Theses, journal, decision reviews and lessons are built too. Briefs come later. The full request is in [OBSIDIAN_SPEC](specs/OBSIDIAN_SPEC.md) (30 sections). Read only the section you are building.

## Who owns what
| Content | Owner | Other side |
|---|---|---|
| Prices, financials, calculations, predictions | Almanac database | Obsidian shows a dated copy |
| Personal notes, reflections, questions | Obsidian | Almanac never changes them |
| Development docs | `docs/` in this project | Copied into the vault |
| Explanations of metrics and features | One set of files in the app | Used for both in-app help and vault notes |

## How a note is written safely
Generated text sits between hidden markers, one pair per section. The code in the first marker is a fingerprint of what Almanac wrote:

```
%% almanac:begin valuation 3f2a9c81d04e %%
...
%% almanac:end valuation %%
```

- Almanac changes only text between its own markers, and only if that text still matches what it last wrote. If you edited it, both versions are kept and flagged as a conflict.
- In Settings you either keep your version, which Almanac then stops updating, or take Almanac's. Yours then moves to the end of the note.
- Properties you change stay as you left them, without a conflict. Title and tags are written once.
- A section you remove stays removed.
- If the markers are damaged, the whole note is left alone and Settings says so.
- Everything outside the markers is yours. `My Personal Notes` is never inside them.
- Writes go to a temporary file in the same folder, then replace the original in one step.
- Each note has a permanent `id` property. Renamed or moved notes are found by `id`.
- A generated note you delete stays deleted until you choose "Recreate".
- Nothing is rewritten unless its content changed, which also prevents sync loops.
- Almanac never deletes a note.
- Note text is untrusted data. Instructions inside it are never followed.

Tables from migration `0005`: `vaults` (folder, paused, last sync), `vault_notes` (id, type, record, path, status), `vault_blocks` (sections each note was given, and who owns them), `vault_conflicts` (both versions, kept after they are settled). A hidden file, `.almanac-vault.json`, lets Almanac recognize its vault. "Mark as reviewed" gets its own table in M5.

## Vault rules
- Use a **new, separate vault on this Mac** (suggested: `~/Almanac Vault`). Almanac accepts only a new, empty folder, and works only inside it.
- The user's existing vaults include two in iCloud Drive. Almanac refuses any folder that has files in it or sits inside another vault.
- Warn when the chosen folder is in iCloud Drive, Dropbox, OneDrive or Google Drive. Obsidian Sync may not be detectable, so ask.
- Portfolio values, amounts and quantities are left out until the user opts in.
- Do not put the vault inside this project, or inside another vault.
- Automated tests use a temporary vault.

## Folders
Fewer than requested, and created only when first needed. A note's stage is a property, not a folder, so links and history survive when a thesis goes from active to archived.

| Folder | Holds |
|---|---|
| `00 Home` | Command center, What Changed, Open Questions |
| `01 Briefs` | Daily, weekly, monthly, quarterly, annual, by year |
| `02 Companies` | One profile per company, with supporting notes |
| `03 Theses` | One note per thesis; stage in `status` |
| `04 Themes and Macro` | Industries, economy, alternative data |
| `05 Portfolio and Journal` | Decisions, retrospectives, lessons |
| `06 Learn` | Finance, options, statistics, AI, computer science |
| `07 App Guide` | How each feature and calculation works |
| `08 Development` | Mirror of this project's docs |
| `09 Personal` | Yours alone; Almanac never writes here |

Maps of Content live beside their subject. Templates stay in the app, where they are versioned.

## Note format
- **Reading depth:** one-sentence takeaway, then 3-5 bullets, then a two-minute explanation, then a folded `> [!abstract]- Deep research`.
- **Properties:** flat only; Obsidian does not support nested ones. Use just what applies from: `id`, `title`, `note_type`, `ticker`, `sector`, `created`, `updated`, `source_timestamp`, `status`, `horizon`, `evidence_quality`, `related`, `generated_by`, `data_freshness`, `tags`.
- **`generated_by`** is `template`, `ai` or `user`. No AI available means no AI commentary.
- **Links in properties** must be quoted: `"[[NVIDIA]]"`.
- **Links** carry a reason: "TSMC: makes its chips (confirmed, 10-K 2026)". No links just to fill the graph.
- **File names** avoid `# | ^ : %% [[ ]] / \`. Companies are named, not tickers, because tickers get reused.
- **Tags** come from a fixed list in the app.
- **Look:** built-in callouts. No style file yet.

## Deep links (checked against Obsidian's docs, 2026-12-24)
- To a note: `obsidian://open?vault=NAME&file=ENCODED_PATH`, or `path=` with a full path. Encode `/` as `%2F` and spaces as `%20`.
- To a heading: add `%23Heading`.
- Back to Almanac: `http://127.0.0.1:8765/...`, which works only while Almanac is running.
- No community plugins needed. Sources: [URI](https://obsidian.md/help/uri), [properties](https://obsidian.md/help/properties), [callouts](https://obsidian.md/help/callouts), [storage](https://obsidian.md/help/data-storage), [links](https://obsidian.md/help/links)

## What earns a note
| Level | Example | Result |
|---|---|---|
| Critical | Data error; a kill criterion is met on a holding | Update note, What Changed, Home |
| Important | Guidance cut, material filing | Update note, What Changed |
| Interesting | New relationship found | One line on an existing note |
| Educational | First use of a concept | One Learn note |
| Routine | Small price move, repeat headline | Weekly summary, or nothing |

The six Learn notes from M3B hold the app's help text by subject, with one heading per term. Same event from several sources makes one entry. New Learn notes from events are capped at two a day.

## Schedule
Until M7, notes update only while Almanac is open. M7 adds an optional macOS background service. A sleeping Mac cannot run it, so missed briefs are made on wake and labelled with the time they were really written. Days with nothing important get a short brief that says so.

## When each part gets built
| Milestone | Obsidian work | Spec sections |
|---|---|---|
| Now | Project docs work in Obsidian; both specs saved | 20 |
| M2 | Development and concept notes as new ideas appear | 20, 21 |
| M3 | One explanation file per metric, shown as in-app help | 14, 15 |
| M3A ✓ | Relationship data that notes can link to | 13 |
| M3B ✓ | Connect a vault, safe sync, privacy, conflicts, company profiles with their connections, Learn, App Guide and Development notes, settings panel | 2, 4, 9, 12, 13 (links), 14-16, 20-24, 26, 27 |
| M4C ✓ | Thesis notes with updates and assumptions, one journal note per year | 10, 18 |
| M4D ✓ | Decision reviews, one note per year, and one note for lessons | 18 |
| M5 | Discovery and alternative-data notes, What Changed, Mark as reviewed | 3, 11 |
| M6 | Options research and options lessons | 14-16 |
| M7 | Background service, full Home note, morning, evening and weekly briefs, macro notes, industry maps | 5-8, 13, 25 |
| M8 | Written memos, retrospectives, monthly to annual reviews, research performance, knowledge checks, creative features | 8, 10, 17, 19, 28 |
| M9 | Vault failure tests, archiving, interview-ready project guide | 24, 27, 28 |

Sections 1, 29 and 30 are goals and instructions that apply throughout.

## M3B is done when
- [x] A new vault can be connected from Settings, with a cloud-sync warning and a preview
- [x] 12 company profiles are created and updated with correct figures and dates
- [x] Personal text survives 100 randomized edit-and-sync rounds unchanged
- [x] Killing the app mid-write leaves no broken or duplicate notes
- [x] Renamed, deleted, conflicting, missing-vault, read-only and full-disk cases all behave as above
- [x] No portfolio amounts or credentials appear in any note by default
- [x] Links, properties and Markdown pass an automated check
- [x] The user has seen labelled samples of each note type available so far

## Where this differs from the request, and why
- **10 folders instead of 17 with about 100 subfolders.** Status changes would otherwise move files and scatter the history.
- **The overnight section will be modest.** No reliable free news source has been verified, so it will use filings, official releases, prices and calendars.
- **Causes of price moves will often read "unclear".** Without licensed news, guessing would be fabrication.
- **Company notes leave out competitive advantage and upcoming events.** No checked source exists for them yet. The note says so.
- **"What I understand" is not inferred.** Learning summaries use quiz results and your own notes only.
- **Original theses are locked in the database.** A vault file can always be edited, so the note is a copy and the database is the proof.
- **One journal note per year, not one per decision.** Short entries read better together, and each has its own section.
- **Thesis and journal notes say `generated_by: user`.** The words are yours; Almanac only copies them and adds figures. Dollar amounts stay out unless you switch them on.
- **Coursework links** wait until the user lists their courses.

## Cost
About 8 KB a note is an estimate; 5,000 notes would be 40 MB. Measured in M3B: company notes average about 17 KB. The vault budget is 100 MB, counted inside the 4.5 GB limit even though it sits outside the project. Everything except optional AI interpretation runs without a model.
