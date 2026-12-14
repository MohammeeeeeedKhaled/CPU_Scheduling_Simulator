"""
CPU Scheduling Algorithms Module
--------------------------------
Implements 9 classic CPU scheduling algorithms and modes:
1. FCFS  - First-Come, First-Served (Non-preemptive)
2. SJF   - Shortest-Job-First (Non-preemptive)
3. SRTF  - Shortest Remaining Time First (Preemptive SJF)
4. Priority (Non-preemptive) - Smallest integer = highest priority
5. Priority (Preemptive)     - Preempts when a higher-priority process arrives
6. RR    - Round Robin (Preemptive with Time Quantum)
7. Priority with Round Robin - Highest priority first; same priority uses RR
8. MLQ   - Multilevel Queue (Q0: Priority <= 2 -> RR, Q1: Priority > 2 -> FCFS)
9. MLFQ  - Multilevel Feedback Queue (Q0: RR(q) -> Q1: RR(2q) -> Q2: FCFS)
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional


@dataclass
class Process:
    """Represents a single process entered by the user."""

    pid: str
    arrival_time: int
    burst_time: int
    priority: int = 0


@dataclass
class GanttBlock:
    """Represents one contiguous slice of CPU execution (or IDLE time)."""

    pid: str
    start: int
    end: int
    queue_level: Optional[int] = None

    @property
    def duration(self) -> int:
        return self.end - self.start


@dataclass
class ProcessResult:
    """Computed scheduling metrics for a single process."""

    pid: str
    arrival_time: int
    burst_time: int
    priority: int
    completion_time: int
    turnaround_time: int
    waiting_time: int
    response_time: int


@dataclass
class SimulationResult:
    """Complete output of running a scheduling algorithm on a process list."""

    algorithm: str
    gantt: List[GanttBlock]
    results: List[ProcessResult]
    avg_waiting_time: float
    avg_turnaround_time: float
    avg_response_time: float
    max_waiting_time: int
    context_switches: int
    cpu_utilization: float
    throughput: float


@dataclass
class _SimState:
    """Internal mutable state for tracking a process during simulation."""

    index: int
    pid: str
    arrival_time: int
    burst_time: int
    priority: int
    remaining_time: int
    first_start: Optional[int] = None
    completion_time: int = 0
    slice_remaining: int = 0


# Algorithms available inside individual queues of MLQ and MLFQ.
QUEUE_ALGORITHMS = (
    "Round Robin",
    "FCFS",
    "SJF",
    "SRTF",
    "Priority (NP)",
    "Priority (P)",
)


@dataclass
class QueueConfig:
    """Configuration for one queue level inside MLQ or MLFQ."""

    algorithm: str = "FCFS"
    quantum: int = 2


def default_mlq_config(quantum: int = 3) -> List[QueueConfig]:
    """Default 3-level MLQ: Q0 (Prio 0-1) RR, Q1 (Prio 2-3) SJF, Q2 (Prio >= 4) FCFS."""
    return [
        QueueConfig(algorithm="Round Robin", quantum=quantum),
        QueueConfig(algorithm="SJF", quantum=quantum),
        QueueConfig(algorithm="FCFS", quantum=quantum),
    ]


def default_mlfq_config(quantum: int = 3) -> List[QueueConfig]:
    """Default 3-level MLFQ: Q0 RR(q) -> Q1 RR(2q) -> Q2 FCFS."""
    return [
        QueueConfig(algorithm="Round Robin", quantum=quantum),
        QueueConfig(algorithm="Round Robin", quantum=2 * quantum),
        QueueConfig(algorithm="FCFS", quantum=2 * quantum),
    ]


# Metadata describing each algorithm for the GUI and comparison feature.
ALGORITHMS: Dict[str, Dict[str, object]] = {
    "FCFS (First-Come, First-Served)": {
        "key": "fcfs",
        "uses_priority": False,
        "uses_quantum": False,
        "description": (
            "Non-preemptive: Processes are executed strictly in order of arrival "
            "(ties broken by table order)."
        ),
    },
    "SJF (Shortest-Job-First, Non-Preemptive)": {
        "key": "sjf",
        "uses_priority": False,
        "uses_quantum": False,
        "description": (
            "Non-preemptive: Selects the ready process with the smallest CPU burst time."
        ),
    },
    "SRTF (Shortest Remaining Time First)": {
        "key": "srtf",
        "uses_priority": False,
        "uses_quantum": False,
        "description": (
            "Preemptive SJF: Switches immediately if a newly arriving process has a "
            "shorter remaining burst than the running process."
        ),
    },
    "Priority (Non-Preemptive)": {
        "key": "priority_np",
        "uses_priority": True,
        "uses_quantum": False,
        "description": (
            "Non-preemptive: Selects the ready process with the highest priority "
            "(smallest integer = highest priority)."
        ),
    },
    "Priority (Preemptive)": {
        "key": "priority_p",
        "uses_priority": True,
        "uses_quantum": False,
        "description": (
            "Preemptive: Immediately preempts the CPU if a higher-priority process "
            "(smaller integer) arrives."
        ),
    },
    "Round Robin (RR)": {
        "key": "rr",
        "uses_priority": False,
        "uses_quantum": True,
        "description": (
            "Preemptive time-sharing: Each ready process runs for at most one Time Quantum (q) "
            "before moving to the back of the ready queue."
        ),
    },
    "Priority with Round Robin": {
        "key": "priority_rr",
        "uses_priority": True,
        "uses_quantum": True,
        "description": (
            "Preemptive across priority levels; processes sharing the same priority "
            "execute in Round Robin order using Time Quantum (q)."
        ),
    },
    "Multilevel Queue (MLQ)": {
        "key": "mlq",
        "uses_priority": True,
        "uses_quantum": False,
        "uses_queues": True,
        "description": (
            "Three fixed priority queues (Q0: Prio 0-1 > Q1: Prio 2-3 > Q2: Prio >= 4). "
            "Pick any scheduling algorithm for each queue below."
        ),
    },
    "Multilevel Feedback Queue (MLFQ)": {
        "key": "mlfq",
        "uses_priority": False,
        "uses_quantum": False,
        "uses_queues": True,
        "description": (
            "Three dynamic queues (Q0 > Q1 > Q2) with feedback demotion when a queue's quantum expires. "
            "Customize each queue's algorithm and quantum below."
        ),
    },
}


def validate_inputs(
    processes: List[Process],
    quantum: Optional[int] = None,
    require_quantum: bool = False,
) -> None:
    """Validate process list and time quantum before running any simulation."""
    if not processes:
        raise ValueError("Please add at least one process before running the simulation.")

    seen_pids = set()
    for i, proc in enumerate(processes, start=1):
        pid = proc.pid.strip()
        if not pid:
            raise ValueError(f"Row {i}: Process ID cannot be empty.")
        if pid.upper() == "IDLE":
            raise ValueError("Process ID cannot be 'IDLE' (reserved for CPU idle periods).")
        if pid in seen_pids:
            raise ValueError(f"Duplicate Process ID '{pid}'. Every Process ID must be unique.")
        seen_pids.add(pid)

        if proc.arrival_time < 0:
            raise ValueError(f"Process '{pid}': Arrival Time cannot be negative.")
        if proc.burst_time <= 0:
            raise ValueError(f"Process '{pid}': Burst Time must be greater than 0.")
        if proc.priority < 0:
            raise ValueError(f"Process '{pid}': Priority cannot be negative.")

    if require_quantum:
        if quantum is None or quantum <= 0:
            raise ValueError("Time Quantum must be a positive integer greater than 0.")


def _init_states(processes: List[Process]) -> List[_SimState]:
    """Create fresh internal simulation state objects preserving input order."""
    return [
        _SimState(
            index=idx,
            pid=p.pid.strip(),
            arrival_time=p.arrival_time,
            burst_time=p.burst_time,
            priority=p.priority,
            remaining_time=p.burst_time,
        )
        for idx, p in enumerate(processes)
    ]


def _append_gantt(
    gantt: List[GanttBlock],
    pid: str,
    start: int,
    end: int,
    queue_level: Optional[int] = None,
) -> None:
    """Append a Gantt block, merging with the previous block if contiguous & identical."""
    if end <= start:
        return
    if (
        gantt
        and gantt[-1].pid == pid
        and gantt[-1].end == start
        and gantt[-1].queue_level == queue_level
    ):
        gantt[-1].end = end
    else:
        gantt.append(GanttBlock(pid=pid, start=start, end=end, queue_level=queue_level))


def _finalize_result(
    algorithm_name: str,
    states: List[_SimState],
    gantt: List[GanttBlock],
) -> SimulationResult:
    """Compute per-process metrics and overall averages from finished simulation states."""
    results: List[ProcessResult] = []
    for st in states:
        tat = st.completion_time - st.arrival_time
        wt = tat - st.burst_time
        rt = (st.first_start if st.first_start is not None else st.arrival_time) - st.arrival_time
        results.append(
            ProcessResult(
                pid=st.pid,
                arrival_time=st.arrival_time,
                burst_time=st.burst_time,
                priority=st.priority,
                completion_time=st.completion_time,
                turnaround_time=tat,
                waiting_time=wt,
                response_time=rt,
            )
        )

    n = len(results)
    avg_wt = sum(r.waiting_time for r in results) / n
    avg_tat = sum(r.turnaround_time for r in results) / n
    avg_rt = sum(r.response_time for r in results) / n
    max_wt = max((r.waiting_time for r in results), default=0)

    proc_blocks = [b for b in gantt if b.pid != "IDLE"]
    context_switches = sum(
        1 for i in range(1, len(proc_blocks)) if proc_blocks[i].pid != proc_blocks[i - 1].pid
    )

    total_time = gantt[-1].end if gantt else 0
    total_burst = sum(r.burst_time for r in results)
    cpu_util = (total_burst / total_time * 100.0) if total_time > 0 else 0.0
    throughput = (n / total_time) if total_time > 0 else 0.0

    return SimulationResult(
        algorithm=algorithm_name,
        gantt=gantt,
        results=results,
        avg_waiting_time=avg_wt,
        avg_turnaround_time=avg_tat,
        avg_response_time=avg_rt,
        max_waiting_time=max_wt,
        context_switches=context_switches,
        cpu_utilization=cpu_util,
        throughput=throughput,
    )


def _run_fcfs(processes: List[Process]) -> SimulationResult:
    states = _init_states(processes)
    ordered = sorted(states, key=lambda s: (s.arrival_time, s.index))
    gantt: List[GanttBlock] = []
    current_time = 0

    for st in ordered:
        if current_time < st.arrival_time:
            _append_gantt(gantt, "IDLE", current_time, st.arrival_time)
            current_time = st.arrival_time

        st.first_start = current_time
        end_time = current_time + st.burst_time
        _append_gantt(gantt, st.pid, current_time, end_time)
        current_time = end_time
        st.remaining_time = 0
        st.completion_time = current_time

    return _finalize_result("FCFS (First-Come, First-Served)", states, gantt)


def _run_non_preemptive_selector(
    processes: List[Process],
    algorithm_name: str,
    key_fn: Callable[[_SimState], tuple],
) -> SimulationResult:
    """Shared non-preemptive simulation loop for SJF and Non-Preemptive Priority."""
    states = _init_states(processes)
    n = len(states)
    completed = 0
    current_time = 0
    gantt: List[GanttBlock] = []

    while completed < n:
        ready = [
            st for st in states if st.remaining_time > 0 and st.arrival_time <= current_time
        ]
        if not ready:
            next_arrival = min(st.arrival_time for st in states if st.remaining_time > 0)
            _append_gantt(gantt, "IDLE", current_time, next_arrival)
            current_time = next_arrival
            continue

        chosen = min(ready, key=key_fn)
        chosen.first_start = current_time
        end_time = current_time + chosen.burst_time
        _append_gantt(gantt, chosen.pid, current_time, end_time)
        current_time = end_time
        chosen.remaining_time = 0
        chosen.completion_time = current_time
        completed += 1

    return _finalize_result(algorithm_name, states, gantt)


def _run_preemptive_selector(
    processes: List[Process],
    algorithm_name: str,
    key_fn: Callable[[_SimState], tuple],
) -> SimulationResult:
    """Shared event-driven preemptive loop for SRTF and Preemptive Priority."""
    states = _init_states(processes)
    n = len(states)
    completed = 0
    current_time = 0
    gantt: List[GanttBlock] = []

    while completed < n:
        ready = [
            st for st in states if st.remaining_time > 0 and st.arrival_time <= current_time
        ]
        if not ready:
            next_arrival = min(st.arrival_time for st in states if st.remaining_time > 0)
            _append_gantt(gantt, "IDLE", current_time, next_arrival)
            current_time = next_arrival
            continue

        chosen = min(ready, key=key_fn)
        if chosen.first_start is None:
            chosen.first_start = current_time

        # Advance only until either the process finishes or the next process arrives.
        future_arrivals = [
            st.arrival_time
            for st in states
            if st.remaining_time > 0 and st.arrival_time > current_time
        ]
        next_event = min(future_arrivals) if future_arrivals else None
        run_for = (
            chosen.remaining_time
            if next_event is None
            else min(chosen.remaining_time, next_event - current_time)
        )

        end_time = current_time + run_for
        _append_gantt(gantt, chosen.pid, current_time, end_time)
        current_time = end_time
        chosen.remaining_time -= run_for

        if chosen.remaining_time == 0:
            chosen.completion_time = current_time
            completed += 1

    return _finalize_result(algorithm_name, states, gantt)


def _run_round_robin(processes: List[Process], quantum: int) -> SimulationResult:
    states = _init_states(processes)
    unarrived = deque(sorted(states, key=lambda s: (s.arrival_time, s.index)))
    ready: deque[_SimState] = deque()
    gantt: List[GanttBlock] = []
    current_time = 0

    while unarrived and unarrived[0].arrival_time <= current_time:
        ready.append(unarrived.popleft())

    while ready or unarrived:
        if not ready:
            next_arrival = unarrived[0].arrival_time
            _append_gantt(gantt, "IDLE", current_time, next_arrival)
            current_time = next_arrival
            while unarrived and unarrived[0].arrival_time <= current_time:
                ready.append(unarrived.popleft())
            continue

        proc = ready.popleft()
        if proc.first_start is None:
            proc.first_start = current_time

        run_for = min(quantum, proc.remaining_time)
        end_time = current_time + run_for
        _append_gantt(gantt, proc.pid, current_time, end_time)
        current_time = end_time
        proc.remaining_time -= run_for

        # Newly arrived processes enter the ready queue before the preempted process.
        while unarrived and unarrived[0].arrival_time <= current_time:
            ready.append(unarrived.popleft())

        if proc.remaining_time > 0:
            ready.append(proc)
        else:
            proc.completion_time = current_time

    return _finalize_result("Round Robin (RR)", states, gantt)


def _run_priority_rr(processes: List[Process], quantum: int) -> SimulationResult:
    """
    Priority Scheduling with Round Robin:
    Always runs the highest-priority ready queue (smallest integer = highest priority).
    Processes with the same priority share CPU using Round Robin with Time Quantum q.
    """
    states = _init_states(processes)
    unarrived = deque(sorted(states, key=lambda s: (s.arrival_time, s.index)))
    queues: Dict[int, deque[_SimState]] = {}
    gantt: List[GanttBlock] = []
    current_time = 0

    def enqueue(st: _SimState) -> None:
        queues.setdefault(st.priority, deque()).append(st)

    while unarrived and unarrived[0].arrival_time <= current_time:
        enqueue(unarrived.popleft())

    while unarrived or any(queues.values()):
        non_empty_priorities = [p for p, q in queues.items() if q]
        if not non_empty_priorities:
            next_arrival = unarrived[0].arrival_time
            _append_gantt(gantt, "IDLE", current_time, next_arrival)
            current_time = next_arrival
            while unarrived and unarrived[0].arrival_time <= current_time:
                enqueue(unarrived.popleft())
            continue

        highest_prio = min(non_empty_priorities)
        proc = queues[highest_prio].popleft()
        if proc.first_start is None:
            proc.first_start = current_time

        max_slice = min(quantum, proc.remaining_time)
        # Check if a strictly higher-priority process will arrive before this slice finishes.
        higher_arrival = next(
            (
                u.arrival_time
                for u in unarrived
                if u.priority < highest_prio and u.arrival_time < current_time + max_slice
            ),
            None,
        )
        run_for = max_slice if higher_arrival is None else (higher_arrival - current_time)

        end_time = current_time + run_for
        _append_gantt(gantt, proc.pid, current_time, end_time)
        current_time = end_time
        proc.remaining_time -= run_for

        while unarrived and unarrived[0].arrival_time <= current_time:
            enqueue(unarrived.popleft())

        if proc.remaining_time > 0:
            queues[highest_prio].append(proc)
        else:
            proc.completion_time = current_time

    return _finalize_result("Priority with Round Robin", states, gantt)


def _validate_queue_configs(queue_configs: List[QueueConfig]) -> None:
    if len(queue_configs) != 3:
        raise ValueError("Exactly 3 queue configurations (Q0, Q1, Q2) are required.")
    for idx, cfg in enumerate(queue_configs):
        if cfg.algorithm not in QUEUE_ALGORITHMS:
            raise ValueError(f"Q{idx}: Unknown queue algorithm '{cfg.algorithm}'.")
        if cfg.algorithm == "Round Robin" and cfg.quantum <= 0:
            raise ValueError(f"Q{idx}: Round Robin Time Quantum must be greater than 0.")


def _mlq_target_queue(priority: int) -> int:
    if priority <= 1:
        return 0
    if priority <= 3:
        return 1
    return 2


def _run_multilevel(
    processes: List[Process],
    algorithm_name: str,
    queue_configs: List[QueueConfig],
    is_feedback: bool,
) -> SimulationResult:
    """
    Unified 3-level scheduler supporting custom per-queue algorithms:
    - Fixed priority across queues: Q0 > Q1 > Q2 (higher queue preempts lower queue).
    - In MLQ (`is_feedback=False`), processes are routed permanently by priority.
    - In MLFQ (`is_feedback=True`), all new arrivals enter Q0 and demote on RR quantum expiry.
    """
    _validate_queue_configs(queue_configs)
    states = _init_states(processes)
    unarrived = deque(sorted(states, key=lambda s: (s.arrival_time, s.index)))
    queues: List[deque[_SimState]] = [deque(), deque(), deque()]
    locked: List[Optional[_SimState]] = [None, None, None]
    gantt: List[GanttBlock] = []
    current_time = 0

    def target_queue_for_new(st: _SimState) -> int:
        return 0 if is_feedback else _mlq_target_queue(st.priority)

    def enqueue_to(st: _SimState, q_idx: int, front: bool = False) -> None:
        cfg = queue_configs[q_idx]
        if cfg.algorithm == "Round Robin" and st.slice_remaining <= 0:
            st.slice_remaining = cfg.quantum
        if front:
            queues[q_idx].appendleft(st)
        else:
            queues[q_idx].append(st)

    while unarrived and unarrived[0].arrival_time <= current_time:
        st = unarrived.popleft()
        enqueue_to(st, target_queue_for_new(st))

    while unarrived or any(queues) or any(locked):
        active_q = next(
            (i for i in range(3) if locked[i] is not None or queues[i]),
            None,
        )
        if active_q is None:
            next_arrival = unarrived[0].arrival_time
            _append_gantt(gantt, "IDLE", current_time, next_arrival)
            current_time = next_arrival
            while unarrived and unarrived[0].arrival_time <= current_time:
                st = unarrived.popleft()
                enqueue_to(st, target_queue_for_new(st))
            continue

        cfg = queue_configs[active_q]
        algo = cfg.algorithm

        # Select next process to execute in active_q
        if locked[active_q] is not None:
            proc = locked[active_q]
            assert proc is not None
        elif algo == "FCFS":
            proc = queues[active_q].popleft()
            locked[active_q] = proc
        elif algo == "SJF":
            proc = min(queues[active_q], key=lambda s: (s.burst_time, s.arrival_time, s.index))
            queues[active_q].remove(proc)
            locked[active_q] = proc
        elif algo == "Priority (NP)":
            proc = min(queues[active_q], key=lambda s: (s.priority, s.arrival_time, s.index))
            queues[active_q].remove(proc)
            locked[active_q] = proc
        elif algo == "SRTF":
            proc = min(queues[active_q], key=lambda s: (s.remaining_time, s.arrival_time, s.index))
        elif algo == "Priority (P)":
            proc = min(queues[active_q], key=lambda s: (s.priority, s.arrival_time, s.index))
        else:  # "Round Robin"
            proc = queues[active_q].popleft()
            if proc.slice_remaining <= 0:
                proc.slice_remaining = cfg.quantum

        if proc.first_start is None:
            proc.first_start = current_time

        max_slice = (
            min(proc.slice_remaining, proc.remaining_time)
            if algo == "Round Robin"
            else proc.remaining_time
        )

        # Determine earliest future arrival that could preempt active_q
        same_q_preemptive = algo in ("SRTF", "Priority (P)")
        interrupt_time: Optional[int] = None
        for u in unarrived:
            if u.arrival_time >= current_time + max_slice:
                break
            u_q = target_queue_for_new(u)
            if u_q < active_q or (same_q_preemptive and u_q == active_q):
                interrupt_time = u.arrival_time
                break

        run_for = max_slice if interrupt_time is None else (interrupt_time - current_time)
        end_time = current_time + run_for
        _append_gantt(gantt, proc.pid, current_time, end_time, queue_level=active_q)
        current_time = end_time
        proc.remaining_time -= run_for
        if algo == "Round Robin":
            proc.slice_remaining -= run_for

        while unarrived and unarrived[0].arrival_time <= current_time:
            st = unarrived.popleft()
            enqueue_to(st, target_queue_for_new(st))

        if proc.remaining_time == 0:
            proc.completion_time = current_time
            if locked[active_q] is proc:
                locked[active_q] = None
            if proc in queues[active_q]:
                queues[active_q].remove(proc)
        elif algo == "Round Robin":
            if proc.slice_remaining > 0:
                # Interrupted mid-quantum by higher queue; resume front when active_q returns.
                enqueue_to(proc, active_q, front=True)
            else:
                if is_feedback and active_q < 2:
                    proc.slice_remaining = 0
                    enqueue_to(proc, active_q + 1)
                else:
                    proc.slice_remaining = cfg.quantum
                    enqueue_to(proc, active_q)

    return _finalize_result(algorithm_name, states, gantt)


def run_algorithm(
    algorithm_name: str,
    processes: List[Process],
    quantum: Optional[int] = None,
    queue_configs: Optional[List[QueueConfig]] = None,
) -> SimulationResult:
    """Validate inputs and execute the chosen scheduling algorithm."""
    if algorithm_name not in ALGORITHMS:
        raise ValueError(f"Unknown scheduling algorithm: '{algorithm_name}'.")

    meta = ALGORITHMS[algorithm_name]
    uses_quantum = bool(meta["uses_quantum"])
    validate_inputs(processes, quantum=quantum, require_quantum=uses_quantum)

    key = str(meta["key"])
    if key == "fcfs":
        return _run_fcfs(processes)
    if key == "sjf":
        return _run_non_preemptive_selector(
            processes,
            algorithm_name,
            key_fn=lambda s: (s.burst_time, s.arrival_time, s.index),
        )
    if key == "srtf":
        return _run_preemptive_selector(
            processes,
            algorithm_name,
            key_fn=lambda s: (s.remaining_time, s.arrival_time, s.index),
        )
    if key == "priority_np":
        return _run_non_preemptive_selector(
            processes,
            algorithm_name,
            key_fn=lambda s: (s.priority, s.arrival_time, s.index),
        )
    if key == "priority_p":
        return _run_preemptive_selector(
            processes,
            algorithm_name,
            key_fn=lambda s: (s.priority, s.arrival_time, s.index),
        )
    if key == "rr":
        assert quantum is not None
        return _run_round_robin(processes, quantum)
    if key == "priority_rr":
        assert quantum is not None
        return _run_priority_rr(processes, quantum)
    if key == "mlq":
        cfgs = queue_configs if queue_configs is not None else default_mlq_config(quantum or 3)
        return _run_multilevel(processes, algorithm_name, cfgs, is_feedback=False)
    if key == "mlfq":
        cfgs = queue_configs if queue_configs is not None else default_mlfq_config(quantum or 3)
        return _run_multilevel(processes, algorithm_name, cfgs, is_feedback=True)

    raise ValueError(f"Unhandled algorithm key: '{key}'.")


def compare_all_algorithms(
    processes: List[Process],
    quantum: int,
    mlq_configs: Optional[List[QueueConfig]] = None,
    mlfq_configs: Optional[List[QueueConfig]] = None,
) -> List[SimulationResult]:
    """Run all implemented algorithms on the same dataset for side-by-side comparison."""
    validate_inputs(processes, quantum=quantum, require_quantum=True)
    results: List[SimulationResult] = []
    for name, meta in ALGORITHMS.items():
        key = str(meta["key"])
        if key == "mlq":
            results.append(run_algorithm(name, processes, quantum=quantum, queue_configs=mlq_configs))
        elif key == "mlfq":
            results.append(run_algorithm(name, processes, quantum=quantum, queue_configs=mlfq_configs))
        else:
            results.append(run_algorithm(name, processes, quantum=quantum))
    return results


@dataclass
class ProcessSnapshot:
    """Live per-process execution state at a specific simulation clock tick."""

    pid: str
    arrival_time: int
    burst_time: int
    priority: int
    remaining_time: int
    status: str
    completion_time: Optional[int]
    turnaround_time: Optional[int]
    waiting_time: Optional[int]
    response_time: Optional[int]


@dataclass
class SimulationSnapshot:
    """Complete CPU and Gantt state at clock time `t`."""

    current_time: int
    total_time: int
    cpu_status: str
    ready_pids: List[str]
    completed_pids: List[str]
    partial_gantt: List[GanttBlock]
    process_snapshots: List[ProcessSnapshot]
    is_finished: bool


def get_snapshot_at_time(result: SimulationResult, t: int) -> SimulationSnapshot:
    """Build a consistent live state snapshot at integer clock `t` from a SimulationResult."""
    total_time = result.gantt[-1].end if result.gantt else 0
    clamped_t = max(0, min(t, total_time))
    is_finished = clamped_t >= total_time and total_time > 0

    partial_gantt: List[GanttBlock] = []
    executed_by_pid: Dict[str, int] = {r.pid: 0 for r in result.results}
    active_block: Optional[GanttBlock] = None

    for block in result.gantt:
        if block.start < clamped_t:
            clipped_end = min(block.end, clamped_t)
            partial_gantt.append(
                GanttBlock(
                    pid=block.pid,
                    start=block.start,
                    end=clipped_end,
                    queue_level=block.queue_level,
                )
            )
            if block.pid != "IDLE":
                executed_by_pid[block.pid] = executed_by_pid.get(block.pid, 0) + (
                    clipped_end - block.start
                )

        if not is_finished and block.start <= clamped_t < block.end:
            active_block = block

    if is_finished:
        cpu_status = "Finished"
    elif active_block is None or active_block.pid == "IDLE":
        cpu_status = "IDLE"
    elif active_block.queue_level is not None:
        cpu_status = f"Running {active_block.pid} [Q{active_block.queue_level}]"
    else:
        cpu_status = f"Running {active_block.pid}"

    ready_pids: List[str] = []
    completed_pids: List[str] = []
    process_snapshots: List[ProcessSnapshot] = []

    for r in result.results:
        executed = executed_by_pid.get(r.pid, 0)
        remaining = max(0, r.burst_time - executed)
        first_start = r.arrival_time + r.response_time

        if clamped_t >= r.completion_time:
            status = "Completed"
            completed_pids.append(r.pid)
        elif active_block is not None and active_block.pid == r.pid:
            status = "Running"
        elif clamped_t < r.arrival_time:
            status = "Not Arrived"
        else:
            status = "Ready"
            ready_pids.append(r.pid)

        process_snapshots.append(
            ProcessSnapshot(
                pid=r.pid,
                arrival_time=r.arrival_time,
                burst_time=r.burst_time,
                priority=r.priority,
                remaining_time=remaining,
                status=status,
                completion_time=r.completion_time if status == "Completed" else None,
                turnaround_time=r.turnaround_time if status == "Completed" else None,
                waiting_time=r.waiting_time if status == "Completed" else None,
                response_time=r.response_time if clamped_t > first_start or status == "Running" else None,
            )
        )

    return SimulationSnapshot(
        current_time=clamped_t,
        total_time=total_time,
        cpu_status=cpu_status,
        ready_pids=ready_pids,
        completed_pids=completed_pids,
        partial_gantt=partial_gantt,
        process_snapshots=process_snapshots,
        is_finished=is_finished,
    )


def get_sample_processes() -> List[Process]:
    """
    Return a balanced sample dataset demonstrating arrival times, varied bursts,
    and priorities (useful for testing all 9 algorithms including idle-free & preemptive cases).
    """
    return [
        Process(pid="P1", arrival_time=0, burst_time=8, priority=3),
        Process(pid="P2", arrival_time=1, burst_time=4, priority=1),
        Process(pid="P3", arrival_time=2, burst_time=9, priority=2),
        Process(pid="P4", arrival_time=3, burst_time=5, priority=2),
        Process(pid="P5", arrival_time=5, burst_time=3, priority=4),
    ]
