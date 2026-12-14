"""
Main entry point for the CPU Scheduling Simulator(OS) application.
"""

import os
import sys

# Ensure sibling modules resolve even if launched from outside the project directory.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gui import CPUSchedulerApp


def main() -> None:
    app = CPUSchedulerApp()
    app.mainloop()


if __name__ == "__main__":
    main()
