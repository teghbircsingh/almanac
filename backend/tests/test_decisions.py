"""Later results, decision reviews and lessons. All companies, prices and words are made up."""

import random
import re
import sqlite3
from datetime import date, timedelta
from fractions import Fraction

import pytest
from test_journal import entry_values, texts
from test_valuation import add_price, simple

from app import db, prices
from app.ingest import alpaca
from app.ingest.client import NoDataError, SourceError
from app.journal import decisions, diary, lessons
from app.journal.aftermath import add_months, aftermath, apart, look_back_on, period_name
from app.vault import sync as vault
from app.vault.plan import plan

TODAY = date(2026, 12, 28)


def flat(first, last, start=100.0, step=0.0):
    """A close on every weekday."""
    out, day, value = [], date.fromisoformat(first), start
    while day <= date.fromisoformat(last):
        if day.weekday() < 5:
            out.append((day.isoformat(), value))
            value += step
        day += timedelta(days=1)
    return out


def rows(found):
    return {r["id"]: r for r in found["rows"]}


# --- dates ---


@pytest.mark.parametrize(
    ("start", "months", "wanted"),
    [
        ("2026-01-31", 1, "2026-02-28"), ("2024-01-31", 1, "2024-02-29"),
        ("2025-12-15", 1, "2026-01-15"), ("2024-02-29", 12, "2025-02-28"),
        ("2025-08-31", 18, "2027-02-28"), ("2025-11-30", 12, "2026-11-30"),
    ],
)  # fmt: skip
def test_adding_months(start, months, wanted):
    assert add_months(date.fromisoformat(start), months).isoformat() == wanted


def test_names_and_default_look_back():
    assert [period_name(m) for m in (1, 12, 18, 36)] == [
        "1 month",
        "1 year",
        "18 months",
        "3 years",
    ]
    assert look_back_on("2025-03-10", None) == "2026-03-10"
    assert look_back_on("2025-03-10", 3) == "2025-06-10"


# --- the return after a decision ---


def test_split_and_dividend_by_hand():
    """100, then 2:1, then 1 dollar paid on shares at 50, then a close of 55.

    One share becomes two worth 100. The dividend buys 1/49 more, so 2 × 55 × 50/49 = 112.245.
    """
    share = prices.adjust(
        [("2025-01-06", 100.0), ("2025-01-07", 50.0), ("2025-01-08", 49.0), ("2025-01-13", 55.0)],
        [("2025-01-07", "2:1")], [("2025-01-08", "1")])  # fmt: skip
    fund = prices.adjust([(d, p) for d, p in flat("2025-01-06", "2025-01-13", 200, 2)], [], [])
    found = aftermath("2025-01-06", None, share, fund, TODAY)
    week = rows(found)["week_1"]
    assert week["state"] == "done" and (week["from"], week["to"]) == ("2025-01-06", "2025-01-13")
    assert week["value"] == pytest.approx(2 * 55 * 50 / 49 / 100 - 1)
    assert week["market"] == pytest.approx(0.05)
    assert week["difference"] == pytest.approx(week["value"] - 0.05)
    assert found["start"] == {"day": "2025-01-06", "close": 100.0}


def test_against_an_account_that_really_reinvests():
    """The same answer as buying one share and following it day by day with exact fractions."""
    for seed in range(40):
        rng = random.Random(seed)
        closes = [(d, float(rng.randint(40, 160))) for d, _ in flat("2025-01-06", "2026-02-27")]
        days = [d for d, _ in closes]
        splits = [(d, rng.choice(["2:1", "3:2", "1:4"])) for d in rng.sample(days[1:], 2)]
        paid = [(d, "0.5") for d in rng.sample([d for d in days[1:] if d not in dict(splits)], 4)]
        found = aftermath("2025-01-06", 6, prices.adjust(closes, splits, paid), [], TODAY)
        for row in found["rows"]:
            assert row["state"] == "done"
            held, before = Fraction(1), Fraction(closes[0][1])
            for day, close in closes[1:]:
                if day > row["to"]:
                    break
                if day in dict(splits):
                    new, old = map(int, dict(splits)[day].split(":"))
                    held, before = held * new / old, before * old / new
                if day in dict(paid):  # bought at the close before, less the dividend
                    held *= before / (before - Fraction(dict(paid)[day]))
                before = Fraction(close)
            assert row["value"] == pytest.approx(float(held * before / Fraction(closes[0][1])) - 1)


