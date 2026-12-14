# Real memory (contiguous allocation) - Hospital Server OS Simulator, Phase 2
#
# The server loads patient files into main memory. Each file must sit in ONE
# contiguous piece of memory. We place the files with First Fit, Best Fit and
# Worst Fit and report internal and external fragmentation.
#
# Two memory models (lecture Ch9):
#
#   1) Fixed partitions : memory is cut into partitions before the run.
#                         One file per partition, the rest of the partition is lost.
#                         internal fragmentation = partition size - file size
#
#   2) Variable partitions: the chosen hole is cut to the size of the file and the
#                         rest stays a hole. When a file is released, its space joins
#                         the free neighbours (coalescing). Memory is given in blocks
#                         of BLOCK_SIZE KB, so the last block of a file is not full.
#                         internal fragmentation = rounded size - file size
#
#   External fragmentation (both models): there is enough free memory in total,
#   but it is split into pieces and no single piece is big enough for the file.

from pathlib import Path

BLOCK_SIZE = 8                                    # KB (variable partitions)
STRATEGIES = ["First Fit", "Best Fit", "Worst Fit"]


class PatientFile:
    def __init__(self, name, size, department="Emergency", is_os=False):
        self.name       = name
        self.size       = size            # KB
        self.department = department
        self.is_os      = is_os           # OS block, not a patient file


# -----------------------------------------------------------------------------
# choosing a hole (the only difference between the three strategies)
# -----------------------------------------------------------------------------
def choose_hole(holes, size, strategy):
    """holes = [(id, hole size), ...] in address order.
    Return the id of the chosen hole, or None if no hole is big enough."""
    fits = [h for h in holes if h[1] >= size]
    if not fits:
        return None

    if strategy == "First Fit":
        return fits[0][0]                              # first hole that is big enough
    if strategy == "Best Fit":
        return min(fits, key=lambda h: h[1])[0]        # smallest hole that is big enough
    if strategy == "Worst Fit":
        return max(fits, key=lambda h: h[1])[0]        # largest hole
    raise ValueError(f"Unknown strategy: {strategy}")
    # note: min() and max() keep the first one on a tie -> lowest address wins


