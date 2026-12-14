# Hospital Server OS Simulator

**Operating Systems (601432) — Faculty of Information Technology, Computer Science**

A Python simulator for a hospital server OS handling requests from Emergency, Laboratory, Radiology, and Pharmacy. It covers **Phase 1** (CPU scheduling) and **Phase 2** (synchronization, deadlock avoidance, and contiguous memory allocation).

---

## Requirements

- **Python 3.12+** (tested on 3.14)
- **Tkinter** (for the GUI; usually included on Windows/macOS, or `sudo apt install python3-tk` / `sudo pacman -S tk` on Linux)
- **pytest** (for tests): `pip install -r requirements-dev.txt`
- **matplotlib** *(optional)*: only needed if you want to regenerate the PNG charts in `outputs/`

---

## How to Run

Run all commands from the project root folder:

### 1. GUI (Recommended)
```bash
python3 frontend.py
```
Opens the desktop dashboard with tabs for **Requests**, **Run Algorithm**, **Deadlock (Banker)**, **Memory (Fit)**, **Synchronization**, and **Testing**.

### 2. Console Output (All Modules)
```bash
python3 main.py
```
Prints the results for all five CPU schedulers, Banker's algorithm, memory allocation, and synchronization in the terminal.

### 3. Individual Demonstrations
```bash
python3 -m simulator.scheduling_part1.compare        # Compare all 5 schedulers across 4 workloads
python3 -m simulator.scheduling_part1.GenerateGannt  # Print Gantt charts and save outputs/gantt_charts.png
python3 -m simulator.memory.Memory                   # Compare First/Best/Worst Fit and save outputs/memory_maps.png
```

---

## How to Run the Tests

```bash
pytest
```
Or run `pytest -v` to see every test name, or test a single area:
```bash
pytest tests/test_scheduling.py
pytest tests/test_gantt.py
pytest tests/test_banker.py
pytest tests/test_memory.py
pytest tests/test_sync.py
pytest tests/test_integration.py
```
You can also run the full suite inside the GUI from the **Testing** tab.

---

## Where to Find Everything

```text
.
├── frontend.py                      # Tkinter GUI (all 6 tabs, including Testing)
├── main.py                          # Console entry point running Phase 1 & Phase 2 demos
├── simulator/
│   ├── scheduling_part1/            # Phase 1: CPU Scheduling
│   │   ├── request.py               # Process/request model and metrics
│   │   ├── FCFS.py                  # First Come First Served
│   │   ├── SJF.py                   # Shortest Job First (non-preemptive)
│   │   ├── SRTF.py                  # Shortest Remaining Time First (preemptive)
│   │   ├── Priority.py              # Preemptive Priority (1 = highest)
│   │   ├── RoundRobin.py            # Round Robin (configurable quantum)
│   │   ├── GenerateGannt.py         # Text & PNG Gantt chart generator
│   │   └── compare.py               # Scheduler comparison across test workloads
│   ├── deadlock/
│   │   └── Banker.py                # Phase 2: Banker's safety & resource-request algorithms
│   ├── memory/
│   │   └── Memory.py                # Phase 2: Fixed/variable First, Best, and Worst Fit
│   └── sync/
│       └── Sync.py                  # Phase 2: Producer-consumer (race vs. mutex + semaphores)
├── outputs/
│   ├── gantt_charts.png             # Generated Gantt chart output
│   └── memory_maps.png              # Generated memory map output
└── tests/                           # Pytest suite (3,233 tests)
    ├── test_request.py
    ├── test_scheduling.py
    ├── test_gantt.py
    ├── test_banker.py
    ├── test_memory.py
    ├── test_sync.py
    ├── test_integration.py
    └── reference.py                 # Independent textbook reference checks
```
