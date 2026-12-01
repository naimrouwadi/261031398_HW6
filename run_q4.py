"""Run the four independent MECH 559 HW6 sensitivity cases concurrently."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
import csv
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile


BASE = Path(__file__).resolve().parent
CASES = ("beta", "gamma", "inner", "solver")


def subproblem_spans(log_path):
    """Read the start and finish times for each subproblem at every sweep."""
    entries = re.compile(
        r"^(\S+ \S+) Coordination iteration # (\d+): (running|completed) subproblem (\d+)$"
    )
    spans = {i: {} for i in range(1, 5)}
    starts = {}
    for line in log_path.read_text(encoding="utf-8").splitlines():
        match = entries.match(line.strip())
        if match:
            timestamp, iteration, event, subproblem = match.groups()
            instant = datetime.fromisoformat(timestamp.replace(",", "."))
            key = (iteration, subproblem)
            if event == "running":
                starts[key] = instant
            else:
                spans[int(subproblem)][int(iteration) + 1] = (starts.pop(key), instant)
    return spans


def subproblem_seconds(spans):
    """Sum elapsed seconds across all sweeps of each subproblem."""
    return {
        f"sp{sp}": round(sum((end - start).total_seconds() for start, end in sweeps.values()), 3)
        for sp, sweeps in spans.items()
    }


def write_sp2_timing(path, spans):
    """Save the per-sweep propulsion timestamps for the current trial."""
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["sweep", "start_local", "end_local", "elapsed_seconds"])
        for sweep, (start, end) in sorted(spans.items()):
            writer.writerow([sweep, start.isoformat(timespec="milliseconds"),
                             end.isoformat(timespec="milliseconds"), f"{(end - start).total_seconds():.3f}"])


def case_config(case):
    import yaml

    with (BASE / "sbj/SBJ_b.yaml").open(encoding="utf-8") as stream:
        config = yaml.safe_load(stream)
    subproblems = config["subproblem"]
    if case == "beta":
        config["coord"]["c1"]["beta"] = 1.3
    elif case == "gamma":
        config["coord"]["c1"]["gamma"] = 0.9
    elif case == "inner":
        for index in (1, 3, 4):
            subproblems[f"sp{index}"]["scipy"]["options"]["maxiter"] //= 2
        subproblems["sp2"]["budget"] //= 2
    elif case == "solver":
        subproblems["sp2"]["solver"] = "scipy"
        subproblems["sp2"]["scipy"] = deepcopy(subproblems["sp3"]["scipy"])
    else:
        raise ValueError(f"Unknown case: {case}")
    return config


def run_case(case):
    import yaml

    if version("DMDO") != "2612.1":
        raise RuntimeError("Select the environment in sbj/environment.yml with DMDO 2612.1.")
    sys.path.insert(0, str(BASE / "sbj"))
    from sbj_problem import CALLS, SBJ_aircraft_analysis, copies, design, mda_check, reset_calls, run_sbj

    config = case_config(case)
    destination = BASE / "results/q4" / case
    destination.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix=f"hw6-q4-{case}-", dir=os.environ.get("HW6_SCRATCH_ROOT")))
    started = datetime.now(timezone.utc).isoformat()
    (destination / "run_location.txt").write_text(str(scratch), encoding="utf-8")
    # Some lower-level solvers also write files relative to the current directory.
    os.chdir(scratch)
    model = scratch / "case.yaml"
    model.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    print(f"{case}: starting in {scratch}", flush=True)
    reset_calls()
    start_clock = perf_counter()
    session, result = run_sbj(str(model), str(scratch))
    elapsed_seconds = perf_counter() - start_clock
    call_counts = dict(CALLS)
    history = Path(result.post_dir) / "Coordination_history.out"
    spans = subproblem_spans(history.with_name("DMDO.log"))
    copy_values = copies(session)
    final_design = design(session)
    sp1 = {k: v for k, owner, v in copy_values if owner == 1}
    wt, rng = SBJ_aircraft_analysis([sp1[k] for k in ("SFC", "We", "LD", "Ws", "Wf")])
    physical = {key: float(value) for key, value in mda_check(final_design).items()}
    physical["g_range"] = 1.0 - physical["range"] / 2000.0
    summary = {
        "case": case,
        "started_utc": started,
        "elapsed_seconds": elapsed_seconds,
        "python_version": platform.python_version(),
        "platform": platform.system(),
        "versions": {p: version(p) for p in ("DMDO", "OMADS", "numpy", "scipy", "torch", "samplerslib")},
        "default_yaml_sha256": hashlib.sha256((BASE / "sbj/SBJ_b.yaml").read_bytes()).hexdigest(),
        "yaml_sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
        "result": {"iterations": int(result.iterations), "stop_reason": str(result.stop_reason),
                   "objective": float(result.objective), "max_inconsistency": float(result.max_inconsistency)},
        "sp1": {"Wt": float(wt), "range": float(rng), "g_range": 1.0 - float(rng) / 2000.0},
        "mda": physical,
        "calls_during_optimization": call_counts,
        "subproblem_seconds": subproblem_seconds(spans),
        "design": final_design,
        "copies": copy_values,
    }
    shutil.copyfile(history, destination / history.name)
    shutil.copyfile(model, destination / "case.yaml")
    write_sp2_timing(destination / "sp2_durations.csv", spans[2])
    staged = destination / "summary.tmp"
    staged.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    staged.replace(destination / "summary.json")
    (destination / "run_location.txt").unlink(missing_ok=True)
    print(f"{case}: {result.stop_reason}, {result.iterations} sweeps, {elapsed_seconds:.2f} seconds", flush=True)


def run_all():
    """Execute independent jobs in separate interpreters with one numerical thread per job."""
    env = os.environ.copy()
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[key] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    def launch(case):
        subprocess.run([sys.executable, str(Path(__file__).resolve()), case], env=env, check=True)
    with ThreadPoolExecutor(max_workers=len(CASES)) as executor:
        list(executor.map(launch, CASES))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run_all()
    else:
        run_case(sys.argv[1])
