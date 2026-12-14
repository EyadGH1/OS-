from simulator.scheduling_part1.request    import Request
from simulator.scheduling_part1.FCFS       import fcfs
from simulator.scheduling_part1.SJF        import sjf
from simulator.scheduling_part1.SRTF       import srtf
from simulator.scheduling_part1.Priority   import priority_schedule
from simulator.scheduling_part1.RoundRobin import round_robin
from simulator.deadlock.Banker       import SAFE_EXAMPLE, UNSAFE_EXAMPLE, safety_algorithm, request_resources
from simulator.memory.Memory         import FIXED_EXAMPLE, VARIABLE_EXAMPLE, VARIABLE_EXAMPLE_2, compare_fixed, compare_variable
from simulator.sync.Sync             import run_without_sync, run_with_sync

# requests from the 4 hospital departments (Emergency has highest priority = 1)
requests = [
    Request("P1", 0, 8, 1, "Emergency"),
    Request("P2", 2, 4, 2, "Laboratory"),
    Request("P3", 4, 5, 3, "Radiology"),
    Request("P4", 6, 3, 4, "Pharmacy"),
]

def print_results(name, procs):
    print(f"\n--- {name} ---")
    print(f"{'Process':<10} {'Dept':<12} {'AT':<5} {'BT':<5} {'Pri':<5} {'CT':<5} {'TAT':<5} {'WT':<5} {'RT':<5}")
    for p in procs:
        print(f"{p.name:<10} {p.department:<12} {p.Arrival_Time:<5} {p.burst_time:<5} {p.priority:<5} "
              f"{p.completion_time:<5} {p.turnaround_time:<5} "
              f"{p.waiting_time:<5} {p.response_time:<5}")

def print_deadlock_results():
    print("\n--- Deadlock: Banker's Algorithm (Radiology Devices) ---")
    safe_res = safety_algorithm(
        SAFE_EXAMPLE["available"],
        SAFE_EXAMPLE["max_need"],
        SAFE_EXAMPLE["allocation"],
        SAFE_EXAMPLE["processes"],
    )
    print(f"Safe Example   -> Safe: {safe_res['safe']} | Sequence: {' -> '.join(safe_res['safe_sequence'])}")

    unsafe_res = safety_algorithm(
        UNSAFE_EXAMPLE["available"],
        UNSAFE_EXAMPLE["max_need"],
        UNSAFE_EXAMPLE["allocation"],
        UNSAFE_EXAMPLE["processes"],
    )
    print(f"Unsafe Example -> Safe: {unsafe_res['safe']} | Stuck: {unsafe_res['unfinished']}")

    req_res = request_resources(
        SAFE_EXAMPLE["available"],
        SAFE_EXAMPLE["max_need"],
        SAFE_EXAMPLE["allocation"],
        "Laboratory",
        [1, 0, 2],
        SAFE_EXAMPLE["processes"],
    )
    print(f"Request [1, 0, 2] by Laboratory -> {req_res['reason']}")

def print_memory_results():
    print("\n--- Real Memory: First / Best / Worst Fit (patient files) ---")
    print("(run python3 -m simulator.memory.Memory to see every step and the memory maps)")
    compare_fixed(FIXED_EXAMPLE["partitions"], FIXED_EXAMPLE["files"])
    for ex in (VARIABLE_EXAMPLE, VARIABLE_EXAMPLE_2):
        compare_variable(ex["memory_size"], ex["os_size"], ex["events"])
def print_sync_results():
    print("\n--- Synchronization: Laboratory (producer) and Doctors (consumers) ---")
    for name, func in [("Without Sync", run_without_sync), ("With Mutex + Semaphores", run_with_sync)]:
        res = func()
        print(f"{name:<24} -> Correct: {res['correct']} | Produced: {res['produced']} | "
              f"Consumed: {res['consumed']} | Final count: {res['final_count']} | "
              f"Lost: {len(res['lost'])} | Duplicates: {len(res['duplicates'])} | Empty reads: {res['empty_reads']}")

if __name__ == "__main__":
    print("Hospital Server OS Simulator")
    print_results("FCFS",                         fcfs(requests))
    print_results("SJF (non-preemptive)",         sjf(requests))
    print_results("SRTF",                         srtf(requests))
    print_results("Priority (preemptive)",        priority_schedule(requests))
    print_results("Round Robin (q=2)",            round_robin(requests, quantum=2))
    print_deadlock_results()
    print_memory_results()
    print_sync_results()
