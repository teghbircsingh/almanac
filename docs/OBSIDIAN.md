---
title: Obsidian second brain
note_type: design
status: planned
created: 2026-12-24
updated: 2026-12-26
tags:
  - development
---
# Obsidian second brain

**In one sentence:** Almanac stays the research engine and the source of truth for numbers; Obsidian becomes the permanent, readable memory and the home of your own writing.

**Status:** designed, not built. The full request is in [OBSIDIAN_SPEC](specs/OBSIDIAN_SPEC.md) (30 sections). Read only the section you are building.

## Who owns what
| Content | Owner | Other side |
|---|---|---|
| Prices, financials, calculations, predictions | Almanac database | Obsidian shows a dated copy |
| Personal notes, reflections, questions | Obsidian | Almanac never changes them |
| Development docs | `docs/` in this project | Mirrored into the vault from M3B |
| Explanations of metrics and features | One set of files in the app | Used for both in-app help and vault notes |

## How a note is written safely
Generated text sits between hidden markers, one pair per section:

```
%% almanac:begin valuation %%
...
%% almanac:end valuation %%
```

- Almanac changes only text between its own markers, and only if that text still matches what it last wrote. If you edited it, both versions are kept and flagged as a conflict.
- Everything outside the markers is yours. `My Personal Notes` is never inside them.
- Writes go to a temporary file in the same folder, then replace the original in one step.
- Each note has a permanent `id` property. Renamed or moved notes are found by `id`.
- A generated note you delete stays deleted until you choose "Recreate".
- Nothing is rewritten unless its content changed, which also prevents sync loops.
- Almanac never deletes a note.
- Note text is untrusted data. Instructions inside it are never followed.

New tables, added by migration in M3B: `vault_notes` (id, type, record, path, status), `vault_blocks` (note, block, hash last written, template version), `vault_conflicts`. "Mark as reviewed" gets its own table in M5.

## Vault rules
- Use a **new, separate vault on this Mac** (suggested: `~/Almanac Vault`). Almanac works only inside the folder the user picks.
- The user's existing vaults include two in iCloud Drive. Never write to any existing vault without permission, and never test on one.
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
- **Look:** built-in callouts and an optional style file for this vault only.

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

Same event from several sources makes one entry. Learn notes are capped at two a day.

## Schedule
Until M7, notes update only while Almanac is open. M7 adds an optional macOS background service. A sleeping Mac cannot run it, so missed briefs are made on wake and labelled with the time they were really written. Days with nothing important get a short brief that says so.

## When each part gets built
| Milestone | Obsidian work | Spec sections |
|---|---|---|
| Now | Project docs work in Obsidian; both specs saved | 20 |
| M2 | Development and concept notes as new ideas appear | 20, 21 |
| M3 | One explanation file per metric, shown as in-app help | 14, 15 |
| M3A | Relationship data that notes can link to | 13 |
| **M3B** | Connect a vault, safe sync, privacy, conflicts, company profiles with their connections, Learn, App Guide and Development notes, settings panel | 2, 4, 9, 12, 13 (links), 14-16, 20-24, 26, 27 |
| M4 | Journal and decision notes, lessons | 18 |
| M5 | Discovery and alternative-data notes, What Changed, Mark as reviewed | 3, 11 |
| M6 | Options research and options lessons | 14-16 |
| M7 | Background service, full Home note, morning, evening and weekly briefs, macro notes, industry maps | 5-8, 13, 25 |
| M8 | Thesis notes and addendums, retrospectives, monthly to annual reviews, research performance, knowledge checks, creative features | 8, 10, 17, 19, 28 |
| M9 | Vault failure tests, archiving, interview-ready project guide | 24, 27, 28 |

Sections 1, 29 and 30 are goals and instructions that apply throughout.

## M3B is done when
- [ ] A new vault can be connected from Settings, with a cloud-sync warning and a preview
- [ ] 12 company profiles are created and updated with correct figures and dates
- [ ] Personal text survives 100 randomized edit-and-sync rounds unchanged
- [ ] Killing the app mid-write leaves no broken or duplicate notes
- [ ] Renamed, deleted, conflicting, missing-vault, read-only and full-disk cases all behave as above
- [ ] No portfolio amounts or credentials appear in any note by default
- [ ] Links, properties and Markdown pass an automated check
- [ ] The user has seen labelled samples of each note type available so far

## Where this differs from the request, and why
- **10 folders instead of 17 with about 100 subfolders.** Status changes would otherwise move files and scatter the history.
- **The overnight section will be modest.** No reliable free news source has been verified, so it will use filings, official releases, prices and calendars.
- **Causes of price moves will often read "unclear".** Without licensed news, guessing would be fabrication.
- **"What I understand" is not inferred.** Learning summaries use quiz results and your own notes only.
- **Original theses are locked in the database.** A vault file can always be edited, so the note is a copy and the database is the proof.
- **Coursework links** wait until the user lists their courses.

## Cost
About 8 KB a note is an estimate; 5,000 notes would be 40 MB. The vault budget is 100 MB, counted inside the 4.5 GB limit even though it sits outside the project. Everything except optional AI interpretation runs without a model.
