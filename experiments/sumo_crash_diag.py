"""Diagnostic wrapper for SUMO crashes (not a study runner). Runs experiments/run_sumo.py unchanged, but adds SUMO's
own logging to the command line so a crash leaves SUMO's last messages:
  --error-log <diag>.err  --message-log <diag>.msg  --log <diag>.log
Optional extra SUMO options (a candidate fix) come from the environment variable SUMO_EXTRA, e.g.
  SUMO_EXTRA="--ignore-route-errors true"     SUMO_GDB=1 runs SUMO under gdb and prints a backtrace on a crash
usage: [SUMO_EXTRA=...] python experiments/sumo_crash_diag.py DIAG_PREFIX <run_sumo.py arguments>"""
import os, shlex, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
import experiments.run_sumo as rs

prefix = os.path.abspath(sys.argv[1]); del sys.argv[1]
_orig = rs.sumo_cmd


def sumo_cmd(cfg):
    cmd = _orig(cfg)
    if "-W" in cmd:                           # the study runs silence SUMO's warnings; keep them here
        i = cmd.index("-W"); del cmd[i:i + 2]
    cmd += ["--error-log", prefix + ".err", "--message-log", prefix + ".msg", "--log", prefix + ".log"]
    cmd += shlex.split(os.environ.get("SUMO_EXTRA", ""))
    if os.environ.get("SUMO_GDB"):            # print SUMO's backtrace to stderr if it crashes
        cmd = ["gdb", "-batch", "-ex", "run", "-ex", "bt 25", "--args"] + cmd
    return cmd


rs.sumo_cmd = sumo_cmd
if __name__ == "__main__":
    rs.main()
