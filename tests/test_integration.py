"""End-to-end checks for the modules the simulator joins together."""

import pytest

import main
from simulator.scheduling_part1.request import Request
from simulator.scheduling_part1.FCFS import fcfs
from simulator.scheduling_part1.SJF import sjf
from simulator.scheduling_part1.SRTF import srtf
from simulator.scheduling_part1.Priority import priority_schedule
from simulator.scheduling_part1.RoundRobin import round_robin
from simulator.deadlock.Banker import SAFE_EXAMPLE, UNSAFE_EXAMPLE
from simulator.memory.Memory import FIXED_EXAMPLE, VARIABLE_EXAMPLE
from simulator.sync.Sync import run_with_sync


ALGORITHMS = {
    "FCFS": fcfs,
    "SJF": sjf,
    "SRTF": srtf,
    "Priority": priority_schedule,
    "Round Robin": lambda requests: round_robin(requests, quantum=2),
}


def main_requests():
    return [
        Request("P1", 0, 8, 1, "Emergency"),
        Request("P2", 2, 4, 2, "Laboratory"),
        Request("P3", 4, 5, 3, "Radiology"),
        Request("P4", 6, 3, 4, "Pharmacy"),
    ]


def test_all_backend_modules_import():
    import simulator.scheduling_part1.FCFS          # noqa: F401
    import simulator.scheduling_part1.SJF           # noqa: F401
    import simulator.scheduling_part1.SRTF          # noqa: F401
    import simulator.scheduling_part1.Priority      # noqa: F401
    import simulator.scheduling_part1.RoundRobin    # noqa: F401
    import simulator.deadlock.Banker        # noqa: F401
    import simulator.memory.Memory          # noqa: F401
    import simulator.sync.Sync              # noqa: F401
    import simulator.scheduling_part1.GenerateGannt # noqa: F401
    import simulator.scheduling_part1.compare       # noqa: F401


@pytest.mark.parametrize("name", list(ALGORITHMS))
def test_main_sample_requests_can_run_through_every_algorithm(name):
    requests = main_requests()
    procs = ALGORITHMS[name](requests)
    assert len(procs) == 4
    assert all(p.completion_time > 0 for p in procs)
    assert all(p.handled for p in procs)
    assert all(p.waiting_time >= 0 for p in procs)
    assert all(p.turnaround_time >= p.burst_time for p in procs)


@pytest.mark.parametrize("name,algorithm", list(ALGORITHMS.items()))
def test_main_print_results_renders_a_complete_table(name, algorithm, capsys):
    main.print_results(name, algorithm(main_requests()))
    output = capsys.readouterr().out
    assert f"--- {name} ---" in output
    for field in ("Process", "Dept", "AT", "BT", "Pri", "CT", "TAT", "WT", "RT"):
        assert field in output
    for process in ("P1", "P2", "P3", "P4"):
        assert process in output


def test_main_deadlock_section_runs(capsys):
    main.print_deadlock_results()
    output = capsys.readouterr().out
    assert "Deadlock" in output
    assert "Safe Example   -> Safe: True" in output
    assert "Unsafe Example -> Safe: False" in output
    assert "Request [1, 0, 2] by Laboratory" in output
    assert "Granted" in output


def test_main_memory_section_runs(capsys):
    main.print_memory_results()
    output = capsys.readouterr().out
    assert "Real Memory" in output
    assert "Comparison: fixed partitions" in output
    assert "Comparison: variable partitions" in output
    assert "First Fit" in output
    assert "Best Fit" in output
    assert "Worst Fit" in output


def test_main_sync_section_runs(capsys):
    main.print_sync_results()
    output = capsys.readouterr().out
    assert "Synchronization" in output
    assert "Without Sync" in output
    assert "With Mutex + Semaphores" in output
    assert "Correct: True" in output


def test_compare_module_runs_every_algorithm(capsys):
    from simulator.scheduling_part1 import compare

    for name, data in compare.tests[:2]:
        compare.compare(name, data)
    output = capsys.readouterr().out
    assert output.count("---") >= 2
    for algorithm in ("FCFS", "SJF", "SRTF", "Priority", "Round Robin"):
        assert algorithm in output


def test_requests_can_be_reused_across_algorithms():
    requests = main_requests()
    first = fcfs(requests)
    first_metrics = {p.name: (p.completion_time, p.waiting_time)
                     for p in first}

    second = srtf(requests)
    assert {p.name for p in second} == {r.name for r in requests}
    assert all(p.completion_time > 0 for p in second)

    # Re-running FCFS on the same objects must reproduce the first run.
    third = fcfs(requests)
    assert {p.name: (p.completion_time, p.waiting_time)
            for p in third} == first_metrics


def test_banker_examples_are_still_valid_after_other_modules_run():
    from simulator.deadlock.Banker import safety_algorithm

    fcfs(main_requests())
    run_with_sync(6, 2, 3, delay=0)

    safe = safety_algorithm(
        SAFE_EXAMPLE["available"], SAFE_EXAMPLE["max_need"],
        SAFE_EXAMPLE["allocation"], SAFE_EXAMPLE["processes"],
    )
    unsafe = safety_algorithm(
        UNSAFE_EXAMPLE["available"], UNSAFE_EXAMPLE["max_need"],
        UNSAFE_EXAMPLE["allocation"], UNSAFE_EXAMPLE["processes"],
    )
    assert safe["safe"] is True
    assert unsafe["safe"] is False


def test_memory_examples_are_independent_between_calls():
    from simulator.memory.Memory import fixed_partitions, variable_partitions

    a = fixed_partitions(FIXED_EXAMPLE["partitions"], FIXED_EXAMPLE["files"],
                         "First Fit")
    b = fixed_partitions(FIXED_EXAMPLE["partitions"], FIXED_EXAMPLE["files"],
                         "First Fit")
    assert a["internal"] == b["internal"]
    assert [f.name if f else None for f in a["owner"]] == [
        f.name if f else None for f in b["owner"]
    ]

    x = variable_partitions(VARIABLE_EXAMPLE["memory_size"],
                            VARIABLE_EXAMPLE["os_size"],
                            VARIABLE_EXAMPLE["events"], "Best Fit")
    y = variable_partitions(VARIABLE_EXAMPLE["memory_size"],
                            VARIABLE_EXAMPLE["os_size"],
                            VARIABLE_EXAMPLE["events"], "Best Fit")
    assert x["holes"] == y["holes"]
    assert [block[1] for block in x["memory"]] == [
        block[1] for block in y["memory"]
    ]
