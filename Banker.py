DEFAULT_DEPARTMENTS = ["Emergency", "Laboratory", "Radiology", "Pharmacy"]
DEFAULT_DEVICES     = ["X-Ray", "MRI", "CT Scanner"]

# Sample hospital states for Radiology devices shared across departments
SAFE_EXAMPLE = {
    "processes":  list(DEFAULT_DEPARTMENTS),
    "devices":    list(DEFAULT_DEVICES),
    "available":  [3, 3, 4],
    "allocation": [
        [0, 1, 0],  # Emergency
        [2, 0, 0],  # Laboratory
        [3, 0, 2],  # Radiology
        [2, 1, 1],  # Pharmacy
    ],
    "max_need": [
        [7, 5, 3],  # Emergency
        [3, 2, 2],  # Laboratory
        [9, 0, 2],  # Radiology
        [2, 2, 2],  # Pharmacy
    ],
}

UNSAFE_EXAMPLE = {
    "processes":  list(DEFAULT_DEPARTMENTS),
    "devices":    list(DEFAULT_DEVICES),
    "available":  [1, 1, 0],
    "allocation": [
        [2, 1, 1],  # Emergency
        [1, 2, 1],  # Laboratory
        [2, 0, 2],  # Radiology
        [1, 1, 1],  # Pharmacy
    ],
    "max_need": [
        [5, 4, 3],  # Emergency
        [4, 3, 3],  # Laboratory
        [5, 2, 4],  # Radiology
        [2, 1, 1],  # Pharmacy
    ],
}


def _validate_state(available, max_need, allocation, processes=None):
    if not available or not allocation or not max_need:
        raise ValueError("Available, Max, and Allocation cannot be empty.")

    n = len(allocation)
    m = len(available)

    if len(max_need) != n:
        raise ValueError("Max and Allocation must have the same number of departments.")

    if processes is not None and len(processes) != n:
        raise ValueError("Processes list must match the number of rows.")

    for val in available:
        if val < 0:
            raise ValueError("Available devices cannot be negative.")

    for i in range(n):
        if len(allocation[i]) != m or len(max_need[i]) != m:
            raise ValueError("Each row must match the number of Radiology devices.")
        for j in range(m):
            if allocation[i][j] < 0 or max_need[i][j] < 0:
                raise ValueError("Allocation and Max values cannot be negative.")
            if allocation[i][j] > max_need[i][j]:
                label = processes[i] if processes else f"P{i}"
                raise ValueError(f"Allocation exceeds Max for {label} (device {j + 1}).")


def calculate_need(max_need, allocation):
    n = len(allocation)
    m = len(allocation[0]) if n else 0
    return [
        [max_need[i][j] - allocation[i][j] for j in range(m)]
        for i in range(n)
    ]


def safety_algorithm(available, max_need, allocation, processes=None):
    _validate_state(available, max_need, allocation, processes)

    n     = len(allocation)
    m     = len(available)
    procs = list(processes) if processes is not None else [f"P{i}" for i in range(n)]
    need  = calculate_need(max_need, allocation)

    work          = list(available)
    finish        = [False] * n
    safe_sequence = []
    steps         = []

    while len(safe_sequence) < n:
        found = False
        for i in range(n):
            if not finish[i] and all(need[i][j] <= work[j] for j in range(m)):
                work_before = list(work)
                work        = [work[j] + allocation[i][j] for j in range(m)]
                finish[i]   = True
                safe_sequence.append(procs[i])
                steps.append({
                    "step":        len(safe_sequence),
                    "process":     procs[i],
                    "need":        list(need[i]),
                    "work_before": work_before,
                    "allocation":  list(allocation[i]),
                    "work_after":  list(work),
                })
                found = True
                break
        if not found:
            break

    is_safe    = all(finish)
    unfinished = [procs[i] for i in range(n) if not finish[i]]

    return {
        "safe":          is_safe,
        "safe_sequence": safe_sequence if is_safe else [],
        "need":          need,
        "steps":         steps,
        "unfinished":    unfinished,
    }


def request_resources(available, max_need, allocation, process_idx, request, processes=None):
    _validate_state(available, max_need, allocation, processes)

    n     = len(allocation)
    m     = len(available)
    procs = list(processes) if processes is not None else [f"P{i}" for i in range(n)]

    if isinstance(process_idx, str):
        if process_idx not in procs:
            raise ValueError(f"Unknown department: {process_idx}")
        process_idx = procs.index(process_idx)

    if process_idx < 0 or process_idx >= n:
        raise ValueError("Invalid department index.")

    if len(request) != m:
        raise ValueError("Request vector must match the number of Radiology devices.")

    if any(val < 0 for val in request):
        raise ValueError("Request values cannot be negative.")

    proc_name = procs[process_idx]
    need      = calculate_need(max_need, allocation)

    # Step 1: check Request <= Need
    if any(request[j] > need[process_idx][j] for j in range(m)):
        return {
            "granted":       False,
            "reason":        f"Denied: {proc_name} requested more than its remaining Need {need[process_idx]}.",
            "safe_sequence": [],
            "available":     list(available),
            "allocation":    [list(row) for row in allocation],
            "need":          need,
            "steps":         [],
            "unfinished":    [],
        }

    # Step 2: check Request <= Available
    if any(request[j] > available[j] for j in range(m)):
        return {
            "granted":       False,
            "reason":        f"Denied: Insufficient Radiology devices available ({available}); {proc_name} must wait.",
            "safe_sequence": [],
            "available":     list(available),
            "allocation":    [list(row) for row in allocation],
            "need":          need,
            "steps":         [],
            "unfinished":    [],
        }

    # Step 3: pretend to allocate and check if the resulting state is safe
    new_available  = [available[j] - request[j] for j in range(m)]
    new_allocation = [list(row) for row in allocation]
    new_allocation[process_idx] = [
        allocation[process_idx][j] + request[j] for j in range(m)
    ]

    # Step 4: run safety algorithm on the candidate state
    res = safety_algorithm(new_available, max_need, new_allocation, procs)
    if res["safe"]:
        return {
            "granted":       True,
            "reason":        f"Granted: {proc_name} request {request} keeps the system in a SAFE state.",
            "safe_sequence": res["safe_sequence"],
            "available":     new_available,
            "allocation":    new_allocation,
            "need":          res["need"],
            "steps":         res["steps"],
            "unfinished":    [],
        }

    return {
        "granted":       False,
        "reason":        f"Denied: Granting {proc_name} request {request} leads to an UNSAFE state (deadlock risk).",
        "safe_sequence": [],
        "available":     list(available),
        "allocation":    [list(row) for row in allocation],
        "need":          need,
        "steps":         res["steps"],
        "unfinished":    res["unfinished"],
    }
