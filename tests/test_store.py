import sqlite3

import pytest

from agent_eval.store import Store

from conftest import make_run


def test_save_and_get_round_trip():
    with Store(":memory:") as store:
        run = make_run("run-1")
        store.save_run(run)
        loaded = store.get_run("run-1")
        assert loaded is not None
        assert loaded.run_id == "run-1"
        assert loaded.passed == 3
        assert loaded.cases[0].assertions  # full detail preserved


def test_get_missing_run_returns_none():
    with Store(":memory:") as store:
        assert store.get_run("nope") is None


def test_latest_run_orders_by_insertion():
    with Store(":memory:") as store:
        store.save_run(make_run("first"))
        store.save_run(make_run("second"))
        assert store.latest_run().run_id == "second"
        assert store.latest_run("support-bot").run_id == "second"
        assert store.latest_run("other-suite") is None


def test_list_runs_summaries():
    with Store(":memory:") as store:
        store.save_run(make_run("a"))
        store.save_run(make_run("b"))
        rows = store.list_runs()
        assert [r["run_id"] for r in rows] == ["b", "a"]
        assert rows[0]["total"] == 3
        assert rows[0]["pass_rate"] == 1.0


def test_baseline_set_and_get():
    with Store(":memory:") as store:
        store.save_run(make_run("base"))
        store.set_baseline("support-bot", "base")
        assert store.get_baseline_id("support-bot") == "base"
        assert store.get_baseline("support-bot").run_id == "base"


def test_set_baseline_unknown_run_raises():
    with Store(":memory:") as store:
        with pytest.raises(KeyError):
            store.set_baseline("support-bot", "ghost")


def test_baseline_none_when_unset():
    with Store(":memory:") as store:
        assert store.get_baseline("support-bot") is None


def test_persists_to_disk(tmp_path):
    db = tmp_path / "nested" / "history.db"
    store = Store(str(db))
    store.save_run(make_run("disk"))
    store.close()
    assert db.exists()
    reopened = Store(str(db))
    assert reopened.get_run("disk").run_id == "disk"
    reopened.close()


def test_save_is_idempotent_on_same_id():
    with Store(":memory:") as store:
        store.save_run(make_run("dup"))
        store.save_run(make_run("dup"))
        assert len(store.list_runs()) == 1


def test_corrupt_persisted_run_explains_recovery():
    with Store(":memory:") as store:
        store._conn.execute(
            "INSERT INTO runs (run_id, suite_name, data) VALUES (?, ?, ?)",
            ("damaged", "suite", "{not-json"),
        )
        store._conn.commit()

        with pytest.raises(sqlite3.DatabaseError) as caught:
            store.get_run("damaged")

    message = str(caught.value)
    assert "stored history" in message
    assert "Move the damaged history database aside" in message
    assert "agent-eval run" in message


def test_nested_corrupt_persisted_run_is_also_bounded():
    with Store(":memory:") as store:
        store._conn.execute(
            "INSERT INTO runs (run_id, suite_name, data) VALUES (?, ?, ?)",
            (
                "nested-damage",
                "suite",
                '{"run_id":"nested-damage","suite_name":"suite",'
                '"cases":[{"case_id":"c","passed":true,"score":1,"usage":7}]}',
            ),
        )
        store._conn.commit()

        with pytest.raises(sqlite3.DatabaseError) as caught:
            store.get_run("nested-damage")

    message = str(caught.value)
    assert "invalid (AttributeError)" in message
    assert "Move the damaged history database aside" in message
    assert "object has no attribute" not in message
