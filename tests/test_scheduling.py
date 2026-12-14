"""Specification tests for the five CPU scheduling algorithms."""

import pytest

from simulator.scheduling_part1.request import Request
from simulator.scheduling_part1.FCFS import fcfs
from simulator.scheduling_part1.SJF import sjf
from simulator.scheduling_part1.SRTF import srtf
from simulator.scheduling_part1.Priority import priority_schedule
from simulator.scheduling_part1.RoundRobin import round_robin
from reference import scheduling_reference, random_scheduling_case


ALGORITHMS = {
    "FCFS": fcfs,
    "SJF": sjf,
    "SRTF": srtf,
    "Priority": priority_schedule,
    "Round Robin": round_robin,
}
ALGO_NAMES = list(ALGORITHMS)


def run_algorithm(name, requests, quantum=2):
    if name == "Round Robin":
        return round_robin(requests, quantum=quantum)
    return ALGORITHMS[name](requests)


def build_requests(case):
    return [
        Request(case["names"][i], case["arrivals"][i], case["bursts"][i],
                case["priorities"][i], case["departments"][i])
        for i in range(len(case["names"]))
    ]


def expected_for(case, algorithm):
    return scheduling_reference(
        case["arrivals"], case["bursts"], case["priorities"],
        algorithm, case["quantum"],
    )


def assert_matches_reference(requests, procs, expected):
    assert len(procs) == len(requests)
    by_name = {p.name: p for p in procs}
    assert len(by_name) == len(requests), "an algorithm returned a duplicate request"

    for i, request in enumerate(requests):
        p = by_name[request.name]
        assert p.completion_time == expected["completion"][i]
        assert p.response_time == expected["response"][i]
        assert p.turnaround_time == expected["turnaround"][i]
        assert p.waiting_time == expected["waiting"][i]

        # Textbook identities that must hold for every algorithm.
        assert p.completion_time >= p.Arrival_Time + p.burst_time
        assert p.turnaround_time == p.completion_time - p.Arrival_Time
        assert p.waiting_time == p.turnaround_time - p.burst_time
        assert p.waiting_time >= 0
        assert p.response_time >= 0
        assert p.response_time <= p.waiting_time
        assert p.is_handled() is True


# ---------------------------------------------------------------------------
# Hand-checked example (the one printed by main.py)
# ---------------------------------------------------------------------------
MAIN_CASE = {
    "names": ["P1", "P2", "P3", "P4"],
    "arrivals": [0, 2, 4, 6],
    "bursts": [8, 4, 5, 3],
    "priorities": [1, 2, 3, 4],
    "departments": ["Emergency", "Laboratory", "Radiology", "Pharmacy"],
    "quantum": 2,
}

MAIN_EXPECTED = {
    "FCFS": {
        "P1": (8, 8, 0, 0),
        "P2": (12, 10, 6, 6),
        "P3": (17, 13, 8, 8),
        "P4": (20, 14, 11, 11),
    },
    "SJF": {
        "P1": (8, 8, 0, 0),
        "P2": (15, 13, 9, 9),
        "P3": (20, 16, 11, 11),
        "P4": (11, 5, 2, 2),
    },
    "SRTF": {
        "P1": (20, 20, 12, 0),
        "P2": (6, 4, 0, 0),
        "P3": (14, 10, 5, 5),
        "P4": (9, 3, 0, 0),
    },
    "Priority": {
        "P1": (8, 8, 0, 0),
        "P2": (12, 10, 6, 6),
        "P3": (17, 13, 8, 8),
        "P4": (20, 14, 11, 11),
    },
    "Round Robin": {
        "P1": (19, 19, 11, 0),
        "P2": (10, 8, 4, 0),
        "P3": (20, 16, 11, 2),
        "P4": (17, 11, 8, 4),
    },
}

# (completion, turnaround, waiting, response) keyed by process name
IDLE_CASE = {
    "names": ["B", "A", "C"],
    "arrivals": [0, 5, 10],
    "bursts": [2, 3, 1],
    "priorities": [1, 1, 1],
    "departments": ["Emergency", "Laboratory", "Pharmacy"],
    "quantum": 2,
}
IDLE_EXPECTED = {
    "B": (2, 2, 0, 0),
    "A": (8, 3, 0, 0),
    "C": (11, 1, 0, 0),
}


