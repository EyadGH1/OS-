"""Independent reference implementations used by the test suite.

Nothing in this module imports the production algorithm modules, so a bug in
one of them cannot silently define its own expected result.  The only shared
concepts are the textbook rules themselves.
"""

from collections import deque, namedtuple
import itertools
import random


DEPARTMENTS = ["Emergency", "Laboratory", "Radiology", "Pharmacy"]
DEVICES = ["X-Ray", "MRI", "CT Scanner"]

# Small immutable stand-in for Memory.PatientFile.  The production code only
# reads .name, .size and .department, so this keeps the oracle independent.
FileSpec = namedtuple("FileSpec", "name size department")


# ---------------------------------------------------------------------------
# CPU scheduling
# ---------------------------------------------------------------------------
def scheduling_reference(arrivals, bursts, priorities, algorithm, quantum=2):
    """Compute CT/RT/WT/TAT from the textbook definition of each algorithm.

    Ties are broken by arrival time and then by input order, which is also the
    convention used by the project.  The returned ``schedule`` is a list of
    ``(process_index, start, end)`` runs; ``("IDLE", start, end)`` marks a gap.
    """
    n = len(arrivals)
    remaining = list(bursts)
    completion = [0] * n
    response = [-1] * n
    turnaround = [0] * n
    waiting = [0] * n
    schedule = []

    if algorithm == "FCFS":
        time = 0
        for i in sorted(range(n), key=lambda k: (arrivals[k], k)):
            start = max(time, arrivals[i])
            if start > time:
                schedule.append(("IDLE", time, start))
            response[i] = start - arrivals[i]
            schedule.append((i, start, start + bursts[i]))
            time = start + bursts[i]
            completion[i] = time

    elif algorithm == "SJF":
        time = 0
        done = 0
        scheduled = [False] * n
        while done < n:
            ready = [i for i in range(n) if not scheduled[i] and arrivals[i] <= time]
            if not ready:
                time = min(arrivals[i] for i in range(n) if not scheduled[i])
                continue
            i = min(ready, key=lambda k: (bursts[k], arrivals[k], k))
            scheduled[i] = True
            start = time
            response[i] = start - arrivals[i]
            schedule.append((i, start, start + bursts[i]))
            time = start + bursts[i]
            completion[i] = time
            done += 1

    elif algorithm in ("SRTF", "Priority"):
        time = 0
        done = 0
        while done < n:
            candidates = [i for i in range(n)
                          if arrivals[i] <= time and remaining[i] > 0]
            if not candidates:
                time += 1
                continue
            if algorithm == "SRTF":
                key = lambda k: (remaining[k], arrivals[k], k)
            else:
                key = lambda k: (priorities[k], arrivals[k], k)
            i = min(candidates, key=key)
            if response[i] == -1:
                response[i] = time - arrivals[i]
            schedule.append((i, time, time + 1))
            remaining[i] -= 1
            time += 1
            if remaining[i] == 0:
                completion[i] = time
                done += 1

    elif algorithm == "Round Robin":
        order = sorted(range(n), key=lambda k: (arrivals[k], k))
        queue = deque()
        idx = 0
        time = 0
        done = 0

        while idx < n and arrivals[order[idx]] <= time:
            queue.append(order[idx])
            idx += 1

        while done < n:
            if not queue:
                # Every process is either done or not yet arrived.
                time = arrivals[order[idx]]
                while idx < n and arrivals[order[idx]] <= time:
                    queue.append(order[idx])
                    idx += 1
                continue

            i = queue.popleft()
            if response[i] == -1:
                response[i] = time - arrivals[i]
            run = min(quantum, remaining[i])
            schedule.append((i, time, time + run))
            time += run
            remaining[i] -= run

            while idx < n and arrivals[order[idx]] <= time:
                queue.append(order[idx])
                idx += 1

            if remaining[i] == 0:
                completion[i] = time
                done += 1
            else:
                queue.append(i)

    else:
        raise ValueError(f"Unknown algorithm: {algorithm}")

    for i in range(n):
        turnaround[i] = completion[i] - arrivals[i]
        waiting[i] = turnaround[i] - bursts[i]

    return {
        "completion": completion,
        "response": response,
        "turnaround": turnaround,
        "waiting": waiting,
        "schedule": schedule,
    }


