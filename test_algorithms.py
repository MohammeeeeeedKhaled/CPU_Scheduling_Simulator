"""Unit tests verifying all CPU scheduling algorithms, metrics, idle handling, and validation."""

import pytest

from algorithms import (
    ALGORITHMS,
    Process,
    QueueConfig,
    compare_all_algorithms,
    get_sample_processes,
    get_snapshot_at_time,
    run_algorithm,
)


def test_fcfs_convoy_order():
    # P1(24), P2(3), P3(3) -> Avg WT = 17
    procs = [
        Process("P1", 0, 24),
        Process("P2", 0, 3),
        Process("P3", 0, 3),
    ]
    res = run_algorithm("FCFS (First-Come, First-Served)", procs)
    assert [(b.pid, b.start, b.end) for b in res.gantt] == [
        ("P1", 0, 24),
        ("P2", 24, 27),
        ("P3", 27, 30),
    ]
    assert pytest.approx(res.avg_waiting_time) == 17.0


def test_fcfs_short_first_order():
    # P2(3), P3(3), P1(24) -> Avg WT = 3
    procs = [
        Process("P2", 0, 3),
        Process("P3", 0, 3),
        Process("P1", 0, 24),
    ]
    res = run_algorithm("FCFS (First-Come, First-Served)", procs)
    assert pytest.approx(res.avg_waiting_time) == 3.0


def test_sjf_non_preemptive():
    # P1(6), P2(8), P3(7), P4(3) -> P4, P1, P3, P2 -> Avg WT = 7
    procs = [
        Process("P1", 0, 6),
        Process("P2", 0, 8),
        Process("P3", 0, 7),
        Process("P4", 0, 3),
    ]
    res = run_algorithm("SJF (Shortest-Job-First, Non-Preemptive)", procs)
    assert [(b.pid, b.start, b.end) for b in res.gantt] == [
        ("P4", 0, 3),
        ("P1", 3, 9),
        ("P3", 9, 16),
        ("P2", 16, 24),
    ]
    assert pytest.approx(res.avg_waiting_time) == 7.0


def test_srtf_preemptive():
    # P1(0,8), P2(1,4), P3(2,9), P4(3,5) -> Avg WT = 6.5
    procs = [
        Process("P1", 0, 8),
        Process("P2", 1, 4),
        Process("P3", 2, 9),
        Process("P4", 3, 5),
    ]
    res = run_algorithm("SRTF (Shortest Remaining Time First)", procs)
    assert [(b.pid, b.start, b.end) for b in res.gantt] == [
        ("P1", 0, 1),
        ("P2", 1, 5),
        ("P4", 5, 10),
        ("P1", 10, 17),
        ("P3", 17, 26),
    ]
    assert pytest.approx(res.avg_waiting_time) == 6.5


def test_round_robin():
    # P1(24), P2(3), P3(3), q=4 -> P1:0-4, P2:4-7, P3:7-10, P1:10-30
    procs = [
        Process("P1", 0, 24),
        Process("P2", 0, 3),
        Process("P3", 0, 3),
    ]
    res = run_algorithm("Round Robin (RR)", procs, quantum=4)
    assert [(b.pid, b.start, b.end) for b in res.gantt] == [
        ("P1", 0, 4),
        ("P2", 4, 7),
        ("P3", 7, 10),
        ("P1", 10, 30),
    ]
    by_pid = {r.pid: r for r in res.results}
    assert by_pid["P1"].waiting_time == 6
    assert by_pid["P2"].waiting_time == 4
    assert by_pid["P3"].waiting_time == 7
    assert by_pid["P1"].response_time == 0
    assert by_pid["P2"].response_time == 4
    assert by_pid["P3"].response_time == 7


def test_priority_non_preemptive():
    # P1(10,3), P2(1,1), P3(2,4), P4(1,5), P5(5,2) -> Avg WT = 8.2
    procs = [
        Process("P1", 0, 10, 3),
        Process("P2", 0, 1, 1),
        Process("P3", 0, 2, 4),
        Process("P4", 0, 1, 5),
        Process("P5", 0, 5, 2),
    ]
    res = run_algorithm("Priority (Non-Preemptive)", procs)
    assert [(b.pid, b.start, b.end) for b in res.gantt] == [
        ("P2", 0, 1),
        ("P5", 1, 6),
        ("P1", 6, 16),
        ("P3", 16, 18),
        ("P4", 18, 19),
    ]
    assert pytest.approx(res.avg_waiting_time) == 8.2