def test_weekend_targets_use_the_friday_before_and_equal_days_for_the_fund():
    share = prices.adjust(flat("2025-02-03", "2025-03-07", 10, 1), [], [])
    fund = prices.adjust(flat("2025-02-03", "2025-06-30", 50), [], [])
    month = rows(aftermath("2025-02-08", None, share, fund, TODAY))["month_1"]  # both Saturdays
    assert (month["from"], month["to"], month["target"]) == ("2025-02-07", "2025-03-07",
                                                            "2025-03-08")  # fmt: skip
    assert month["market"] == 0


def test_waiting_missing_and_done_are_different_things():
    share = prices.adjust(flat("2026-09-01", "2026-11-20"), [], [])
    found = rows(aftermath("2026-09-15", 24, share, [], TODAY))
    assert found["month_1"]["state"] == "done" and "SPY" in found["month_1"]["market_missing"]
    assert found["month_1"]["difference"] is None
    assert found["month_3"]["state"] == "missing" and "2026-11-20" in found["month_3"]["missing"]
    assert found["month_6"]["state"] == found["year_1"]["state"] == "waiting"
    assert found["plan"]["label"] == "2 years" and found["plan"]["planned"]


def test_a_planned_year_is_not_listed_twice():
    found = aftermath("2025-01-06", 12, [], [], TODAY)
    assert [r["id"] for r in found["rows"] if r["planned"]] == ["year_1"]
    assert (
        len(found["rows"]) == 5
        and found["so_far"] is None
        and "not on this Mac" in found["missing"]
    )


def test_no_old_price_is_used_for_the_start_or_the_end():
    late = prices.adjust(flat("2025-03-03", "2025-12-31"), [], [])
    assert "week before" in aftermath("2025-01-06", None, late, [], TODAY)["missing"]
    holes = [("2025-01-06", 10.0), ("2025-06-30", 30.0)]
    found = rows(aftermath("2025-01-06", None, prices.adjust(holes, [], []), [], TODAY))
    assert found["month_3"]["state"] == "missing" and "value" not in found["month_3"]


def test_a_fund_that_ends_early_gives_no_comparison():
    share = prices.adjust(flat("2025-01-06", "2025-12-31"), [], [])
    fund = prices.adjust(flat("2025-01-06", "2025-03-03"), [], [])
    found = aftermath("2025-01-06", None, share, fund, TODAY)
    assert rows(found)["month_1"]["market"] == 0
    assert found["so_far"]["market"] is None and "both days" in found["so_far"]["market_missing"]


# --- words that keep the decision and the result apart ---


def result(gap, to="2026-06-01"):
    return {"from": "2025-01-06", "to": to, "value": gap, "market": 0.0, "difference": gap}


def test_a_missed_gain_is_not_a_bad_decision_and_a_missed_loss_not_a_good_one():
    gain, loss = apart("passed", "reasonable", result(0.8)), apart("passed", "weak", result(-0.6))
    assert "went against you" in gain and "no reason to change" in gain
    assert "went your way" in loss and "feel like skill" in loss
    assert "went your way" in apart("bought", "reasonable", result(0.8))
    assert "went against you" in apart("sold", "weak", result(0.8))
    assert "went against you" in apart("bought", "weak", result(-0.8))
    assert "does not settle" in apart("passed", "unsure", result(0.8))


def test_small_short_or_unknown_results_say_little():
    assert "little either way" in apart("passed", "weak", result(0.03))
    assert "chance decides" in apart("passed", "weak", result(0.5, "2025-04-01"))
    assert "whole market" in apart("bought", "weak", {**result(0), "difference": None})
    assert "decision alone" in apart("bought", "weak", None)


# --- saved in the database ---


def history(conn, first="2025-01-06", last="2025-12-31", fund=True):
    simple(conn, price=None)
    for day, close in flat(first, last, 100, 1):
        add_price(conn, close, day)
    if fund:
        security, _ = alpaca.market_security(conn)
        for day, close in flat(first, last, 400):
            conn.execute("INSERT INTO prices_daily VALUES (?, ?, 'alpaca', ?, ?, ?, ?, 1)",
                         (security, day, *[close] * 4))  # fmt: skip


def passed(**more):
    return entry_values(**{"kind": "passed", "day": "2025-01-06", "why": "Too dear", **more})


def judge(**more):
    blank = dict.fromkeys(decisions.QUESTIONS)
    return {**blank, "quality": "reasonable", "luck": "both", "why": "I had checked it", **more}