def random_scheduling_case(seed):
    """A deterministic, valid scheduling test case."""
    rng = random.Random(seed)
    n = rng.randint(1, 8)
    return {
        "names": [f"P{i + 1}" for i in range(n)],
        "arrivals": [rng.randint(0, 10) for _ in range(n)],
        "bursts": [rng.randint(1, 10) for _ in range(n)],
        "priorities": [rng.randint(1, 4) for _ in range(n)],
        "departments": [rng.choice(DEPARTMENTS) for _ in range(n)],
        "quantum": rng.randint(1, 4),
    }


# ---------------------------------------------------------------------------
# Banker's algorithm
# ---------------------------------------------------------------------------
def needs(max_need, allocation):
    return [[max_need[i][j] - allocation[i][j]
             for j in range(len(allocation[i]))]
            for i in range(len(allocation))]


def brute_force_safe(available, max_need, allocation):
    """Exhaustively search every finishing order for a safe sequence.

    Returns ``(is_safe, sequence)``.  Only practical for the small states used
    by the randomized tests.
    """
    n = len(allocation)
    if n == 0:
        return True, []
    need = needs(max_need, allocation)
    m = len(available)

    for order in itertools.permutations(range(n)):
        work = list(available)
        possible = True
        for i in order:
            if all(need[i][j] <= work[j] for j in range(m)):
                work = [work[j] + allocation[i][j] for j in range(m)]
            else:
                possible = False
                break
        if possible:
            return True, list(order)
    return False, None


def random_banker_state(seed):
    rng = random.Random(seed)
    n = rng.randint(1, 5)
    m = rng.randint(1, 3)
    allocation = [[rng.randint(0, 2) for _ in range(m)] for _ in range(n)]
    available = [rng.randint(0, 2) for _ in range(m)]
    max_need = [[allocation[i][j] + rng.randint(0, 3) for j in range(m)]
                for i in range(n)]
    return {
        "processes": [f"D{i}" for i in range(n)],
        "available": available,
        "allocation": allocation,
        "max_need": max_need,
    }


