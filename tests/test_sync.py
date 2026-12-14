"""Tests for the producer-consumer synchronization module."""

import threading

import pytest

from simulator.sync import Sync
from simulator.sync.Sync import (
    DEFAULT_SETTINGS,
    SharedBuffer,
    _build_result,
    _put,
    _take,
    _validate_settings,
    run_with_sync,
    run_without_sync,
)


# ---------------------------------------------------------------------------
# Validation and small units
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("num_results,buffer_size,num_doctors", [
    (0, 1, 1),
    (1, 0, 1),
    (1, 1, 0),
    (-1, 1, 1),
    (1, -1, 1),
    (5, 2, 2),      # not divisible
    (6, 2, 4),      # not divisible
])
def test_invalid_settings_are_rejected(num_results, buffer_size, num_doctors):
    with pytest.raises(ValueError):
        _validate_settings(num_results, buffer_size, num_doctors)


@pytest.mark.parametrize("settings", [
    (1, 1, 1),
    (12, 5, 3),
    (100, 10, 10),
    (7, 3, 7),
])
def test_valid_settings_are_accepted(settings):
    _validate_settings(*settings)


def test_default_settings_are_valid():
    _validate_settings(DEFAULT_SETTINGS["num_results"],
                       DEFAULT_SETTINGS["buffer_size"],
                       DEFAULT_SETTINGS["num_doctors"])


def test_shared_buffer_initial_state():
    buf = SharedBuffer(4)
    assert buf.size == 4
    assert buf.slots == [None, None, None, None]
    assert buf.in_index == 0
    assert buf.out_index == 0
    assert buf.count == 0
    assert buf.events == []
    assert buf.consumed == []


def test_shared_buffer_log_records_steps():
    buf = SharedBuffer(2)
    buf.log("Laboratory", "Put", "R1")
    buf.log("Doctor 1", "Take", "R1")
    assert [e["step"] for e in buf.events] == [1, 2]
    assert buf.events[0]["thread"] == "Laboratory"
    assert buf.events[0]["action"] == "Put"
    assert buf.events[0]["item"] == "R1"
    assert buf.events[1]["item"] == "R1"


def test_put_and_take_single_threaded():
    buf = SharedBuffer(2)
    _put(buf, "R1", 0)
    assert buf.count == 1
    assert buf.slots[0] == "R1"
    assert buf.in_index == 1
    assert len(buf.events) == 1
    assert buf.events[0]["action"] == "Put"

    _take(buf, "Doctor 1", 0)
    assert buf.count == 0
    assert buf.slots[0] is None
    assert buf.out_index == 1
    assert buf.consumed == ["R1"]
    assert buf.events[-1]["action"] == "Take"
    assert buf.events[-1]["item"] == "R1"


@pytest.mark.parametrize("consumed,produced,count,expected", [
    (["R1", "R2"], ["R1", "R2"], 0, True),
    (["R1", "R1", "R2"], ["R1", "R2"], 0, False),
    (["R1"], ["R1", "R2"], 0, False),
    ([None, "R1"], ["R1"], 0, False),
    (["R1", "R2"], ["R1", "R2"], 1, False),
])
def test_build_result(consumed, produced, count, expected):
    buf = SharedBuffer(3)
    buf.consumed = list(consumed)
    buf.count = count
    res = _build_result(buf, list(produced))
    assert res["correct"] is expected
    assert res["produced"] == len(produced)
    assert res["consumed"] == len([x for x in consumed if x is not None])
    assert res["final_count"] == count
    assert res["empty_reads"] == consumed.count(None)


# ---------------------------------------------------------------------------
# Synchronized run: must always be correct
# ---------------------------------------------------------------------------
SYNC_CASES = [
    (1, 1, 1),
    (2, 1, 1),
    (2, 2, 1),
    (3, 1, 1),
    (3, 3, 1),
    (4, 1, 2),
    (4, 2, 2),
    (4, 4, 2),
    (6, 1, 3),
    (6, 2, 3),
    (6, 3, 3),
    (8, 2, 4),
    (8, 4, 4),
    (12, 5, 3),
    (12, 1, 4),
    (12, 4, 3),
    (24, 5, 4),
    (24, 3, 8),
    (100, 10, 10),
    (7, 3, 7),
]


@pytest.mark.parametrize("num_results,buffer_size,num_doctors", SYNC_CASES,
                         ids=lambda x: str(x))
def test_synchronized_run_is_always_correct(num_results, buffer_size, num_doctors):
    res = run_with_sync(num_results, buffer_size, num_doctors, delay=0)
    assert res["correct"] is True
    assert res["produced"] == num_results
    assert res["consumed"] == num_results
    assert res["final_count"] == 0
    assert res["duplicates"] == []
    assert res["lost"] == []
    assert res["empty_reads"] == 0

    assert len(res["events"]) == 2 * num_results
    actions = [e["action"] for e in res["events"]]
    assert actions.count("Put") == num_results
    assert actions.count("Take") == num_results


def test_synchronized_run_consumes_each_result_once():
    res = run_with_sync(24, 5, 4, delay=0)
    puts = [e["item"] for e in res["events"] if e["action"] == "Put"]
    takes = [e["item"] for e in res["events"] if e["action"] == "Take"]
    assert sorted(puts) == sorted(f"R{i + 1}" for i in range(24))
    assert sorted(takes) == sorted(puts)


# ---------------------------------------------------------------------------
# Unsynchronized run: structural checks + a forced deterministic race
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("num_results,buffer_size,num_doctors", [
    (1, 1, 1),
    (2, 1, 1),
    (3, 1, 1),
    (4, 2, 2),
    (6, 3, 3),
    (8, 2, 4),
    (12, 5, 3),
    (24, 5, 4),
])
def test_unsynchronized_run_returns_bounded_consistent_report(
        num_results, buffer_size, num_doctors):
    res = run_without_sync(num_results, buffer_size, num_doctors, delay=0)

    assert res["produced"] == num_results
    assert 0 <= res["consumed"] <= num_results
    assert -num_results <= res["final_count"] <= num_results
    assert set(res["lost"]) <= {f"R{i + 1}" for i in range(num_results)}
    assert all(x in {f"R{i + 1}" for i in range(num_results)}
               for x in res["duplicates"])
    assert 0 <= res["empty_reads"] <= num_results
    assert len(res["events"]) == 2 * num_results

    # This equality is the definition used by _build_result itself.
    assert res["correct"] == (
        res["final_count"] == 0
        and not res["duplicates"]
        and not res["lost"]
        and res["empty_reads"] == 0
    )


def test_forced_unsynchronized_puts_lose_an_update(monkeypatch):
    """Make both writers read count before either writes it.

    Without a mutex the classic read-modify-write race must lose one update.
    The barrier makes the interleaving deterministic instead of hoping the OS
    scheduler happens to produce it.
    """
    buf = SharedBuffer(2)
    barrier = threading.Barrier(2)

    def forced_sleep(_delay):
        barrier.wait(timeout=5)

    monkeypatch.setattr(Sync.time, "sleep", forced_sleep)

    errors = []

    def worker(item):
        try:
            _put(buf, item, 0)
        except BaseException as exc:  # pragma: no cover - diagnostic path
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=("R1",)),
               threading.Thread(target=worker, args=("R2",))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=5)
    assert all(not t.is_alive() for t in threads)
    assert errors == []

    assert buf.count == 1, "both writers must have read count == 0"
    assert sum(slot is not None for slot in buf.slots) == 1
    assert len(buf.events) == 2