def test_priority_preemptive_with_arrivals():
    procs = [
        Process("P1", 0, 7, 3),
        Process("P2", 2, 4, 1),
        Process("P3", 4, 2, 2),
    ]
    res = run_algorithm("Priority (Preemptive)", procs)
    assert [(b.pid, b.start, b.end) for b in res.gantt] == [
        ("P1", 0, 2),
        ("P2", 2, 6),
        ("P3", 6, 8),
        ("P1", 8, 13),
    ]


def test_priority_round_robin():
    # P1(4,3), P2(5,2), P3(8,2), P4(7,1), P5(3,3), q=2
    procs = [
        Process("P1", 0, 4, 3),
        Process("P2", 0, 5, 2),
        Process("P3", 0, 8, 2),
        Process("P4", 0, 7, 1),
        Process("P5", 0, 3, 3),
    ]
    res = run_algorithm("Priority with Round Robin", procs, quantum=2)
    assert [(b.pid, b.start, b.end) for b in res.gantt] == [
        ("P4", 0, 7),
        ("P2", 7, 9),
        ("P3", 9, 11),
        ("P2", 11, 13),
        ("P3", 13, 15),
        ("P2", 15, 16),
        ("P3", 16, 20),
        ("P1", 20, 22),
        ("P5", 22, 24),
        ("P1", 24, 26),
        ("P5", 26, 27),
    ]


def test_mlq_preempts_background_on_foreground_arrival():
    # Q0 (priority <= 2) uses RR(q=2), Q1 (priority > 2) uses FCFS
    procs = [
        Process("B1", 0, 6, priority=4),   # starts at t=0 in Q1
        Process("F1", 2, 3, priority=1),   # arrives at t=2 in Q0, preempts B1
    ]
    res = run_algorithm("Multilevel Queue (MLQ)", procs, quantum=2)
    assert [(b.pid, b.start, b.end) for b in res.gantt] == [
        ("B1", 0, 2),
        ("F1", 2, 5),
        ("B1", 5, 9),
    ]


def test_mlfq_queue_demotion():
    # Q0=RR(8), Q1=RR(16), Q2=FCFS
    procs = [Process("P1", 0, 30)]
    res = run_algorithm("Multilevel Feedback Queue (MLFQ)", procs, quantum=8)
    assert [(b.pid, b.start, b.end, b.queue_level) for b in res.gantt] == [
        ("P1", 0, 8, 0),
        ("P1", 8, 24, 1),
        ("P1", 24, 30, 2),
    ]


def test_cpu_idle_time_handled_across_all_algorithms():
    procs = [
        Process("P1", 3, 4, priority=1),
        Process("P2", 10, 2, priority=3),
    ]
    for name in ALGORITHMS:
        res = run_algorithm(name, procs, quantum=2)
        assert res.gantt[0].pid == "IDLE"
        assert (res.gantt[0].start, res.gantt[0].end) == (0, 3)
        idle_blocks = [b for b in res.gantt if b.pid == "IDLE"]
        assert [(b.start, b.end) for b in idle_blocks] == [(0, 3), (7, 10)]
        assert pytest.approx(res.cpu_utilization) == (6 / 12 * 100.0)


def test_compare_all_runs_every_algorithm():
    sample = get_sample_processes()
    results = compare_all_algorithms(sample, quantum=3)
    assert len(results) == len(ALGORITHMS)
    # Verify differentiating comparison metrics vary across algorithms
    assert len({r.context_switches for r in results}) > 1
    assert len({r.max_waiting_time for r in results}) > 1


