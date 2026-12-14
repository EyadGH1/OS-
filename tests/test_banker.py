"""Specification tests for the Banker's deadlock-avoidance module."""

import copy
import random

import pytest

from simulator.deadlock.Banker import (
    SAFE_EXAMPLE,
    UNSAFE_EXAMPLE,
    calculate_need,
    request_resources,
    safety_algorithm,
)
from reference import brute_force_safe, needs, random_banker_state


TEXTBOOK_STATE = {
    "processes": ["P0", "P1", "P2", "P3", "P4"],
    "devices": ["A", "B", "C"],
    "available": [3, 3, 2],
    "allocation": [
        [0, 1, 0],
        [2, 0, 0],
        [3, 0, 2],
        [2, 1, 1],
        [0, 0, 2],
    ],
    "max_need": [
        [7, 5, 3],
        [3, 2, 2],
        [9, 0, 2],
        [2, 2, 2],
        [4, 3, 3],
    ],
}


def assert_valid_sequence(sequence, available, max_need, allocation, processes):
    """Replay a safe sequence and prove every claim it makes."""
    assert sorted(sequence) == sorted(processes)
    need = needs(max_need, allocation)
    work = list(available)
    for name in sequence:
        i = processes.index(name)
        assert all(need[i][j] <= work[j] for j in range(len(work)))
        work = [work[j] + allocation[i][j] for j in range(len(work))]


def test_calculate_need():
    assert calculate_need([[7, 5, 3], [3, 2, 2]],
                          [[0, 1, 0], [2, 0, 0]]) == [
        [7, 4, 3],
        [1, 2, 2],
    ]


def test_safe_example_is_safe_with_a_valid_sequence():
    res = safety_algorithm(
        SAFE_EXAMPLE["available"],
        SAFE_EXAMPLE["max_need"],
        SAFE_EXAMPLE["allocation"],
        SAFE_EXAMPLE["processes"],
    )
    assert res["safe"] is True
    assert res["unfinished"] == []
    assert sorted(res["safe_sequence"]) == sorted(SAFE_EXAMPLE["processes"])
    assert_valid_sequence(
        res["safe_sequence"], SAFE_EXAMPLE["available"],
        SAFE_EXAMPLE["max_need"], SAFE_EXAMPLE["allocation"],
        SAFE_EXAMPLE["processes"],
    )


def test_safe_example_trace_is_internally_consistent():
    res = safety_algorithm(
        SAFE_EXAMPLE["available"],
        SAFE_EXAMPLE["max_need"],
        SAFE_EXAMPLE["allocation"],
        SAFE_EXAMPLE["processes"],
    )
    need = calculate_need(SAFE_EXAMPLE["max_need"], SAFE_EXAMPLE["allocation"])
    work = list(SAFE_EXAMPLE["available"])
    assert [s["process"] for s in res["steps"]] == res["safe_sequence"]

    for index, step in enumerate(res["steps"], 1):
        i = SAFE_EXAMPLE["processes"].index(step["process"])
        assert step["step"] == index
        assert step["need"] == need[i]
        assert step["allocation"] == SAFE_EXAMPLE["allocation"][i]
        assert step["work_before"] == work
        work = [work[j] + SAFE_EXAMPLE["allocation"][i][j]
                for j in range(len(work))]
        assert step["work_after"] == work


def test_unsafe_example_is_unsafe():
    res = safety_algorithm(
        UNSAFE_EXAMPLE["available"],
        UNSAFE_EXAMPLE["max_need"],
        UNSAFE_EXAMPLE["allocation"],
        UNSAFE_EXAMPLE["processes"],
    )
    assert res["safe"] is False
    assert res["safe_sequence"] == []
    assert res["unfinished"]
    assert set(res["unfinished"]) <= set(UNSAFE_EXAMPLE["processes"])
    assert set(res["unfinished"]) | {
        s["process"] for s in res["steps"]
    } == set(UNSAFE_EXAMPLE["processes"])


