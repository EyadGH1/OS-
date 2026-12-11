import threading
import time

# Laboratory = producer, doctors = consumers, shared buffer = results shelf
DEFAULT_SETTINGS = {
    "num_results": 12,
    "buffer_size": 5,
    "num_doctors": 3,
    "delay":       0.001,
}


def _validate_settings(num_results, buffer_size, num_doctors):
    if num_results <= 0 or buffer_size <= 0 or num_doctors <= 0:
        raise ValueError("Results, buffer size and doctors must be greater than 0.")

    if num_results % num_doctors != 0:
        raise ValueError("Number of results must be divisible by the number of doctors.")


class SharedBuffer:
    def __init__(self, size):
        self.size      = size
        self.slots     = [None] * size
        self.in_index  = 0
        self.out_index = 0
        self.count     = 0
        self.events    = []
        self.consumed  = []

    def log(self, thread, action, item):
        self.events.append({
            "step":   len(self.events) + 1,
            "thread": thread,
            "action": action,
            "item":   item if item is not None else "-",
            "count":  self.count,
        })


def _put(buf, item, delay):
    # read the shared values, sleep (the OS may switch threads here), then write
    slot = buf.in_index
    time.sleep(delay)
    buf.slots[slot] = item
    buf.in_index    = (slot + 1) % buf.size

    temp = buf.count
    time.sleep(delay)
    buf.count = temp + 1
    buf.log("Laboratory", "Put", item)


def _take(buf, doctor, delay):
    slot = buf.out_index
    time.sleep(delay)
    item = buf.slots[slot]
    buf.slots[slot] = None
    buf.out_index   = (slot + 1) % buf.size

    temp = buf.count
    time.sleep(delay)
    buf.count = temp - 1
    buf.consumed.append(item)
    buf.log(doctor, "Take" if item is not None else "Take (empty slot)", item)


def _build_result(buf, produced):
    real_items = [x for x in buf.consumed if x is not None]
    duplicates = sorted({x for x in real_items if real_items.count(x) > 1})
    lost       = [x for x in produced if x not in real_items]
    empty      = buf.consumed.count(None)

    correct = (buf.count == 0 and not duplicates and not lost and empty == 0)

    return {
        "correct":     correct,
        "produced":    len(produced),
        "consumed":    len(real_items),
        "final_count": buf.count,
        "duplicates":  duplicates,
        "lost":        lost,
        "empty_reads": empty,
        "events":      buf.events,
    }


def run_without_sync(num_results=12, buffer_size=5, num_doctors=3, delay=0.001):
    _validate_settings(num_results, buffer_size, num_doctors)

    buf      = SharedBuffer(buffer_size)
    produced = [f"R{i + 1}" for i in range(num_results)]
    per_doc  = num_results // num_doctors

    def laboratory():
        for item in produced:
            # no check if the buffer is full, and no lock
            _put(buf, item, delay)

    def doctor(name):
        for _ in range(per_doc):
            # wait until count says there is something (count itself can be wrong)
            tries = 0
            while buf.count <= 0 and tries < 200:
                time.sleep(delay)
                tries += 1
            _take(buf, name, delay)

    threads = [threading.Thread(target=laboratory)]
    for d in range(num_doctors):
        threads.append(threading.Thread(target=doctor, args=(f"Doctor {d + 1}",)))

    for t in threads:
        t.start()
    for t in threads:
        t.join()

    return _build_result(buf, produced)


def run_with_sync(num_results=12, buffer_size=5, num_doctors=3, delay=0.001):
    _validate_settings(num_results, buffer_size, num_doctors)

    buf      = SharedBuffer(buffer_size)
    produced = [f"R{i + 1}" for i in range(num_results)]
    per_doc  = num_results // num_doctors

    mutex = threading.Lock()                    # only one thread inside the buffer
    empty = threading.Semaphore(buffer_size)    # free slots
    full  = threading.Semaphore(0)              # results ready to read

    def laboratory():
        for item in produced:
            empty.acquire()     # wait(empty)
            mutex.acquire()
            _put(buf, item, delay)
            mutex.release()
            full.release()      # signal(full)

    def doctor(name):
        for _ in range(per_doc):
            full.acquire()      # wait(full)
            mutex.acquire()
            _take(buf, name, delay)
            mutex.release()
            empty.release()     # signal(empty)

    threads = [threading.Thread(target=laboratory)]
    for d in range(num_doctors):
        threads.append(threading.Thread(target=doctor, args=(f"Doctor {d + 1}",)))

    for t in threads:
        t.start()
    for t in threads:
        t.join()

    return _build_result(buf, produced)
