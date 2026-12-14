# CPU Scheduling Simulator(OS)

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![GUI](https://img.shields.io/badge/GUI-CustomTkinter-10B981)
![Tests](https://img.shields.io/badge/Tests-16%20Passed-22C55E)

A modern desktop **CPU Scheduling Simulator(OS)** built in Python with **CustomTkinter** for simulating, visualizing, and comparing Operating System CPU scheduling algorithms in real time.

---

## Screenshots

### Main Simulator & Gantt Chart (SRTF)
![Main Simulator](assets/main-simulator.png)

### Live Step-by-Step Simulation & Configurable Multilevel Queue (MLQ)
![MLQ Live Simulation](assets/mlq-live-simulation.png)

### Side-by-Side Algorithm Comparison & Bar Chart
![Compare All Algorithms](assets/compare-all.png)

---

## Features

- **9 CPU Scheduling Algorithms & Modes**:
  - **FCFS** (First-Come, First-Served)
  - **SJF** (Shortest-Job-First, Non-Preemptive)
  - **SRTF** (Shortest Remaining Time First — Preemptive SJF)
  - **Priority (Non-Preemptive)**
  - **Priority (Preemptive)**
  - **Round Robin (RR)**
  - **Priority with Round Robin**
  - **Multilevel Queue (MLQ)** *(customizable algorithm per queue)*
  - **Multilevel Feedback Queue (MLFQ)** *(customizable algorithm & quantum per queue)*
- **Live Animated & Step-by-Step Simulation**:
  - **Simulate / Pause**: Watch execution tick by tick with adjustable speed (`0.5x`, `1x`, `2x`, `4x`).
  - **Step / Instant / Reset**: Advance one time unit at a time, jump straight to the final result, or reset to `t = 0`.
  - **Live CPU State Bar**: Tracks the current clock (`t`), active process (or `IDLE`), and Ready Queue in real time.
- **Configurable Multilevel Queues (MLQ & MLFQ)**:
  - Choose any scheduling algorithm (`Round Robin`, `FCFS`, `SJF`, `SRTF`, `Priority (NP)`, `Priority (P)`) and custom time quantum independently for `Q0`, `Q1`, and `Q2`.
- **Interactive Process Table & Validation**:
  - Add, edit, delete, clear, or load sample processes; click any row to edit or click empty space / press `Esc` to return to add mode.
  - Validates against empty/duplicate PIDs, reserved PID `IDLE`, negative arrival/priority values, burst time $\le 0$, and quantum $\le 0$.
- **Side-by-Side Comparison (`Compare All Algorithms`)**:
  - Evaluates all 9 algorithms on the same dataset, highlights the best Average Waiting Time, compares `Avg WT`, `Avg TAT`, `Avg RT`, `Max WT`, and `Context Switches`, and plots a grouped bar chart.

---

## Project Structure

```text
CPU_Scheduling_Simulator/
├── assets/
│   ├── main-simulator.png           # Main simulator screenshot
│   ├── mlq-live-simulation.png      # Live MLQ simulation screenshot
│   └── compare-all.png              # Side-by-side comparison screenshot
├── main.py                          # Application entry point
├── gui.py                           # CustomTkinter desktop GUI & comparison modal
├── algorithms.py                    # Core scheduling engine, snapshots & validation
├── test_algorithms.py               # Automated pytest unit tests
├── requirements.txt                 # Python dependencies
├── .gitignore                       # Git ignore rules
└── README.md                        # Project documentation
```

---

## Required Libraries & Prerequisites

- **Python 3.10+** (tested on Python 3.13)
- **Tkinter** (included by default with Python on Windows and macOS; on Ubuntu/Debian Linux install via `sudo apt install python3-tk`)
- **CustomTkinter** (`customtkinter>=5.2.0`) — listed in `requirements.txt`
- **Pytest** *(optional, only needed to run automated tests)*

---

## Getting Started (Download, Install & Run)

### 1. Clone the Repository

```bash
git clone https://github.com/MohammeeeeeedKhaled/CPU_Scheduling_Simulator.git
cd CPU_Scheduling_Simulator
```

*(Or click **Code -> Download ZIP** on GitHub, extract the folder, and open a terminal inside it.)*

### 2. Create & Activate a Virtual Environment *(Recommended)*

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Windows (CMD):**
```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

*(Or install directly with `pip install customtkinter`.)*

### 4. Run the Application

```bash
python main.py
```

*(You can also run `python gui.py` directly.)*

---

## Running Automated Tests

To verify all scheduling algorithms, live simulation snapshots, custom MLQ/MLFQ configurations, CPU idle handling, and input validation:

```bash
pip install pytest
pytest -v test_algorithms.py
```

---

## Quick Usage Guide

1. Launch the app (`python main.py`) — sample processes are pre-loaded automatically.
2. Pick a scheduling algorithm from the **Algorithm** dropdown. **Time Quantum**, **Priority**, and **Queue Config (`Q0 / Q1 / Q2`)** controls appear automatically when applicable.
3. Manage processes on the left panel:
   - Enter `Process ID`, `Arrival Time` ($\ge 0$), `Burst Time` ($> 0$), and `Priority` ($\ge 0$, where `0` = highest priority), then click **Add Process**.
   - Click any table row to edit it with **Update Selected** or remove it with **Delete Selected**; click empty space below rows (or press `Esc`) to switch back to adding a new process.
   - Click **Load Sample Data** at any time to restore the default dataset.
4. Control execution with **Simulate** (animated), **Step** (`+1` tick), **Instant** (immediate result), or **Reset** (`t = 0`).
5. Click **Compare All Algorithms** to compare all 9 algorithms side by side on your current dataset.

---

## Implemented Algorithms & Metrics

### Scheduling Algorithms

1. **FCFS (First-Come, First-Served)** *(Non-Preemptive)* — Executes processes strictly in arrival order.
2. **SJF (Shortest-Job-First)** *(Non-Preemptive)* — Selects the arrived process with the smallest burst time.
3. **SRTF (Shortest Remaining Time First)** *(Preemptive SJF)* — Preempts whenever a newly arriving process has a shorter remaining burst time.
4. **Priority (Non-Preemptive)** — Selects the arrived process with the highest priority (smallest integer = highest priority).
5. **Priority (Preemptive)** — Immediately preempts if a higher-priority process arrives.
6. **Round Robin (RR)** *(Preemptive)* — Time-shares the CPU using a fixed Time Quantum ($q$) in a FIFO ready queue.
7. **Priority with Round Robin** *(Preemptive)* — Runs the highest-priority ready queue; processes with equal priority share CPU via Round Robin ($q$).
8. **Multilevel Queue (MLQ)** *(Configurable Per-Queue)* — Partitions processes into `Q0` (`Priority 0–1`), `Q1` (`Priority 2–3`), and `Q2` (`Priority >= 4`) with strict priority `Q0 > Q1 > Q2` and an independently selectable algorithm for each queue.
9. **Multilevel Feedback Queue (MLFQ)** *(Configurable Per-Queue)* — Enters new processes in `Q0` and demotes unfinished processes to `Q1` then `Q2` on Round Robin quantum expiry, with customizable algorithm and quantum per queue.

### Metrics Calculated

| Metric | Formula / Meaning |
| --- | --- |
| **Completion Time (CT)** | Timestamp when the process finishes execution |
| **Turnaround Time (TAT)** | $\text{CT} - \text{Arrival Time}$ |
| **Waiting Time (WT)** | $\text{TAT} - \text{Burst Time}$ |
| **Response Time (RT)** | $\text{First Start Time} - \text{Arrival Time}$ |
| **Max WT** | Maximum waiting time across all processes (fairness indicator) |
| **Context Switches** | Number of CPU transitions between different processes |
| **CPU Utilization** | $(\sum \text{Burst Time} / \text{Total Elapsed Time}) \times 100\%$ |
