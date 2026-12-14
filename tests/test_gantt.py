"""Tests for turning scheduler execution logs into Gantt charts."""

import pytest

from simulator.scheduling_part1.request import Request
from simulator.scheduling_part1.FCFS import fcfs
from simulator.scheduling_part1.SJF import sjf
from simulator.scheduling_part1.SRTF import srtf
from simulator.scheduling_part1.Priority import priority_schedule
from simulator.scheduling_part1.RoundRobin import round_robin
from simulator.scheduling_part1.GenerateGannt import build_gantt, run_with_gantt
from reference import random_scheduling_case


ALGORITHMS = {
    "FCFS": fcfs,
    "SJF": sjf,
    "SRTF": srtf,
    "Priority": priority_schedule,
    "Round Robin": round_robin,
}
ALGO_NAMES = list(ALGORITHMS)


def build_requests(case):
    return [
        Request(case["names"][i], case["arrivals"][i], case["bursts"][i],
                case["priorities"][i], case["departments"][i])
        for i in range(len(case["names"]))
    ]


def algorithm_callable(name, case):
    if name == "Round Robin":
        return lambda requests: round_robin(requests, quantum=case["quantum"])
    return ALGORITHMS[name]


def test_build_gantt_empty_log():
    assert build_gantt([]) == []


def test_build_gantt_single_block():
    p = Request("P1", 0, 3, 1)
    assert build_gantt([(p, 3)]) == [("P1", 0, 3)]


def test_build_gantt_inserts_idle_before_late_arrival():
    p = Request("P1", 4, 2, 1)
    assert build_gantt([(p, 2)]) == [("IDLE", 0, 4), ("P1", 4, 6)]


def test_build_gantt_joins_contiguous_runs_of_same_process():
    p = Request("P1", 0, 4, 1)
    assert build_gantt([(p, 1), (p, 1), (p, 2)]) == [("P1", 0, 4)]


def test_build_gantt_keeps_preempted_runs_separate():
    p1 = Request("P1", 0, 4, 1)
    p2 = Request("P2", 0, 2, 2)
    assert build_gantt([(p1, 2), (p2, 2), (p1, 2)]) == [
        ("P1", 0, 2), ("P2", 2, 4), ("P1", 4, 6),
    ]


@pytest.mark.parametrize("algorithm", ALGO_NAMES)
def test_run_with_gantt_empty_request_list(algorithm):
    procs, gantt = run_with_gantt(ALGORITHMS[algorithm], [])
    assert procs == []
    assert gantt == []


@pytest.mark.parametrize("algorithm", ALGO_NAMES)
@pytest.mark.parametrize("seed", range(40), ids=lambda s: f"seed{s:03d}")
def test_gantt_is_consistent_with_algorithm_metrics(algorithm, seed, capsys):
    case = random_scheduling_case(seed)
    requests = build_requests(case)
    procs, gantt = run_with_gantt(algorithm_callable(algorithm, case), requests)

    assert "Warning:" not in capsys.readouterr().out
    assert gantt, "a non-empty request list must produce a chart"
    assert gantt[0][1] == 0
    assert gantt[-1][2] == max(p.completion_time for p in procs)
    assert gantt[-1][2] == max(g[2] for g in gantt)

    # The chart is a continuous timeline: every block starts where the
    # previous one ended (IDLE blocks fill the gaps).
    for previous, current in zip(gantt, gantt[1:]):
        assert current[1] == previous[2]
        assert previous[2] > previous[1]
        assert previous[0] != current[0] or previous[0] == "IDLE"

    names = {p.name for p in procs}
    for name, start, end in gantt:
        assert name == "IDLE" or name in names
        assert end > start

    for p in procs:
        blocks = [g for g in gantt if g[0] == p.name]
        assert blocks, f"{p.name} never appears in the chart"
        assert sum(end - start for _, start, end in blocks) == p.burst_time
        assert max(end for _, _, end in blocks) == p.completion_time

        first_start = min(start for _, start, _ in blocks)
        assert first_start >= p.Arrival_Time
        assert first_start - p.Arrival_Time == p.response_time
        assert p.waiting_time == p.completion_time - p.Arrival_Time - p.burst_time

    # Busy blocks contain exactly the total burst time; IDLE contains the rest.
    busy = sum(end - start for name, start, end in gantt if name != "IDLE")
    assert busy == sum(p.burst_time for p in procs)


@pytest.mark.parametrize("algorithm", ["FCFS", "SJF", "SRTF", "Priority", "Round Robin"])
def test_gantt_has_no_zero_length_blocks(algorithm):
    case = random_scheduling_case(123)
    requests = build_requests(case)
    _, gantt = run_with_gantt(algorithm_callable(algorithm, case), requests)
    assert all(end > start for _, start, end in gantt)