@pytest.mark.parametrize("algorithm", ALGO_NAMES)
def test_main_example_matches_hand_calculation(algorithm):
    requests = build_requests(MAIN_CASE)
    procs = run_algorithm(algorithm, requests, MAIN_CASE["quantum"])
    actual = {
        p.name: (p.completion_time, p.turnaround_time,
                 p.waiting_time, p.response_time)
        for p in procs
    }
    assert actual == MAIN_EXPECTED[algorithm]


@pytest.mark.parametrize("algorithm", ["FCFS", "SJF", "SRTF", "Round Robin"])
def test_idle_gaps_are_jumped_without_affecting_metrics(algorithm):
    requests = build_requests(IDLE_CASE)
    procs = run_algorithm(algorithm, requests, IDLE_CASE["quantum"])
    actual = {
        p.name: (p.completion_time, p.turnaround_time,
                 p.waiting_time, p.response_time)
        for p in procs
    }
    assert actual == IDLE_EXPECTED


# ---------------------------------------------------------------------------
# Randomized comparison against the independent reference simulator
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("algorithm", ALGO_NAMES)
@pytest.mark.parametrize("seed", range(250), ids=lambda s: f"seed{s:03d}")
def test_random_schedule_matches_reference(algorithm, seed):
    case = random_scheduling_case(seed)
    requests = build_requests(case)
    procs = run_algorithm(algorithm, requests, case["quantum"])
    assert_matches_reference(requests, procs, expected_for(case, algorithm))


@pytest.mark.parametrize("algorithm", ALGO_NAMES)
@pytest.mark.parametrize("seed", range(20), ids=lambda s: f"seed{s:03d}")
def test_random_schedule_satisfies_time_ordering(algorithm, seed):
    """No process may finish before its burst has actually been served."""
    case = random_scheduling_case(seed)
    requests = build_requests(case)
    procs = run_algorithm(algorithm, requests, case["quantum"])

    expected = expected_for(case, algorithm)
    last_completion = max(p.completion_time for p in procs)
    assert last_completion <= max(case["arrivals"]) + sum(case["bursts"])
    assert last_completion == max(expected["completion"])


# ---------------------------------------------------------------------------
# Interface / state behavior
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("algorithm", ALGO_NAMES)
def test_empty_input_returns_empty_list(algorithm):
    assert run_algorithm(algorithm, []) == []


@pytest.mark.parametrize("algorithm", ALGO_NAMES)
def test_algorithm_resets_previous_results(algorithm):
    requests = build_requests(MAIN_CASE)
    for r in requests:
        r.completion_time = 999
        r.waiting_time = 999
        r.turnaround_time = 999
        r.response_time = 999
        r.remaining_time = 0
        r.handled = True

    procs = run_algorithm(algorithm, requests, 2)
    assert all(p.completion_time < 999 for p in procs)
    assert all(p.waiting_time < 999 for p in procs)
    assert all(p.turnaround_time < 999 for p in procs)
    assert all(p.response_time < 999 for p in procs)


@pytest.mark.parametrize("algorithm", ALGO_NAMES)
def test_algorithm_is_deterministic(algorithm):
    first = run_algorithm(algorithm, build_requests(MAIN_CASE), 2)
    second = run_algorithm(algorithm, build_requests(MAIN_CASE), 2)
    first_metrics = [(p.name, p.completion_time, p.waiting_time,
                      p.turnaround_time, p.response_time) for p in first]
    second_metrics = [(p.name, p.completion_time, p.waiting_time,
                       p.turnaround_time, p.response_time) for p in second]
    assert first_metrics == second_metrics


@pytest.mark.parametrize("algorithm", ALGO_NAMES)
def test_algorithm_does_not_reorder_the_input_list(algorithm):
    requests = build_requests(MAIN_CASE)
    identities = [id(r) for r in requests]
    run_algorithm(algorithm, requests, 2)
    assert [id(r) for r in requests] == identities


@pytest.mark.parametrize("algorithm", ALGO_NAMES)
def test_algorithm_sets_handled_on_every_request(algorithm):
    requests = build_requests(MAIN_CASE)
    procs = run_algorithm(algorithm, requests, 2)
    assert all(p.handled for p in procs)
    assert {p.name for p in procs} == {r.name for r in requests}
