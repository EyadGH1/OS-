from simulator.scheduling_part1.request import Request


def test_request_defaults_and_getters():
    r = Request("P1", 3, 7, 2, "Laboratory")
    assert r.name == "P1"
    assert r.Arrival_Time == 3
    assert r.burst_time == 7
    assert r.priority == 2
    assert r.department == "Laboratory"
    assert r.remaining_time == 7
    assert r.completion_time == 0
    assert r.waiting_time == 0
    assert r.turnaround_time == 0
    assert r.response_time == -1
    assert r.get_arrival_time() == 3
    assert r.get_burst_time() == 7
    assert r.get_priority() == 2
    assert r.get_type() == "Laboratory"
    assert r.is_handled() is False


def test_request_default_department_is_emergency():
    assert Request("P1", 0, 1, 1).department == "Emergency"


def test_request_handled_flag():
    r = Request("P1", 0, 1, 1)
    r.set_handled(True)
    assert r.is_handled() is True
    r.set_handled(False)
    assert r.is_handled() is False


def test_request_reset_restores_scheduling_fields():
    r = Request("P1", 2, 5, 3, "Pharmacy")
    r.remaining_time = 0
    r.completion_time = 10
    r.waiting_time = 3
    r.turnaround_time = 8
    r.response_time = 2
    r.handled = True

    r.reset()

    assert r.remaining_time == 5
    assert r.completion_time == 0
    assert r.waiting_time == 0
    assert r.turnaround_time == 0
    assert r.response_time == -1
    assert r.handled is False
    # reset must not change the original request description
    assert (r.Arrival_Time, r.burst_time, r.priority, r.department) == (2, 5, 3, "Pharmacy")
