# Hospital Server OS Simulator

**Operating Systems (601432) — Faculty of Information Technology, Computer Science**

A Python simulator of the operating system behind a hospital server. Requests
from **Emergency, Laboratory, Radiology and Pharmacy** enter the system as
processes with arrival times, burst times and priorities; the simulator runs
them through CPU scheduling, shares the hospital's limited Radiology devices
with Banker's algorithm, loads patient files into contiguous memory, and models
the Laboratory → doctors producer–consumer workflow.

The project follows the course's three-phase structure. **Phase 1** (CPU
scheduling) and **Phase 2** (synchronization, deadlock, real memory) are
implemented and covered by tests. **Phase 3** (page replacement, disk
scheduling and RAID) is not implemented yet.

> **Academic note:** This is a team project for Operating Systems (601432),
> first semester 2026-2027. Every example uses synthetic hospital data; the
> simulator does not connect to a real hospital system, external API or
> database.

---

## Quick Start

### Prerequisites

The GUI uses Tkinter, which is part of the Python standard library but is
usually a separate operating-system package on Linux. The test suite needs
pytest. The simulator itself has no third-party runtime dependency.

| Tool | Needed for | Get it |
|------|------------|--------|
| Git | Cloning the repository | [git-scm.com downloads](https://git-scm.com/downloads) |
| Python 3.12+ | Simulator, GUI and tests (verified on 3.14) | [python.org downloads](https://www.python.org/downloads/) |
| Tk 8.6 | The Tkinter GUI | Linux: install the `tk` package (see below). Windows/macOS: included with the python.org installer |
| pytest 8+ | Running the test suite | `pip install -r requirements-dev.txt` |
| uv (optional) | Running tests without a local install | [docs.astral.sh/uv](https://docs.astral.sh/uv/) |
| matplotlib (optional) | Writing the Gantt/memory PNG examples | `pip install matplotlib` |

Install Tkinter if `python3 -c "import tkinter"` fails:

```bash
# CachyOS / Arch
sudo pacman -S tk

# Debian / Ubuntu
sudo apt install python3-tk

# Fedora
sudo dnf install python3-tkinter
```

Verify everything before starting:

```bash
git --version
python3 --version
python3 -c "import tkinter; print('Tk', tkinter.TkVersion)"
```

### Option 1 — GUI (recommended)

```bash
git clone https://github.com/EyadGH1/OS-.git
cd OS-

python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt

python3 frontend.py
```

The window opens on the **Requests** page. Use the left sidebar to move between
Requests, Run Algorithm, Deadlock (Banker), Memory (Fit), Synchronization and
Testing. The **Testing** page can run the full suite without leaving the app.

### Option 2 — Console and individual modules

The console entry point prints every Phase 1 and Phase 2 result:

```bash
python3 main.py
```

Individual demonstrations:

```bash
python3 compare.py          # compare all five schedulers on four workloads
python3 GenerateGannt.py    # Gantt charts, averages and optional PNG
python3 Memory.py           # first/best/worst fit with memory maps
```

Run the test suite:

```bash
pytest
```

or without creating a virtual environment:

```bash
uv run --python 3.14 --with pytest pytest
```

The suite is headless: it never opens a Tk window or renders an image.

---

## Module and algorithm map

All workloads and example states are defined in the repository; no external
dataset is downloaded.

| Course topic | Algorithm / model | Implementation | Status |
|--------------|-------------------|----------------|--------|
| Ch3–Ch5 — CPU scheduling | FCFS | `FCFS.py` | Implemented |
| Ch3–Ch5 — CPU scheduling | SJF (non-preemptive) | `SJF.py` | Implemented |
| Ch3–Ch5 — CPU scheduling | SRTF (preemptive) | `SRTF.py` | Implemented |
| Ch3–Ch5 — CPU scheduling | Priority (preemptive, 1 = highest) | `Priority.py` | Implemented |
| Ch3–Ch5 — CPU scheduling | Round Robin with configurable quantum | `RoundRobin.py` | Implemented |
| Ch6 — Synchronization | Producer–consumer, unsynchronized race and mutex + semaphores | `Sync.py` | Implemented |
| Ch8 — Deadlock | Banker's safety algorithm and resource-request algorithm | `Banker.py` | Implemented |
| Ch9 — Real memory | First Fit, Best Fit, Worst Fit; fixed and variable partitions | `Memory.py` | Implemented |
| Ch10–Ch11 — Phase 3 | FIFO/LRU/Optimal, disk scheduling, RAID | — | Planned |

The scheduling module uses a single shared process model (`Request`), so every
algorithm produces the same metric fields: completion time, turnaround time,
waiting time and response time. `GenerateGannt.py` records each algorithm's
execution trace and reconstructs a Gantt chart from it for the report.

---

## The walkthrough (six tabs)

The Tkinter dashboard is organized as six pages. The layout uses one card per
task and keeps all algorithm output in scrollable tables.

1. **Requests.** Add a hospital request with a name, arrival time, burst time,
   department and priority. Selecting a department automatically fills the
   priority (Emergency = 1, Laboratory = 2, Radiology = 3, Pharmacy = 4).
   Requests can be deleted individually or cleared; the table is the input for
   the Run Algorithm page.

2. **Run Algorithm.** Choose FCFS, SJF, SRTF, Priority (Preemptive) or Round
   Robin, set the Round Robin quantum, and run. The result table shows each
   request's department, arrival, burst, priority, completion, turnaround,
   waiting and response times. Every run resets the previous metrics first.

3. **Deadlock (Banker).** Edit the available devices, allocation matrix and
   maximum-need matrix for 2–6 departments and 1–5 Radiology devices. Load the
   built-in safe or unsafe example, check for a safe sequence, and test a
   resource request. The trace table shows each step's Need, Work before,
   Allocation and Work after; denied requests explain whether the request
   exceeded Need, exceeded Available, or would leave the system unsafe.

4. **Memory (Fit).** Choose fixed or variable partitions, load the built-in
   examples or type patient files (`name department size`) and free events,
   then run First Fit, Best Fit and Worst Fit together. The page draws the three
   memory maps, reports internal and external fragmentation, highlights the
   best strategy for that workload, and shows the step-by-step placement log.

5. **Synchronization.** Choose the number of test results, buffer size and
   doctors. **Run Without Sync** demonstrates the race condition: the producer
   and consumers read and write the shared count without a lock. **Run With
   Mutex + Semaphores** uses one mutex and the `empty`/`full` semaphores and
   reports produced/consumed totals, lost items, duplicate reads, empty reads
   and the final count.

6. **Testing.** **Run All Tests** launches pytest in a background process and
   streams its output into a live console. The page provides **Stop**, **Clear**
   and an optional **Verbose** mode that prints every test name. The runner uses
   the current interpreter's pytest when available, otherwise falls back to
   `uv run --with pytest pytest`, and reports the final exit status.

---

## Architecture

```
OS-/
├── request.py          # Shared process model: arrival, burst, priority, metrics
├── FCFS.py             # First Come First Served
├── SJF.py              # Shortest Job First (non-preemptive)
├── SRTF.py             # Shortest Remaining Time First (preemptive)
├── Priority.py         # Preemptive priority scheduling
├── RoundRobin.py       # Round Robin with configurable quantum
├── Banker.py           # Safe-sequence and resource-request algorithms
├── Memory.py           # Fixed/variable partitions, First/Best/Worst Fit
├── Sync.py             # Producer–consumer, race and mutex/semaphore versions
├── GenerateGannt.py    # Execution trace → Gantt chart → optional PNG
├── compare.py          # Cross-algorithm comparison table
├── main.py             # Console entry point for all modules
├── frontend.py         # Tkinter dashboard, six pages including Testing
├── tests/              # pytest suite and independent reference oracles
│   ├── reference.py    # Scheduling, Banker and memory oracles
│   ├── test_request.py
│   ├── test_scheduling.py
│   ├── test_gantt.py
│   ├── test_banker.py
│   ├── test_memory.py
│   ├── test_sync.py
│   └── test_integration.py
├── pytest.ini
├── requirements-dev.txt
├── gantt_charts.png    # Generated example output
└── memory_maps.png     # Generated example output
```

**Module seams.** Every scheduler accepts a list of `Request` objects and writes
the standard metrics back onto them. `Banker.py` and `Memory.py` are pure
functions over lists/matrices and return dictionaries containing both results
and trace steps, so the same functions drive the GUI, the console and the
tests. `Sync.py` returns a result dictionary whose `events` list is rendered
directly in the GUI and in `main.py`.

**Test seam.** `tests/reference.py` re-implements the textbook definitions
without importing the production algorithms. Scheduling is checked against an
independent simulator, Banker's algorithm against exhaustive permutation search
on small states, and memory allocation against an independent allocator. The
suite uses fixed random seeds, so any failure is reproducible from its test id.

---

## Compliance, scope and limitations

- **Course scope.** The implementation follows the Phase 1 and Phase 2
  guidelines: five scheduling algorithms, Gantt/metric output, the
  producer–consumer problem with and without synchronization, Banker's
  algorithm, and contiguous first/best/worst-fit allocation with fragmentation
  reporting.
- **No external data or services.** Hospital requests, files and device states
  are synthetic examples inside the source. There are no API keys, network
  calls, credentials or telemetry.
- **Standard library only at runtime.** The simulator uses `threading` for the
  synchronization module and `tkinter` for the GUI. `matplotlib` is optional and
  only used by the standalone example scripts to write PNGs.
- **Scheduling input validation.** The backend schedulers assume a positive
  burst time and a positive Round Robin quantum. The GUI rejects invalid values,
  but direct callers must enforce the same rule: a non-positive burst can make
  SRTF/Priority/Round Robin loop indefinitely.
- **Synchronization workload restriction.** The producer–consumer demos require
  `num_results` to be divisible by `num_doctors`, because each doctor consumes
  an equal share. The unsynchronized run is intentionally racy; its exact
  output depends on thread scheduling, while the mutex/semaphore run is checked
  to be correct.
- **Phase 3 is not present.** Page replacement, disk scheduling and RAID are
  listed as planned work, not as working modules.
- **No live hospital integration.** The project is an educational simulator,
  not a production medical system.

---

## Configuration

No environment variables or API keys are required. The GUI's Testing tab sets
the child-process environment itself.

| Setting | Purpose |
|---------|---------|
| `pytest.ini` | Restricts discovery to `tests/` and enables the short summary |
| `requirements-dev.txt` | Installs pytest for local test runs |
| `PYTHONDONTWRITEBYTECODE=1` | Set by the Testing tab so a GUI test run does not write `__pycache__` |
| `PYTHONUNBUFFERED=1` | Set by the Testing tab so pytest output streams immediately |
| `UV_NO_PROGRESS=1` | Keeps the optional uv fallback output clean |
| Tk 8.6 | Required only for `frontend.py`; the console and tests run without it |

The Testing tab selects its command automatically:

```text
python -m pytest ...          # when pytest is importable in the app's interpreter
uv run --with pytest pytest   # otherwise, when uv is installed
```

If neither is available, the console prints the pip install command instead of
starting a process.

---

## Repository status

Phases 1 and 2 are complete end-to-end. The Tkinter dashboard has six working
pages, the console entry point exercises every module, and the test suite
currently has **3,233 passing tests** covering scheduling, Gantt reconstruction,
Banker's algorithm, memory allocation, synchronization, and integration. The
suite runs headless in roughly five seconds and contains no expected failures.

The user-facing Phase 2 modules are joined into the same simulator: the Memory
page reports first/best/worst fit and fragmentation, the Deadlock page runs
Banker's safety and request checks, and the Synchronization page shows both the
broken and corrected producer–consumer runs. Phase 3 remains the next milestone.
