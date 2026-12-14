"""Specification tests for first fit, best fit and worst fit memory allocation."""

import pytest

from simulator.memory.Memory import (
    BLOCK_SIZE,
    FIXED_EXAMPLE,
    STRATEGIES,
    VARIABLE_EXAMPLE,
    VARIABLE_EXAMPLE_2,
    PatientFile,
    best_strategy,
    choose_hole,
    fixed_partitions,
    merge_holes,
    memory_stats,
    not_served,
    round_up,
    variable_partitions,
)
from reference import (
    choose_hole_reference,
    fixed_reference,
    random_fixed_case,
    random_variable_case,
    round_up_reference,
    variable_reference,
)


# ---------------------------------------------------------------------------
# Helpers shared by fixed and variable tests
# ---------------------------------------------------------------------------
def names(items):
    return [item.name if item is not None else None for item in items]


def layout_names(blocks):
    """Memory blocks as (start, size, name), suitable for comparison."""
    return [
        (start, size, payload.name if payload is not None else None)
        for start, size, payload in blocks
    ]


def file_sizes_from_events(events):
    """Load sizes by name; generated and example data use unique load names."""
    return {
        item.name: item.size
        for action, item in events
        if action == "load"
    }


def assert_map_covers_memory(blocks, memory_size, allow_zero_os=False):
    """A memory map must be sorted, contiguous, and cover the whole memory."""
    assert blocks[0][0] == 0
    end = 0
    previous_hole = False
    for start, size, payload in blocks:
        assert start == end
        assert size > 0 or (allow_zero_os and start == 0 and size == 0)
        end += size
        is_hole = payload is None
        assert not (is_hole and previous_hole), "adjacent holes were not coalesced"
        previous_hole = is_hole
    assert end == memory_size


def assert_fixed_invariants(result, partitions, files, strategy):
    owner = result["owner"]
    assert result["strategy"] == strategy
    assert result["partitions"] == list(partitions)
    assert len(owner) == len(partitions)
    assert result["placed"] == sum(1 for f in owner if f is not None)

    placed = [f for f in owner if f is not None]
    assert len({f.name for f in placed}) == len(placed), "a file was placed twice"
    for i, f in enumerate(owner):
        if f is not None:
            assert f.size <= partitions[i]

    waiting = result["waiting"]
    all_names = {f.name for f in files}
    assert {f.name for f in placed} | {f.name for f in waiting} == all_names
    assert {f.name for f in placed} & {f.name for f in waiting} == set()
    assert {f.name for f in result["blocked"]} <= {f.name for f in waiting}

    free_parts = [partitions[i] for i in range(len(partitions))
                  if owner[i] is None]
    total_free = sum(free_parts)
    assert result["total_free"] == total_free
    assert result["largest"] == max(free_parts, default=0)
    assert result["internal"] == sum(partitions[i] - owner[i].size
                                     for i in range(len(partitions))
                                     if owner[i] is not None)
    assert result["external"] in (0, total_free)
    if result["blocked"]:
        assert result["external"] == total_free
    else:
        assert result["external"] == 0
    assert all(f.size <= total_free for f in result["blocked"])

    used = sum(f.size for f in placed)
    assert result["utilization"] == pytest.approx(
        100 * used / sum(partitions))


def assert_variable_invariants(result, memory_size, os_size, events, block):
    layout = result["memory"]
    assert result["memory_size"] == memory_size
    assert result["os_size"] == os_size
    assert_map_covers_memory(layout, memory_size,
                             allow_zero_os=(os_size == 0))
    assert layout[0][2] is not None
    assert layout[0][2].name == "OS"
    assert layout[0][1] == os_size

    file_blocks = [b for b in layout
                   if b[2] is not None
                   and not getattr(b[2], "is_os", False)]
    loaded_names = [b[2].name for b in file_blocks]
    assert len(loaded_names) == len(set(loaded_names)), "duplicate names in memory"
    assert result["loaded"] == len(file_blocks)

    sizes = file_sizes_from_events(events)
    for _, size, f in file_blocks:
        assert f.name in sizes
        assert size == round_up_reference(sizes[f.name], block)
        assert size >= f.size

    internal = sum(b[1] - b[2].size for b in file_blocks)
    holes = [b[1] for b in layout if b[2] is None]
    total_free = sum(holes)
    largest = max(holes, default=0)

    assert result["internal"] == internal
    assert result["holes"] == holes
    assert result["total_free"] == total_free
    assert result["largest"] == largest
    assert result["external"] == total_free - largest
    expected_pct = 0 if total_free == 0 else 100 * (total_free - largest) / total_free
    assert result["ext_pct"] == pytest.approx(expected_pct)

    used = sum(b[2].size for b in file_blocks)
    assert result["utilization"] == pytest.approx(
        100 * used / (memory_size - os_size))

    load_names = {item.name for action, item in events if action == "load"}
    failed_names = {f["file"].name for f in result["failed"]}
    assert set(loaded_names) <= load_names
    assert failed_names <= load_names
    assert set(loaded_names) & failed_names == set()

    assert len(result["steps"]) == len(events)
    for step in result["steps"]:
        assert_map_covers_memory(step["map"], memory_size,
                                 allow_zero_os=(os_size == 0))