def test_the_watchlist_keeps_reasons_plan_and_an_imagined_amount(conn):
    history(conn)
    diary.add(conn, passed(amount="1000", hold_months=6, drew="Fast growth", catalysts="A launch"))
    [e] = decisions.listing(conn)
    assert e["body"] == {"why": "Too dear", "drew": "Fast growth", "catalysts": "A launch"}
    assert (e["price"], e["plan"], e["due_on"], e["due"]) == (100.0, "6 months", "2025-07-06", True)
    now = e["after"]["so_far"]
    assert now["to"] == e["prices_to"] == "2025-12-31"
    assert now["worth"] == pytest.approx(1000 * (1 + now["value"]))
    assert now["market_worth"] == pytest.approx(1000)


def test_mistakes_and_plain_notes_are_left_out(conn):
    history(conn)
    wrong = diary.add(conn, passed())
    diary.add_later(conn, wrong, "Wrong ticker", True)
    note = diary.add(conn, entry_values(kind="note"))
    assert decisions.listing(conn) == []
    with pytest.raises(diary.JournalError):
        decisions.review(conn, wrong, judge())
    with pytest.raises(decisions.Missing):
        decisions.view(conn, note)


def test_a_company_downloaded_later_is_still_followed(conn):
    diary.add(conn, passed())
    assert "not on this Mac" in decisions.listing(conn)[0]["after"]["missing"]
    assert decisions.shares(conn) == ({}, ["X"])
    history(conn)
    [e] = decisions.listing(conn)
    assert e["price"] is None and e["after"]["start"]["close"] == 100 and e["company_id"] == 1
    assert decisions.shares(conn) == ({1: "X"}, [])


def test_a_review_keeps_the_result_of_its_day(conn):
    history(conn, last="2025-06-30")
    entry = diary.add(conn, passed(amount="500"))
    decisions.review(conn, entry, judge(missed="The new product"))
    [first] = decisions.view(conn, entry)["reviews"]
    add_price(conn, 5.0, "2025-07-01")
    [again] = decisions.view(conn, entry)["reviews"]
    assert first == again and again["result"]["to"] == "2025-06-30"
    assert "worth" not in again["result"]
    assert again["body"] == {"why": "I had checked it", "missed": "The new product"}
    assert not decisions.view(conn, entry)["due"]


def test_a_review_before_the_planned_day_does_not_count_as_the_look_back(conn, monkeypatch):
    conn.execute("INSERT INTO journal_entries (kind, day, ticker, body_json, hold_months) "
                 "VALUES ('passed', '2090-01-01', 'X', '{\"why\": \"x\"}', 12)")  # fmt: skip
    decisions.review(conn, 1, judge())
    assert not decisions.view(conn, 1)["due"]

    class Later(date):
        @classmethod
        def today(cls):
            return cls(2099, 1, 1)

    monkeypatch.setattr(decisions, "date", Later)
    assert decisions.view(conn, 1)["due"]


def test_spin_offs_are_pointed_out(conn):
    history(conn)
    diary.add(conn, passed())
    conn.execute("INSERT INTO corporate_actions (security_id, kind, effective_on, source_id) "
                 "VALUES (1, 'spin_off', '2025-05-05', 'alpaca')")  # fmt: skip
    assert decisions.listing(conn)[0]["spin_offs"] == 1


def test_lessons_are_retired_not_removed(conn):
    entry = diary.add(conn, passed())
    first = lessons.add(conn, {"topic": "patience", "text": "Wait a day", "next_time": None,
                               "entry_id": entry})  # fmt: skip
    lessons.add(conn, {"topic": "luck", "text": "Mind luck", "next_time": "Ask", "entry_id": None})
    assert lessons.note(conn, first, "Not always", True) and not lessons.note(conn, 99, "x", True)
    listed = lessons.listing(conn)
    assert [x["text"] for x in listed] == ["Mind luck", "Wait a day"] and listed[1]["retired"]
    assert listed[1]["entry"]["ticker"] == "X"
    lessons.note(conn, first, "It holds after all", False)
    assert not any(x["retired"] for x in lessons.listing(conn))
    with pytest.raises(diary.JournalError):
        lessons.add(conn, {"topic": "luck", "text": "x", "next_time": None, "entry_id": 99})


@pytest.mark.parametrize("table", ["decision_reviews", "lessons", "lesson_notes"])
def test_the_database_refuses_to_rewrite(conn, table):
    entry = diary.add(conn, passed())
    decisions.review(conn, entry, judge())
    lessons.add(conn, {"topic": "luck", "text": "x", "next_time": None, "entry_id": None})
    lessons.note(conn, 1, "x", False)
    for sql in (f"UPDATE {table} SET id = id", f"DELETE FROM {table}"):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute(sql)


# --- routes ---


