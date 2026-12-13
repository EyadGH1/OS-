# Hospital Server OS Simulator — pytest suite

Specification-first tests for the complete backend of the simulator.

The simulator's **Testing** tab runs this same suite from the GUI and streams
pytest output into a live console (with an optional verbose mode).

## Run

From the repository root, either:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

or without creating a virtual environment:

```bash
uv run --with pytest pytest
```

Everything runs headless. No Tkinter window is opened and no PNG is rendered.

## Layout

| File | Covers |
|---|---|
| `test_request.py` | `Request` fields, getters, handled flag, reset |
| `test_scheduling.py` | FCFS, SJF, SRTF, Priority, Round Robin — hand-checked examples plus randomized comparison with an independent simulator |
| `test_gantt.py` | `GenerateGannt.build_gantt` / `run_with_gantt`: contiguous timeline, idle gaps, preemption, completion times |
| `test_banker.py` | safety algorithm, safe sequence replay, request algorithm, validation, randomized comparison with exhaustive permutation search |
| `test_memory.py` | first/best/worst fit fixed and variable partitions, fragmentation accounting, coalescing, layout invariants, randomized reference comparison |
| `test_sync.py` | settings validation, buffer operations, result accounting, synchronized runs, structural checks on the racy run, one forced deterministic lost-update race |
| `test_integration.py` | `main.py` sections, cross-algorithm reuse, examples remaining valid after other modules run |
| `reference.py` | Independent oracles; imports no production algorithm module |

Most randomized tests are parameterized by a fixed seed, so a failure is
reproducible from its test id (for example
`tests/test_memory.py::test_variable_random_matches_reference[seed042-Best Fit]`).

## Scope and deliberate exclusions

- **GUI**: `frontend.py` is not instantiated. Its input validation and parsing
  are exercised indirectly through the backend modules, but widget behaviour is
  not tested.
- **Invalid scheduling input**: backend schedulers do not validate
  `burst_time <= 0` or `quantum <= 0`; `SRTF`, `Priority` and `RoundRobin` can
  loop forever on those values. The GUI rejects them, so the suite only feeds
  valid scheduling input. A process with a non-positive burst or a non-positive
  quantum must be rejected before calling the scheduler.
- **Unsynchronized run**: it is intentionally racy. The suite checks its report
  is structurally consistent and separately forces the classic read-modify-write
  interleaving with a barrier; it does not assert that every normal racy run
  loses data.
- **Sync workload restriction**: `run_with_sync` / `run_without_sync` require
  `num_results` to be divisible by `num_doctors`. The suite treats that as the
  current contract.

## Memory OS block

`Memory.PatientFile` now carries an explicit `is_os` marker. The operating
system block uses it, so a patient file named `OS` behaves like any other file
(and can be freed). The former xfail test is now a normal passing test.