# ---------------------------------------------------------------------------
# Contiguous memory allocation
# ---------------------------------------------------------------------------
def round_up_reference(size, block):
    return ((size + block - 1) // block) * block


def choose_hole_reference(holes, size, strategy):
    fits = [h for h in holes if h[1] >= size]
    if not fits:
        return None
    if strategy == "First Fit":
        return fits[0][0]
    if strategy == "Best Fit":
        return min(fits, key=lambda h: h[1])[0]
    if strategy == "Worst Fit":
        return max(fits, key=lambda h: h[1])[0]
    raise ValueError(f"Unknown strategy: {strategy}")


def fixed_reference(partitions, files, strategy):
    n = len(partitions)
    owner = [None] * n
    waiting = []

    for file in files:
        free = [(i, partitions[i]) for i in range(n) if owner[i] is None]
        i = choose_hole_reference(free, file.size, strategy)
        if i is None:
            waiting.append(file)
        else:
            owner[i] = file

    internal = sum(partitions[i] - owner[i].size
                   for i in range(n) if owner[i] is not None)
    free_parts = [partitions[i] for i in range(n) if owner[i] is None]
    total_free = sum(free_parts)
    blocked = [f for f in waiting if f.size <= total_free]
    used = sum(f.size for f in owner if f is not None)

    return {
        "owner": [f.name if f is not None else None for f in owner],
        "waiting": [f.name for f in waiting],
        "blocked": [f.name for f in blocked],
        "internal": internal,
        "total_free": total_free,
        "largest": max(free_parts, default=0),
        "external": total_free if blocked else 0,
        "placed": n - len(free_parts),
        "utilization": 100 * used / sum(partitions),
    }


def variable_reference(memory_size, os_size, events, strategy, block=8):
    """Reference First/Best/Worst Fit allocator with coalescing."""
    # A block is [start, size, payload].  payload is None for a hole,
    # ("OS", os_size) for the operating system, and (name, file_size) for a file.
    memory = [[0, os_size, ("OS", os_size)],
              [os_size, memory_size - os_size, None]]
    failed = []

    for action, item in events:
        holes = [(k, b[1]) for k, b in enumerate(memory) if b[2] is None]

        if action == "load":
            name, size = item.name, item.size
            need = round_up_reference(size, block)
            k = choose_hole_reference(holes, need, strategy)

            if k is None:
                total_free = sum(s for _, s in holes)
                largest = max((s for _, s in holes), default=0)
                failed.append({
                    "name": name,
                    "need": need,
                    "total_free": total_free,
                    "largest": largest,
                    "external": total_free >= need,
                })
            else:
                start, old_size, _ = memory[k]
                memory[k] = [start, need, (name, size)]
                if old_size > need:
                    memory.insert(k + 1, [start + need, old_size - need, None])

        elif action == "free":
            name = item
            k = next((k for k, b in enumerate(memory)
                      if b[2] is not None and b[2][0] == name and name != "OS"),
                     None)
            if k is not None:
                memory[k][2] = None
                # coalesce adjacent holes
                j = 0
                while j < len(memory) - 1:
                    if memory[j][2] is None and memory[j + 1][2] is None:
                        memory[j][1] += memory[j + 1][1]
                        del memory[j + 1]
                    else:
                        j += 1
        else:
            raise ValueError(f"Unknown action: {action}")

    file_blocks = [b for b in memory
                   if b[2] is not None and b[2][0] != "OS"]
    holes = [b[1] for b in memory if b[2] is None]
    total_free = sum(holes)
    largest = max(holes, default=0)
    internal = sum(b[1] - b[2][1] for b in file_blocks)
    used = sum(b[2][1] for b in file_blocks)

    return {
        "memory": [(start, size,
                    payload[0] if payload is not None else None)
                   for start, size, payload in memory],
        "loaded": len(file_blocks),
        "failed": failed,
        "internal": internal,
        "holes": holes,
        "total_free": total_free,
        "largest": largest,
        "external": total_free - largest,
        "ext_pct": 0 if total_free == 0 else 100 * (total_free - largest) / total_free,
        "utilization": 100 * used / (memory_size - os_size),
    }


def random_fixed_case(seed):
    rng = random.Random(seed)
    partitions = [rng.randint(5, 300) for _ in range(rng.randint(1, 6))]
    files = [
        FileSpec(f"F{i + 1}", rng.randint(1, 350),
                 rng.choice(DEPARTMENTS))
        for i in range(rng.randint(1, 8))
    ]
    return partitions, files


def random_variable_case(seed):
    rng = random.Random(seed)
    block = rng.choice([1, 2, 4, 8, 16])
    os_size = rng.randint(1, 64)
    memory_size = os_size + rng.randint(max(1, block), 400)

    events = []
    loaded = []
    next_id = 1
    for _ in range(rng.randint(1, 12)):
        if loaded and rng.random() < 0.35:
            name = loaded.pop(rng.randrange(len(loaded)))
            events.append(("free", name))
        elif loaded and rng.random() < 0.05:
            events.append(("free", f"F{900 + next_id}"))
        else:
            name = f"F{next_id}"
            next_id += 1
            size = rng.randint(1, 3 * block + 24)
            events.append(("load", FileSpec(name, size,
                                            rng.choice(DEPARTMENTS))))
            loaded.append(name)
    return memory_size, os_size, events, block