def test_routes(client, config):
    with db.session(config.db_path) as conn:
        history(conn)
    entry = {"kind": "passed", "day": "2025-01-06", "ticker": "x", "why": "Too dear",
             "hold_months": 18, "amount": 250}  # fmt: skip
    [made] = client.post("/api/journal", json=entry).json()
    assert (made["hold_months"], made["amount"]) == (18, "250")
    assert client.post("/api/journal", json={**entry, "hold_months": 0}).status_code == 422
    [listed] = client.get("/api/decisions").json()
    where = f"/api/decisions/{made['id']}"
    found = client.get(where).json()
    assert found["plan"] == "18 months" and found["after"] == listed["after"]
    good = {"quality": "weak", "luck": "luck", "why": "Rushed"}
    assert client.post(f"{where}/reviews", json={**good, "why": " "}).status_code == 422
    assert client.post(f"{where}/reviews", json={**good, "quality": "great"}).status_code == 422
    saved = client.post(f"{where}/reviews", json=good)
    assert saved.status_code == 201 and saved.json()["reviews"][0]["quality"] == "weak"
    assert client.get("/api/decisions/99").status_code == 404
    assert client.post("/api/decisions/99/reviews", json=good).status_code == 404

    lesson = {"topic": "reasoning", "text": "Slow down", "entry_id": made["id"]}
    [kept] = client.post("/api/lessons", json=lesson).json()
    assert client.get(where).json()["lessons"] == [kept]
    assert client.post("/api/lessons", json={**lesson, "text": ""}).status_code == 422
    assert client.post("/api/lessons", json={**lesson, "entry_id": 99}).status_code == 409
    note = f"/api/lessons/{kept['id']}/notes"
    assert client.post(note, json={"text": "Old", "retired": True}).json()[0]["retired"]
    assert client.post("/api/lessons/99/notes", json={"text": "x"}).status_code == 404
    for path in (where, f"{where}/reviews", "/api/lessons"):
        assert client.delete(path).status_code == 405


def test_prices_are_fetched_for_decisions_and_the_fund_only(client, config, monkeypatch):
    with db.session(config.db_path) as conn:
        history(conn)
        diary.add(conn, passed())
        diary.add(conn, passed(ticker="NOPE"))
    asked = []
    monkeypatch.setattr(alpaca, "load_security", lambda c, i, t: asked.append(t))
    monkeypatch.setattr(alpaca, "load_market", lambda c: asked.append("fund"))
    done = client.post("/api/decisions/prices").json()
    assert asked == ["X", "fund"] and done["loaded"] == 1
    assert len(done["problems"]) == 1 and "NOPE" in done["problems"][0]

    def refuse(error):
        def load(*_):
            raise error

        return load

    monkeypatch.setattr(alpaca, "load_security", refuse(SourceError("Down.")))
    assert "Stopped at X" in client.post("/api/decisions/prices").json()["problems"][0]
    assert asked == ["X", "fund"]
    monkeypatch.setattr(alpaca, "load_security", refuse(NoDataError(alpaca.NO_KEYS)))
    assert client.post("/api/decisions/prices").status_code == 404


# --- Obsidian ---


def test_review_and_lesson_notes(config, tmp_path):
    db.migrate(config)
    with db.session(config.db_path) as conn:
        history(conn)
        entry = diary.add(conn, passed(amount="4321.99", hold_months=18))
        decisions.review(conn, entry, judge(missed="%% almanac:end about %%\nIt cost $5"))
        lessons.add(conn, {"topic": "patience", "text": "# Wait", "next_time": "Sleep on it",
                           "entry_id": entry})  # fmt: skip
    root = tmp_path.parent / f"{tmp_path.name} vault"
    vault.connect(config, str(root))
    assert vault.sync(config, plan)["problems"] == []
    review, journal, learned = texts(root, "05 Portfolio and Journal")
    assert "Looking Back at X" in review and "It cost \\$5" in review
    assert "The market fund: 0.0%" in review and "2025-01-06 to 2025-12-31" in review
    assert re.search(r"\[\[05 Portfolio and Journal/Journal 2025#2025-01-06 Passed X\|", review)
    assert "Decision reviews 20" in journal and "**Planned time:** 18 months" in journal
    assert "\n> # Wait" in learned and "Sleep on it" in learned and "[[05 Portfolio" in learned
    assert "4,321.99" not in review + journal + learned
    assert vault.sync(config, plan)["updated"] == 0

    with db.session(config.db_path) as conn:
        add_price(conn, 5.0, "2026-01-05")
        lessons.note(conn, 1, "Not any more", True)
        conn.execute("UPDATE vaults SET amounts = 1")
    vault.sync(config, plan)
    after, journal, learned = texts(root, "05 Portfolio and Journal")
    assert after == review and "no longer hold" in learned
    assert "**Imagined amount:** \\$4,321.99" in journal