# ---------------------------------------------------------------------------
# Fixed partitions: one hand-checked example
# ---------------------------------------------------------------------------
EXPECTED_FIXED = {
    "First Fit": {
        "owner": ["F1", None, "F2", "F3", "F4", "F5", None],
        "waiting": ["F6"],
        "blocked": ["F6"],
        "internal": 520,
        "total_free": 280,
        "largest": 170,
        "external": 280,
        "placed": 5,
        "utilization": 100 * 650 / 1450,
    },
    "Best Fit": {
        "owner": ["F1", None, "F2", "F4", "F6", "F5", "F3"],
        "waiting": [],
        "blocked": [],
        "internal": 450,
        "total_free": 110,
        "largest": 110,
        "external": 0,
        "placed": 6,
        "utilization": 100 * 890 / 1450,
    },
    "Worst Fit": {
        "owner": [None, None, None, "F3", "F1", "F2", "F4"],
        "waiting": ["F5", "F6"],
        "blocked": ["F5", "F6"],
        "internal": 620,
        "total_free": 350,
        "largest": 140,
        "external": 350,
        "placed": 4,
        "utilization": 100 * 480 / 1450,
    },
}


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_fixed_example_matches_hand_calculation(strategy):
    res = fixed_partitions(FIXED_EXAMPLE["partitions"],
                           FIXED_EXAMPLE["files"], strategy)
    expected = EXPECTED_FIXED[strategy]
    assert names(res["owner"]) == expected["owner"]
    assert names(res["waiting"]) == expected["waiting"]
    assert names(res["blocked"]) == expected["blocked"]
    assert res["internal"] == expected["internal"]
    assert res["total_free"] == expected["total_free"]
    assert res["largest"] == expected["largest"]
    assert res["external"] == expected["external"]
    assert res["placed"] == expected["placed"]
    assert res["utilization"] == pytest.approx(expected["utilization"])
    assert_fixed_invariants(res, FIXED_EXAMPLE["partitions"],
                           FIXED_EXAMPLE["files"], strategy)


def test_fixed_empty_file_list():
    res = fixed_partitions([100, 50], [], "First Fit")
    assert res["owner"] == [None, None]
    assert res["waiting"] == []
    assert res["internal"] == 0
    assert res["total_free"] == 150
    assert res["largest"] == 100
    assert res["external"] == 0
    assert res["placed"] == 0
    assert res["utilization"] == 0


# ---------------------------------------------------------------------------
# Fixed partitions: randomized reference comparison
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("strategy", STRATEGIES)
@pytest.mark.parametrize("seed", range(100), ids=lambda s: f"seed{s:03d}")
def test_fixed_random_matches_reference(strategy, seed):
    partitions, files = random_fixed_case(seed)
    res = fixed_partitions(partitions, files, strategy)
    expected = fixed_reference(partitions, files, strategy)

    assert names(res["owner"]) == expected["owner"]
    assert names(res["waiting"]) == expected["waiting"]
    assert names(res["blocked"]) == expected["blocked"]
    assert res["internal"] == expected["internal"]
    assert res["total_free"] == expected["total_free"]
    assert res["largest"] == expected["largest"]
    assert res["external"] == expected["external"]
    assert res["placed"] == expected["placed"]
    assert res["utilization"] == pytest.approx(expected["utilization"])
    assert_fixed_invariants(res, partitions, files, strategy)


# ---------------------------------------------------------------------------
# Variable partitions: documented examples and randomized reference comparison
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("example", [VARIABLE_EXAMPLE, VARIABLE_EXAMPLE_2],
                         ids=["variable-1", "variable-2"])