def test_validation_rejects_invalid_inputs():
    with pytest.raises(ValueError, match="at least one"):
        run_algorithm("FCFS (First-Come, First-Served)", [])

    with pytest.raises(ValueError, match="Arrival Time"):
        run_algorithm("FCFS (First-Come, First-Served)", [Process("P1", -1, 5)])

    with pytest.raises(ValueError, match="Burst Time"):
        run_algorithm("FCFS (First-Come, First-Served)", [Process("P1", 0, 0)])

    with pytest.raises(ValueError, match="Priority"):
        run_algorithm("Priority (Preemptive)", [Process("P1", 0, 5, -2)])

    with pytest.raises(ValueError, match="Duplicate"):
        run_algorithm(
            "FCFS (First-Come, First-Served)",
            [Process("P1", 0, 3), Process("P1", 1, 2)],
        )

    with pytest.raises(ValueError, match="Time Quantum"):
        run_algorithm("Round Robin (RR)", [Process("P1", 0, 4)], quantum=0)


def test_live_snapshot_progression():
    procs = [
        Process("P1", 0, 3),
        Process("P2", 1, 2),
    ]
    res = run_algorithm("FCFS (First-Come, First-Served)", procs)

    s0 = get_snapshot_at_time(res, 0)
    assert s0.current_time == 0
    assert s0.cpu_status == "Running P1"
    assert not s0.is_finished
    assert s0.partial_gantt == []

    s2 = get_snapshot_at_time(res, 2)
    assert s2.current_time == 2
    assert s2.cpu_status == "Running P1"
    assert s2.ready_pids == ["P2"]
    assert [(b.pid, b.start, b.end) for b in s2.partial_gantt] == [("P1", 0, 2)]

    s5 = get_snapshot_at_time(res, 5)
    assert s5.is_finished
    assert s5.cpu_status == "Finished"
    assert s5.completed_pids == ["P1", "P2"]


def test_mlq_custom_per_queue_algorithms():
    # Q0 (Prio 0-1) = SRTF, Q1 (Prio 2-3) = SJF, Q2 (Prio >= 4) = Round Robin (q=2)
    procs = [
        Process("H1", 0, 5, priority=0),   # Q0
        Process("H2", 1, 2, priority=1),   # Q0: preempts H1 via SRTF (2 < 4)
        Process("M1", 0, 6, priority=2),   # Q1
        Process("M2", 0, 2, priority=3),   # Q1: shorter burst runs first via SJF
        Process("L1", 0, 3, priority=5),   # Q2
        Process("L2", 0, 3, priority=4),   # Q2: shares RR(q=2) with L1
    ]
    cfgs = [
        QueueConfig("SRTF", 2),
        QueueConfig("SJF", 2),
        QueueConfig("Round Robin", 2),
    ]
    res = run_algorithm("Multilevel Queue (MLQ)", procs, queue_configs=cfgs)
    assert [(b.pid, b.start, b.end, b.queue_level) for b in res.gantt] == [
        ("H1", 0, 1, 0),
        ("H2", 1, 3, 0),
        ("H1", 3, 7, 0),
        ("M2", 7, 9, 1),
        ("M1", 9, 15, 1),
        ("L1", 15, 17, 2),
        ("L2", 17, 19, 2),
        ("L1", 19, 20, 2),
        ("L2", 20, 21, 2),
    ]


def test_mlfq_custom_queue_algorithms():
    # Q0 = Round Robin (q=2), Q1 = SJF (runs demoted jobs shortest-first), Q2 = FCFS
    procs = [
        Process("P1", 0, 6),  # runs 2 in Q0 (rem=4), demotes to Q1
        Process("P2", 0, 4),  # runs 2 in Q0 (rem=2), demotes to Q1
    ]
    cfgs = [
        QueueConfig("Round Robin", 2),
        QueueConfig("SJF", 2),
        QueueConfig("FCFS", 2),
    ]
    res = run_algorithm("Multilevel Feedback Queue (MLFQ)", procs, queue_configs=cfgs)
    assert [(b.pid, b.start, b.end, b.queue_level) for b in res.gantt] == [
        ("P1", 0, 2, 0),
        ("P2", 2, 4, 0),
        ("P2", 4, 6, 1),  # P2 has smaller burst than P1 in Q1 SJF
        ("P1", 6, 10, 1),
    ]