def round_up(size, block):
    """Size given to a file when memory is handed out in whole blocks."""
    return ((size + block - 1) // block) * block


# -----------------------------------------------------------------------------
# 1) fixed partitions
# -----------------------------------------------------------------------------
def fixed_partitions(partitions, files, strategy):
    if not partitions or any(p <= 0 for p in partitions):
        raise ValueError("Partition sizes must be positive numbers.")
    if any(f.size <= 0 for f in files):
        raise ValueError("File sizes must be positive numbers.")

    n     = len(partitions)
    owner = [None] * n                 # file stored in each partition
    steps = []
    waiting = []

    for f in files:
        free = [(i, partitions[i]) for i in range(n) if owner[i] is None]
        i    = choose_hole(free, f.size, strategy)

        if i is None:
            waiting.append(f)
            free_now = sum(s for _, s in free)
            if free_now >= f.size:
                steps.append(f"{f.name} ({f.size} KB) -> WAITS: free partitions = {free_now} KB in total, "
                             f"but each one is too small -> EXTERNAL FRAGMENTATION")
            else:
                steps.append(f"{f.name} ({f.size} KB) -> WAITS: only {free_now} KB free -> not enough memory")
        else:
            owner[i] = f
            steps.append(f"{f.name} ({f.size} KB) -> partition {i + 1} ({partitions[i]} KB), "
                         f"internal = {partitions[i] - f.size} KB")

    internal   = sum(partitions[i] - owner[i].size for i in range(n) if owner[i])
    free_parts = [partitions[i] for i in range(n) if owner[i] is None]
    total_free = sum(free_parts)

    # a waiting file that is smaller than all free memory together
    # -> it waits only because the free memory is split = external fragmentation
    blocked  = [f for f in waiting if f.size <= total_free]
    external = total_free if blocked else 0

    used = sum(f.size for f in owner if f)
    return {
        "strategy":    strategy,
        "partitions":  list(partitions),
        "owner":       owner,
        "steps":       steps,
        "placed":      n - len(free_parts),
        "waiting":     waiting,
        "blocked":     blocked,
        "internal":    internal,
        "external":    external,
        "total_free":  total_free,
        "largest":     max(free_parts, default=0),
        "utilization": 100 * used / sum(partitions),
    }


# -----------------------------------------------------------------------------
# 2) variable partitions
# -----------------------------------------------------------------------------
def variable_partitions(memory_size, os_size, events, strategy, block=BLOCK_SIZE):
    """events = [("load", PatientFile) or ("free", name), ...] in time order.
    memory is a list of [start, size, file] sorted by address (file None = hole)."""
    if block <= 0 or os_size < 0 or memory_size <= os_size:
        raise ValueError("Memory size must be bigger than the OS size, and the block size must be positive.")
    for action, item in events:
        if action == "load" and item.size <= 0:
            raise ValueError("File sizes must be positive numbers.")

    os_file = PatientFile("OS", os_size, "OS", is_os=True)
    memory  = [[0, os_size, os_file], [os_size, memory_size - os_size, None]]
    steps   = []
    failed  = []

    for action, item in events:
        holes = [(k, b[1]) for k, b in enumerate(memory) if b[2] is None]

        if action == "load":
            f    = item
            need = round_up(f.size, block)
            k    = choose_hole(holes, need, strategy)

            if k is None:
                total_free = sum(s for _, s in holes)
                largest    = max((s for _, s in holes), default=0)
                external   = total_free >= need
                failed.append({"file": f, "need": need, "total_free": total_free,
                               "largest": largest, "external": external})
                if external:
                    text = (f"LOAD {f.name} ({f.size} KB -> {need} KB) FAILED: free memory = {total_free} KB "
                            f"but largest hole = {largest} KB  -> EXTERNAL FRAGMENTATION")
                else:
                    text = (f"LOAD {f.name} ({f.size} KB -> {need} KB) FAILED: only {total_free} KB free "
                            f"-> not enough memory")
            else:
                start, size, _ = memory[k]
                memory[k] = [start, need, f]
                if size > need:                                   # the rest stays a hole
                    memory.insert(k + 1, [start + need, size - need, None])
                text = (f"LOAD {f.name} ({f.size} KB -> {need} KB) at {start}-{start + need} "
                        f"in hole of {size} KB, internal = {need - f.size} KB")

        elif action == "free":
            name = item
            k    = next((k for k, b in enumerate(memory)
                         if b[2] is not None and not getattr(b[2], "is_os", False)
                         and b[2].name == name), None)
            if k is None:
                text = f"FREE {name}: not in memory"
            else:
                memory[k][2] = None
                text = f"FREE {name}: {memory[k][1]} KB at {memory[k][0]} is a hole again"
                merge_holes(memory)

        else:
            raise ValueError(f"Unknown action: {action}")

        steps.append({"text": text, "map": [list(b) for b in memory]})

    result = memory_stats(memory, block)
    used   = sum(b[2].size for b in memory
                 if b[2] is not None and not getattr(b[2], "is_os", False))
    result.update({"strategy": strategy, "memory": memory, "steps": steps,
                   "failed": failed, "memory_size": memory_size, "os_size": os_size,
                   "utilization": 100 * used / (memory_size - os_size)})
    return result


def merge_holes(memory):
    """Join holes that are next to each other (coalescing)."""
    k = 0
    while k < len(memory) - 1:
        if memory[k][2] is None and memory[k + 1][2] is None:
            memory[k][1] += memory[k + 1][1]
            del memory[k + 1]
        else:
            k += 1


def memory_stats(memory, block):
    files      = [b for b in memory
                  if b[2] is not None and not getattr(b[2], "is_os", False)]
    holes      = [b[1] for b in memory if b[2] is None]
    total_free = sum(holes)
    largest    = max(holes, default=0)

    # how much of the free memory is NOT in the largest hole
    # 0% = all free memory is one piece, near 100% = free memory is many small pieces
    ext_pct = 0 if total_free == 0 else 100 * (total_free - largest) / total_free

    return {
        "loaded":     len(files),
        "internal":   sum(b[1] - b[2].size for b in files),
        "holes":      holes,
        "total_free": total_free,
        "largest":    largest,
        "external":   total_free - largest,
        "ext_pct":    ext_pct,
    }


# -----------------------------------------------------------------------------
# examples (sizes in KB)
# -----------------------------------------------------------------------------
FIXED_EXAMPLE = {
    "partitions": [100, 110, 140, 260, 360, 310, 170],
    "files": [
        PatientFile("F1", 80,  "Pharmacy"),      # prescription history
        PatientFile("F2", 115, "Laboratory"),    # blood test results
        PatientFile("F3", 165, "Radiology"),     # X-Ray report
        PatientFile("F4", 120, "Laboratory"),    # urine test results
        PatientFile("F5", 170, "Radiology"),     # MRI report
        PatientFile("F6", 240, "Emergency"),     # trauma patient record with CT images
    ],
}

VARIABLE_EXAMPLE = {
    "memory_size": 1024,
    "os_size":     128,
    "events": [
        ("load", PatientFile("F1", 150, "Emergency")),
        ("load", PatientFile("F2", 90,  "Laboratory")),
        ("load", PatientFile("F3", 200, "Radiology")),
        ("load", PatientFile("F4", 60,  "Pharmacy")),
        ("load", PatientFile("F5", 180, "Laboratory")),
        ("free", "F2"),
        ("free", "F4"),
        ("load", PatientFile("F6", 50,  "Pharmacy")),
        ("load", PatientFile("F7", 85,  "Emergency")),
        ("load", PatientFile("F8", 150, "Radiology")),
    ],
}

# second test: here Best Fit is the one that fails
# (it keeps the big holes cut into medium pieces, so the last big file does not fit)
VARIABLE_EXAMPLE_2 = {
    "memory_size": 1024,
    "os_size":     128,
    "events": [
        ("load", PatientFile("F1", 250, "Radiology")),
        ("load", PatientFile("F2", 145, "Laboratory")),
        ("load", PatientFile("F3", 110, "Emergency")),
        ("load", PatientFile("F4", 110, "Pharmacy")),
        ("free", "F2"),
        ("free", "F1"),                          # joins with the hole of F2 -> one hole of 408 KB
        ("load", PatientFile("F5", 85,  "Laboratory")),
        ("load", PatientFile("F6", 255, "Radiology")),
        ("load", PatientFile("F7", 225, "Emergency")),
    ],
}


# -----------------------------------------------------------------------------
# printing
# -----------------------------------------------------------------------------
def print_memory_map(memory, scale=16):
    """Text memory map like the Gantt chart: |  OS  | F1 | free | ..."""
    top    = "+"
    middle = "|"
    addrs  = str(memory[0][0])
    for start, size, f in memory:
        label  = "free" if f is None else f.name
        width  = max(len(label) + 2, size // scale)
        top    += "-" * width + "+"
        middle += label.center(width) + "|"
        addrs  += str(start + size).rjust(width + 1)
    print(top)
    print(middle)
    print(top)
    print(addrs)


def print_fixed(res):
    print(f"\n========== Fixed partitions - {res['strategy']} ==========")
    for s in res["steps"]:
        print("  " + s)
    print(f"{'Partition':<11} {'Size':<6} {'File':<6} {'Dept':<12} {'File KB':<8} {'Internal':<8}")
    for i, size in enumerate(res["partitions"]):
        f = res["owner"][i]
        if f:
            print(f"{i + 1:<11} {size:<6} {f.name:<6} {f.department:<12} {f.size:<8} {size - f.size:<8}")
        else:
            print(f"{i + 1:<11} {size:<6} {'-':<6} {'(free)':<12} {'-':<8} {'-':<8}")
    print(f"Internal fragmentation = {res['internal']} KB")
    if res["waiting"]:
        names = ", ".join(f"{f.name} ({f.size} KB)" for f in res["waiting"])
        print(f"Waiting files          = {names}")
    if res["blocked"]:
        print(f"External fragmentation = {res['external']} KB "
              f"(free partitions {res['total_free']} KB in total, but each one is too small)")
    else:
        print(f"External fragmentation = 0 KB")
    print(f"Memory utilization     = {res['utilization']:.1f}%")


def print_variable(res):
    print(f"\n========== Variable partitions - {res['strategy']} "
          f"(memory {res['memory_size']} KB, OS {res['os_size']} KB, block {BLOCK_SIZE} KB) ==========")
    for i, s in enumerate(res["steps"], 1):
        print(f"  {i:>2}. {s['text']}")
    print("Final memory map:")
    print_memory_map(res["memory"])
    print(f"Internal fragmentation = {res['internal']} KB")
    print(f"Free holes             = {res['holes']}  (total {res['total_free']} KB, largest {res['largest']} KB)")
    print(f"External fragmentation = {res['external']} KB of free memory is outside the largest hole "
          f"({res['ext_pct']:.1f}%)")
    ext_fails = [x["file"].name for x in res["failed"] if x["external"]]
    print(f"Loads failed because of external fragmentation = {len(ext_fails)} {ext_fails if ext_fails else ''}")


def not_served(res):
    """Files that could not get memory (fixed: waiting, variable: failed loads)."""
    return len(res["waiting"]) if "partitions" in res else len(res["failed"])


def best_strategy(results):
    """Best = serves the most files; on a tie, the one that wastes less memory.
    Returns a list because two strategies can give the same result."""
    score = lambda r: (not_served(r), r["internal"] + r["external"])
    best  = min(score(r) for r in results)
    return [r["strategy"] for r in results if score(r) == best]


def compare_fixed(partitions, files):
    results = [fixed_partitions(partitions, files, s) for s in STRATEGIES]
    print(f"\n--- Comparison: fixed partitions {partitions} ---")
    print(f"{'Strategy':<10} {'Placed':<7} {'Waiting':<8} {'Internal':<9} {'External':<9} {'Util %':<7}")
    for r in results:
        print(f"{r['strategy']:<10} {r['placed']:<7} {len(r['waiting']):<8} {r['internal']:<9} "
              f"{r['external']:<9} {r['utilization']:<7.1f}")
    print(f"Best for this test: {' and '.join(best_strategy(results))}")
    return results


def compare_variable(memory_size, os_size, events):
    results = [variable_partitions(memory_size, os_size, events, s) for s in STRATEGIES]
    print(f"\n--- Comparison: variable partitions ({memory_size} KB, OS {os_size} KB) ---")
    print(f"{'Strategy':<10} {'Loaded':<7} {'Failed':<7} {'Internal':<9} {'Free':<6} "
          f"{'Holes':<6} {'Largest':<8} {'Ext KB':<7} {'Ext %':<6} {'Util %':<7}")
    for r in results:
        print(f"{r['strategy']:<10} {r['loaded']:<7} {len(r['failed']):<7} {r['internal']:<9} "
              f"{r['total_free']:<6} {len(r['holes']):<6} {r['largest']:<8} {r['external']:<7} "
              f"{r['ext_pct']:<6.1f} {r['utilization']:<7.1f}")
    print(f"Best for this test: {' and '.join(best_strategy(results))}")
    return results


# -----------------------------------------------------------------------------
# picture for the report (same colors as the Gantt charts)
# -----------------------------------------------------------------------------
DEPT_COLORS = {
    "Emergency":  "#2a78d6",
    "Laboratory": "#eb6834",
    "Radiology":  "#1baf7a",
    "Pharmacy":   "#eda100",
    "OS":         "#52514e",
}
FREE_COLOR     = "#ffffff"
INTERNAL_COLOR = "#d6d5d0"


def summary(res):
    """One short line under each memory map."""
    if "partitions" in res:
        return (f"internal = {res['internal']} KB, external = {res['external']} KB, "
                f"waiting = {len(res['waiting'])}")
    return (f"internal = {res['internal']} KB, external = {res['external']} KB ({res['ext_pct']:.0f}%), "
            f"failed loads = {len(res['failed'])}")


def draw_memory_maps(groups, file_name="outputs/memory_maps.png", show=True):
    """groups = [(test title, [result of First, Best, Worst]), ...]"""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    rows = []
    for title, results in groups:
        for r in results:
            bars = fixed_bars(r) if "partitions" in r else variable_bars(r)
            rows.append((f"{title} - {r['strategy']}:  {summary(r)}", bars))

    fig, axes = plt.subplots(len(rows), 1, figsize=(11, 1.0 * len(rows) + 1.2))
    for ax, (title, bars) in zip(axes, rows):
        end = bars[-1][0] + bars[-1][1]
        for start, size, color, label, hatch in bars:
            ax.broken_barh([(start, size)], (0, 1), facecolors=color, edgecolor="#0b0b0b",
                           linewidth=0.6, hatch=hatch)
            if label and size >= 40:
                text_color = "white" if color == DEPT_COLORS["OS"] else "#0b0b0b"
                ax.text(start + size / 2, 0.5, label, ha="center", va="center",
                        fontsize=8, color=text_color)
        ax.set_xlim(0, end)
        ax.set_yticks([])
        ax.tick_params(axis="x", labelsize=7)
        ax.set_title(title, loc="left", fontsize=9)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)

    axes[-1].set_xlabel("Address (KB)")
    legend = [Patch(facecolor=c, edgecolor="#0b0b0b", label=d) for d, c in DEPT_COLORS.items()]
    legend.append(Patch(facecolor=INTERNAL_COLOR, edgecolor="#0b0b0b", hatch="xx", label="Internal frag."))
    legend.append(Patch(facecolor=FREE_COLOR, edgecolor="#0b0b0b", label="Free hole"))
    fig.legend(handles=legend, loc="upper right", ncol=7, frameon=False, fontsize=8)
    fig.suptitle("Hospital Server OS Simulator - Memory Maps", x=0.01, ha="left",
                 fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    Path(file_name).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(file_name, dpi=150)
    print(f"\nMemory maps saved to {file_name}")
    if show:
        plt.show()
    plt.close(fig)


def fixed_bars(res):
    """(start, size, color, label, hatch) for every piece of a fixed-partition map."""
    bars  = []
    start = 0
    for size, f in zip(res["partitions"], res["owner"]):
        if f:
            bars.append((start, f.size, DEPT_COLORS[f.department], f.name, None))
            if size > f.size:
                bars.append((start + f.size, size - f.size, INTERNAL_COLOR, "", "xx"))
        else:
            bars.append((start, size, FREE_COLOR, "free", None))
        start += size
    return bars


def variable_bars(res):
    bars = []
    for start, size, f in res["memory"]:
        if f is None:
            bars.append((start, size, FREE_COLOR, "free", None))
        else:
            bars.append((start, f.size, DEPT_COLORS.get(f.department, "#6250d6"), f.name, None))
            if size > f.size:
                bars.append((start + f.size, size - f.size, INTERNAL_COLOR, "", "xx"))
    return bars


if __name__ == "__main__":
    print("Hospital Server OS Simulator - Real Memory (contiguous allocation)")

    # test 1: fixed partitions
    for s in STRATEGIES:
        print_fixed(fixed_partitions(FIXED_EXAMPLE["partitions"], FIXED_EXAMPLE["files"], s))
    fixed_res = compare_fixed(FIXED_EXAMPLE["partitions"], FIXED_EXAMPLE["files"])

    # test 2 and 3: variable partitions
    var_groups = []
    for title, ex in [("Variable test 1", VARIABLE_EXAMPLE), ("Variable test 2", VARIABLE_EXAMPLE_2)]:
        print(f"\n################ {title} ################")
        for s in STRATEGIES:
            print_variable(variable_partitions(ex["memory_size"], ex["os_size"], ex["events"], s))
        var_groups.append((title, compare_variable(ex["memory_size"], ex["os_size"], ex["events"])))

    try:
        draw_memory_maps([("Fixed", fixed_res)] + var_groups)
    except ImportError:
        print("\nInstall matplotlib to also get the memory map picture:  pip install matplotlib")
