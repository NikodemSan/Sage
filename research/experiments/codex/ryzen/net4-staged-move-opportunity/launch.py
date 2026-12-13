"""Run the two fixed-depth arms with cached compilation and six physical lanes."""

from contextlib import ExitStack
import subprocess
import sys

from screen import CPUS, ROOT


def phase(work):
    with ExitStack() as stack:
        children = []
        for label, lane, warm in work:
            task = f"{label}-{lane}" + ("-warm" if warm else "")
            log = stack.enter_context((ROOT / f"raw/{task}.log").open("wb"))
            command = [sys.executable, "-B", str(ROOT / "screen.py"), "worker", label, str(lane)]
            if warm:
                command.append("--warm")
            child = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
            children.append((task, child))
        print(f"Started {[task for task, _ in children]}", flush=True)
        outcomes = [(task, child.wait()) for task, child in children]
        print(outcomes, flush=True)
        if any(code != 0 for _, code in outcomes):
            raise SystemExit(1)


if __name__ == "__main__":
    phase([("pin", 0, True), ("probe", 1, True)])
    for label in ("pin", "probe"):
        phase([(label, lane, False) for lane in range(len(CPUS))])

