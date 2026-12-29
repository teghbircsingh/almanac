---
title: Design system
note_type: design
status: active
created: 2026-12-24
updated: 2026-12-28
tags:
  - development
---
# Design system

**Idea:** a calm morning research journal. See it live at `/design`. Colors live in `frontend/src/styles.css`; shared parts in `components/ui.tsx`.

| Token | Hex | Use |
|---|---|---|
| cream / ivory / card | `#F8F6F0` `#F1EEE6` `#FFFDF8` | Page / navigation / surfaces |
| ink / muted | `#202923` `#5A665D` | Main / supporting text |
| accent | `#426B54` | Actions |
| positive / negative | `#2F6E4E` `#A34A39` | Gains / losses and errors |
| gold / gold-soft | `#7D6536` `#B69A62` | Caution text / bars that take away, always with a sign and a number |
| line / control | `#E5E0D5` `#83897F` | Dividers / input borders |

Muted, positive, negative and gold are darker than the original brief so text reaches 4.5:1 contrast. A test enforces it.

- **Type:** Newsreader for headings, Inter for everything else, `figures` class for aligned numbers. Fonts are bundled.
- **Direction:** always arrow, sign and hidden word as well as color (`Change`).
- **States:** use `Loading`, `Problem` and `EmptyState`. An unbuilt page says so.
- **Shared parts:** `Dialog` for details, `Toggle` for one choice from a few, `Explain` for help beside a label.
- **Figures in tables:** `c` means calculated, `*` means a note or earlier version, a dash means unavailable. Each opens its details.
- **Charts:** one line in accent, thin gridlines, no second axis. Values are readable by mouse, arrow keys and a table.
- **Waterfall:** one row per step, so long names fit on a phone. Green is a total, gold takes away, an outline adds. Each row has its number and opens its details.
- **Portfolio chart:** value is a solid accent line, money put in a dashed gray one. Missing prices leave a gap. The market fund is a long-dashed gold line. All these charts share `LineChart.tsx`.
- **Checks:** an icon and a word, watch, unknown or fine. What needs attention stands open; the rest is one click away.
- **Assumption status:** an icon and a word: check supported, dashed circle partly, cross contradicted, clock too early, question mark unknown, triangle needs your review. A line through the text means dropped.
- **Results of a decision:** folded until you judge the decision, never sorted by gain, and always beside the market.
- **Writing forms:** stand on the page, not in a dialog, so a stray click cannot lose long text. They say what cannot be undone before the button.
- **Correlation charts:** the line chart always runs from −1 to 1, so a small wobble cannot look dramatic.
- **Map:** solid line direct, long dashes indirect, gold dots ended. Arrow points to who receives. Thickness only for a disclosed share. Undisclosed parties have a dashed border and a question mark. Small text stays readable: the map zooms to the company you open and does not shrink everything.
- **Layout:** 16px card corners, no shadows, no cards inside cards, 44px minimum touch targets.
- **Access:** skip link, visible focus, focus moves to the page heading, reduced motion respected.
- **Copy:** plain, short, American spelling, no hype.