@pytest.mark.parametrize("strategy", STRATEGIES)
def test_variable_examples_match_reference(example, strategy):
    res = variable_partitions(
        example["memory_size"], example["os_size"], example["events"],
        strategy, BLOCK_SIZE,
    )
    expected = variable_reference(
        example["memory_size"], example["os_size"], example["events"],
        strategy, BLOCK_SIZE,
    )
    assert layout_names(res["memory"]) == expected["memory"]
    assert res["loaded"] == expected["loaded"]
    assert res["internal"] == expected["internal"]
    assert res["holes"] == expected["holes"]
    assert res["total_free"] == expected["total_free"]
    assert res["largest"] == expected["largest"]
    assert res["external"] == expected["external"]
    assert res["ext_pct"] == pytest.approx(expected["ext_pct"])
    assert res["utilization"] == pytest.approx(expected["utilization"])
    assert [(f["file"].name, f["need"], f["total_free"], f["largest"],
             f["external"]) for f in res["failed"]] == [
        (f["name"], f["need"], f["total_free"], f["largest"], f["external"])
        for f in expected["failed"]
    ]
    assert_variable_invariants(res, example["memory_size"],
                              example["os_size"], example["events"],
                              BLOCK_SIZE)


@pytest.mark.parametrize("strategy", STRATEGIES)
@pytest.mark.parametrize("seed", range(200), ids=lambda s: f"seed{s:03d}")
def test_variable_random_matches_reference(strategy, seed):
    memory_size, os_size, events, block = random_variable_case(seed)
    res = variable_partitions(memory_size, os_size, events, strategy, block)
    expected = variable_reference(memory_size, os_size, events, strategy, block)

    assert layout_names(res["memory"]) == expected["memory"]
    assert res["loaded"] == expected["loaded"]
    assert res["internal"] == expected["internal"]
    assert res["holes"] == expected["holes"]
    assert res["total_free"] == expected["total_free"]
    assert res["largest"] == expected["largest"]
    assert res["external"] == expected["external"]
    assert res["ext_pct"] == pytest.approx(expected["ext_pct"])
    assert res["utilization"] == pytest.approx(expected["utilization"])
    assert [(f["file"].name, f["need"], f["total_free"], f["largest"],
             f["external"]) for f in res["failed"]] == [
        (f["name"], f["need"], f["total_free"], f["largest"], f["external"])
        for f in expected["failed"]
    ]
    assert_variable_invariants(res, memory_size, os_size, events, block)


def test_variable_examples_demonstrate_the_intended_strategy_comparison():
    """These are the comparisons the report and GUI screenshot rely on.

    In the first example Best Fit is the only strategy that serves every file;
    in the second example it is the only strategy that fails a load.
    """
    def failed(strategy, example):
        res = variable_partitions(
            example["memory_size"], example["os_size"], example["events"],
            strategy, BLOCK_SIZE,
        )
        return [f["file"].name for f in res["failed"]]

    assert failed("First Fit", VARIABLE_EXAMPLE) == ["F8"]
    assert failed("Best Fit", VARIABLE_EXAMPLE) == []
    assert failed("Worst Fit", VARIABLE_EXAMPLE) == ["F8"]

    assert failed("First Fit", VARIABLE_EXAMPLE_2) == []
    assert failed("Best Fit", VARIABLE_EXAMPLE_2) == ["F7"]
    assert failed("Worst Fit", VARIABLE_EXAMPLE_2) == []


def test_patient_file_named_os_is_treated_like_any_other_file():
    events = [("load", PatientFile("OS", 20, "Radiology"))]
    res = variable_partitions(100, 10, events, "First Fit")

    assert res["loaded"] == 1
    assert res["internal"] == 4                      # rounded 24 - 20
    assert res["utilization"] == pytest.approx(100 * 20 / 90)

    freed = variable_partitions(100, 10,
                                events + [("free", "OS")], "First Fit")
    assert "not in memory" not in freed["steps"][-1]["text"]
    assert freed["loaded"] == 0


def test_variable_zero_sized_os():
    res = variable_partitions(100, 0, [], "First Fit")
    assert res["memory"][0][0] == 0
    assert res["memory"][0][1] == 0
    assert res["memory"][0][2].name == "OS"
    assert res["holes"] == [100]
    assert res["total_free"] == 100
    assert res["external"] == 0
    assert res["internal"] == 0


def test_variable_free_unknown_name_is_reported_but_does_not_change_layout():
    events = [("free", "ghost")]
    res = variable_partitions(128, 16, events, "First Fit")
    assert "not in memory" in res["steps"][0]["text"]
    assert layout_names(res["memory"]) == [
        (0, 16, "OS"), (16, 112, None),
    ]