def test_textbook_state_is_safe():
    res = safety_algorithm(
        TEXTBOOK_STATE["available"],
        TEXTBOOK_STATE["max_need"],
        TEXTBOOK_STATE["allocation"],
        TEXTBOOK_STATE["processes"],
    )
    assert res["safe"] is True
    assert_valid_sequence(
        res["safe_sequence"], TEXTBOOK_STATE["available"],
        TEXTBOOK_STATE["max_need"], TEXTBOOK_STATE["allocation"],
        TEXTBOOK_STATE["processes"],
    )


def test_textbook_grant_keeps_state_safe():
    res = request_resources(
        TEXTBOOK_STATE["available"],
        TEXTBOOK_STATE["max_need"],
        TEXTBOOK_STATE["allocation"],
        "P1",
        [1, 0, 2],
        TEXTBOOK_STATE["processes"],
    )
    assert res["granted"] is True
    assert res["available"] == [2, 3, 0]
    assert res["allocation"][1] == [3, 0, 2]
    assert res["need"][1] == [0, 2, 0]
    assert_valid_sequence(
        res["safe_sequence"], res["available"],
        TEXTBOOK_STATE["max_need"], res["allocation"],
        TEXTBOOK_STATE["processes"],
    )


def test_textbook_request_denied_because_it_would_be_unsafe():
    res = request_resources(
        TEXTBOOK_STATE["available"],
        TEXTBOOK_STATE["max_need"],
        TEXTBOOK_STATE["allocation"],
        "P4",
        [3, 3, 0],
        TEXTBOOK_STATE["processes"],
    )
    assert res["granted"] is False
    assert "UNSAFE" in res["reason"]
    assert res["available"] == TEXTBOOK_STATE["available"]
    assert res["allocation"] == TEXTBOOK_STATE["allocation"]


def test_request_denied_when_larger_than_remaining_need():
    res = request_resources(
        SAFE_EXAMPLE["available"],
        SAFE_EXAMPLE["max_need"],
        SAFE_EXAMPLE["allocation"],
        "Radiology",
        [7, 0, 0],
        SAFE_EXAMPLE["processes"],
    )
    assert res["granted"] is False
    assert "Need" in res["reason"]
    assert res["available"] == SAFE_EXAMPLE["available"]
    assert res["allocation"] == SAFE_EXAMPLE["allocation"]


def test_request_denied_when_larger_than_available():
    res = request_resources(
        TEXTBOOK_STATE["available"],
        TEXTBOOK_STATE["max_need"],
        TEXTBOOK_STATE["allocation"],
        "P0",
        [4, 0, 0],
        TEXTBOOK_STATE["processes"],
    )
    assert res["granted"] is False
    assert "Insufficient" in res["reason"]
    assert res["available"] == TEXTBOOK_STATE["available"]


def test_granted_request_returns_new_lists_without_aliasing_inputs():
    available = copy.deepcopy(SAFE_EXAMPLE["available"])
    allocation = copy.deepcopy(SAFE_EXAMPLE["allocation"])
    max_need = copy.deepcopy(SAFE_EXAMPLE["max_need"])

    res = request_resources(available, max_need, allocation, "Laboratory",
                            [1, 0, 2], SAFE_EXAMPLE["processes"])
    assert res["granted"] is True
    assert available == SAFE_EXAMPLE["available"]
    assert allocation == SAFE_EXAMPLE["allocation"]

    # Mutating the returned state must not touch the caller's state.
    res["available"][0] = 999
    res["allocation"][0][0] = 999
    assert available == SAFE_EXAMPLE["available"]
    assert allocation == SAFE_EXAMPLE["allocation"]


# ---------------------------------------------------------------------------
# Validation errors
# ---------------------------------------------------------------------------
VALID = ([3, 3, 4], [[7, 5, 3], [3, 2, 2]], [[0, 1, 0], [2, 0, 0]])


@pytest.mark.parametrize("available,max_need,allocation", [
    ([], [[1]], [[1]]),
    ([1], [], [[1]]),
    ([1], [[1]], []),
    ([1], [[1], [1]], [[1]]),
    ([1], [[1]], [[1], [1]]),
    ([-1], [[1]], [[1]]),
    ([1], [[1]], [[-1]]),
    ([1], [[-1]], [[0]]),
    ([1, 1], [[1]], [[1]]),
    ([1, 1], [[1, 0]], [[1]]),
    ([1], [[2]], [[3]]),
])
def test_invalid_states_are_rejected(available, max_need, allocation):
    with pytest.raises(ValueError):
        safety_algorithm(available, max_need, allocation)


def test_process_name_count_must_match_state():
    with pytest.raises(ValueError):
        safety_algorithm(VALID[0], VALID[1], VALID[2], ["only-one"])


@pytest.mark.parametrize("req_vector", [
    [1, 0],          # wrong length
    [-1, 0, 0],      # negative
])
def test_invalid_request_vectors_are_rejected(req_vector):
    with pytest.raises(ValueError):
        request_resources(VALID[0], VALID[1], VALID[2], 0, req_vector, ["A", "B"])


def test_unknown_department_is_rejected():
    with pytest.raises(ValueError):
        request_resources(VALID[0], VALID[1], VALID[2], "Cardiology",
                          [0, 0, 0], ["A", "B"])


@pytest.mark.parametrize("index", [-1, 2, 99])
def test_invalid_department_index_is_rejected(index):
    with pytest.raises(ValueError):
        request_resources(VALID[0], VALID[1], VALID[2], index,
                          [0, 0, 0], ["A", "B"])


# ---------------------------------------------------------------------------
# Randomized exhaustive-oracle comparison
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("seed", range(600), ids=lambda s: f"seed{s:03d}")
def test_random_banker_state_matches_brute_force(seed):
    state = random_banker_state(seed)
    available = state["available"]
    allocation = state["allocation"]
    max_need = state["max_need"]
    processes = state["processes"]
    expected_need = needs(max_need, allocation)

    res = safety_algorithm(available, max_need, allocation, processes)
    safe, sequence = brute_force_safe(available, max_need, allocation)

    assert res["need"] == expected_need
    assert res["safe"] == safe
    if safe:
        assert sorted(res["safe_sequence"]) == sorted(processes)
        assert_valid_sequence(res["safe_sequence"], available,
                              max_need, allocation, processes)
        assert res["unfinished"] == []
    else:
        assert res["safe_sequence"] == []
        assert res["unfinished"]
        assert set(res["unfinished"]) | {
            s["process"] for s in res["steps"]
        } == set(processes)

    # Pick a request that is always within Need; then compare whether the
    # implementation grants it to the brute-force definition of safety.
    rng = random.Random(seed + 10_000)
    i = rng.randrange(len(processes))
    request = [rng.randint(0, expected_need[i][j])
               for j in range(len(available))]

    original_available = copy.deepcopy(available)
    original_allocation = copy.deepcopy(allocation)
    got = request_resources(available, max_need, allocation, i, request,
                            processes)

    if any(request[j] > available[j] for j in range(len(available))):
        assert got["granted"] is False
        assert "Insufficient" in got["reason"]
        assert got["available"] == original_available
        assert got["allocation"] == original_allocation
        return

    new_available = [available[j] - request[j]
                     for j in range(len(available))]
    new_allocation = copy.deepcopy(allocation)
    new_allocation[i] = [allocation[i][j] + request[j]
                         for j in range(len(available))]
    expected_safe, _ = brute_force_safe(new_available, max_need, new_allocation)

    assert got["granted"] is expected_safe
    if expected_safe:
        assert got["available"] == new_available
        assert got["allocation"] == new_allocation
        assert got["need"] == needs(max_need, new_allocation)
        assert_valid_sequence(got["safe_sequence"], new_available,
                              max_need, new_allocation, processes)
    else:
        assert "UNSAFE" in got["reason"]
        assert got["available"] == original_available
        assert got["allocation"] == original_allocation

    # The caller's data must never be mutated, whatever the decision was.
    assert available == original_available
    assert allocation == original_allocation