# ---------------------------------------------------------------------------
# Low-level helpers and validation
# ---------------------------------------------------------------------------
def test_choose_hole_first_best_worst_and_tie_breaking():
    holes = [(0, 100), (1, 200), (2, 100)]
    assert choose_hole(holes, 120, "First Fit") == 1
    assert choose_hole(holes, 120, "Best Fit") == 1
    assert choose_hole(holes, 120, "Worst Fit") == 1
    assert choose_hole(holes, 100, "First Fit") == 0
    assert choose_hole(holes, 100, "Best Fit") == 0   # first on a tie
    assert choose_hole(holes, 100, "Worst Fit") == 1
    assert choose_hole(holes, 250, "First Fit") is None
    assert choose_hole_reference(holes, 100, "Best Fit") == 0
    assert choose_hole_reference(holes, 100, "Worst Fit") == 1


def test_round_up_to_blocks():
    assert round_up(1, 8) == 8
    assert round_up(8, 8) == 8
    assert round_up(9, 8) == 16
    assert round_up(0, 8) == 0
    assert round_up_reference(17, 8) == 24


def test_merge_holes_coalesces_adjacent_holes():
    f = PatientFile("F1", 30)
    memory = [[0, 10, None], [10, 20, None], [30, 30, f], [60, 40, None]]
    merge_holes(memory)
    assert [(start, size) for start, size, _ in memory] == [
        (0, 30), (30, 30), (60, 40),
    ]
    memory[1][2] = None
    merge_holes(memory)
    assert [(start, size) for start, size, _ in memory] == [(0, 100)]


def test_memory_stats():
    os_file = PatientFile("OS", 10, "OS", is_os=True)
    f = PatientFile("F1", 15)
    memory = [[0, 10, os_file], [10, 20, f], [30, 20, None], [50, 10, None]]
    stats = memory_stats(memory, BLOCK_SIZE)
    assert stats["loaded"] == 1
    assert stats["internal"] == 5
    assert stats["holes"] == [20, 10]
    assert stats["total_free"] == 30
    assert stats["largest"] == 20
    assert stats["external"] == 10
    assert stats["ext_pct"] == pytest.approx(100 * 10 / 30)


def test_not_served_and_best_strategy_for_fixed():
    results = [fixed_partitions(FIXED_EXAMPLE["partitions"],
                                FIXED_EXAMPLE["files"], strategy)
               for strategy in STRATEGIES]
    assert [not_served(r) for r in results] == [1, 0, 2]
    assert best_strategy(results) == ["Best Fit"]


def test_not_served_and_best_strategy_for_variable():
    results = [variable_partitions(
        VARIABLE_EXAMPLE["memory_size"], VARIABLE_EXAMPLE["os_size"],
        VARIABLE_EXAMPLE["events"], strategy,
    ) for strategy in STRATEGIES]
    best = best_strategy(results)
    assert best
    assert set(best) <= set(STRATEGIES)
    for r in results:
        assert isinstance(not_served(r), int)
        assert not_served(r) == len(r["failed"])


@pytest.mark.parametrize("partitions,files", [
    ([], []),
    ([0], []),
    ([-5], []),
    ([100], [PatientFile("F1", 0)]),
    ([100], [PatientFile("F1", -1)]),
])
def test_fixed_invalid_inputs_are_rejected(partitions, files):
    with pytest.raises(ValueError):
        fixed_partitions(partitions, files, "First Fit")


def test_fixed_unknown_strategy_is_rejected():
    with pytest.raises(ValueError):
        fixed_partitions([100], [PatientFile("F1", 10)], "Next Fit")


@pytest.mark.parametrize("memory_size,os_size,events,block", [
    (100, 100, [], BLOCK_SIZE),
    (100, 120, [], BLOCK_SIZE),
    (100, -1, [], BLOCK_SIZE),
    (100, 10, [], 0),
    (100, 10, [], -8),
    (100, 10, [("load", PatientFile("F1", 0))], BLOCK_SIZE),
    (100, 10, [("load", PatientFile("F1", -5))], BLOCK_SIZE),
])
def test_variable_invalid_inputs_are_rejected(memory_size, os_size, events, block):
    with pytest.raises(ValueError):
        variable_partitions(memory_size, os_size, events, "First Fit", block)


def test_variable_unknown_action_is_rejected():
    with pytest.raises(ValueError):
        variable_partitions(100, 10, [("swap", "F1")], "First Fit")
