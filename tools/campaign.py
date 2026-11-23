#!/usr/bin/env python3
"""Run a campaign on humberto-work-01 (host side, standard library only).

    nohup python3 tools/campaign.py launch NAME --timed 6 --untimed 0 \
        --licenses gurobi.lic,gurobi-2.lic,gurobi-3.lic > results/logs/NAME.log 2>&1 &
    python3 tools/campaign.py progress            # every campaign: jobs done / planned
    python3 tools/campaign.py stop NAME           # stop it (finished jobs stay; a new launch resumes)

The campaign itself (results/campaigns/NAME/) is planned inside the image
(python -m opf campaign-plan or noise-plan). This supervisor starts one
long-lived worker container per slot through tools/run.sh and keeps it alive:

  timed slots      the two logical CPUs of one performance core each, in this
                   order: 0,1  2,3  4,5  6,7  8,9  10,11 (lscpu -e on work-01);
                   slot i holds license i // 2, so never more than two Gurobi
                   sessions per license (PO-D29, PO-D33)
  untimed slots    one efficiency core each: 12, 13, ..., 19 (PO-D31)

A worker that ends with an error is started again: at once without Gurobi,
after 8 minutes with Gurobi, because the WLS session of a dead process keeps
counting for about 5 to 7 minutes and the license must never go above its
baseline. For the same reason a launch with Gurobi workers waits until 8
minutes have passed since the previous campaign closed its sessions. Nobody has to watch it: when every worker has finished, the
supervisor gathers the records and writes 'campaign NAME finished'.
"""

import argparse
import datetime
import json
import os
import subprocess
import sys
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TIMED_CORES = ["0,1", "2,3", "4,5", "6,7", "8,9", "10,11"]
UNTIMED_CORES = [str(c) for c in range(12, 20)]
GUROBI_RESTART_DELAY = int(os.environ.get("OPF_GUROBI_RESTART_DELAY", "480"))
MAX_RESTARTS = 20


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def say(msg):
    print(f"{stamp()} [campaign] {msg}", flush=True)


def campaign_dir(name):
    return os.path.join(REPO, "results", "campaigns", name)


def progress_of(name):
    d = campaign_dir(name)
    with open(os.path.join(d, "plan.jsonl")) as fh:
        plan = [json.loads(l) for l in fh if l.strip()]
    done = {f[:-5] for f in os.listdir(os.path.join(d, "runs")) if f.endswith(".json")}
    measured = [j for j in plan if j["papel"] == "medida"]
    return (sum(j["job_id"] in done for j in measured), len(measured),
            sum(j["job_id"] in done for j in plan), len(plan))


class Worker:
    def __init__(self, name, cls, cores, license_file, camp, launch):
        self.name, self.cls, self.cores, self.license = name, cls, cores, license_file
        self.camp, self.launch = camp, launch
        self.proc, self.restarts, self.finished, self.not_before, self.last_exit = None, 0, False, 0.0, None

    def start(self):
        env = dict(os.environ, PINNED_CORES=self.cores, CONTAINER_NAME=f"opf-{self.camp}-{self.name}")
        cmd = [os.path.join(REPO, "tools", "run.sh"), "worker", "--campaign", f"results/campaigns/{self.camp}",
               "--name", self.name, "--class", self.cls, "--launch", self.launch]
        if self.license:
            env["IMAGE"] = "opera-formulations:gurobi"
            env["GUROBI_LICENSE"] = os.path.join(os.path.expanduser("~/.gurobi"), self.license)
            cmd.append("--gurobi")
        else:
            env["IMAGE"] = "opera-formulations:highs"
        if self.last_exit is not None:
            cmd += ["--last-exit", str(self.last_exit)]
        log = open(os.path.join(REPO, "results", "logs", f"{self.camp}-{self.name}.log"), "a")
        self.proc = subprocess.Popen(cmd, cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL)
        say(f"{self.name}: started on CPUs {self.cores}"
            + (f" with license {self.license}" if self.license else " without license"))


def launch(args):
    name = args.name
    d = campaign_dir(name)
    if not os.path.exists(os.path.join(d, "plan.jsonl")):
        say(f"FAIL no plan at {d}; plan it first (python -m opf campaign-plan or noise-plan)")
        return 1
    if os.path.exists(os.path.join(d, "STOP")):
        os.replace(os.path.join(d, "STOP"), os.path.join(d, f"STOP.used.{int(time.time())}"))
    os.makedirs(os.path.join(REPO, "results", "logs"), exist_ok=True)
    licenses = [x for x in (args.licenses or "").split(",") if x]
    for lic in licenses:
        if not os.access(os.path.join(os.path.expanduser("~/.gurobi"), lic), os.R_OK):
            say(f"FAIL license file ~/.gurobi/{lic} not readable")
            return 1
    if args.timed > len(TIMED_CORES) or args.untimed > len(UNTIMED_CORES):
        say(f"FAIL at most {len(TIMED_CORES)} timed and {len(UNTIMED_CORES)} untimed slots")
        return 1
    run_id = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    workers = []
    for i in range(args.timed):
        lic = licenses[i // 2] if i // 2 < len(licenses) else None
        workers.append(Worker(f"t{i}", "cronometrada", TIMED_CORES[i], lic, name, run_id))
    for i in range(args.untimed):
        workers.append(Worker(f"u{i}", "nao_cronometrada", UNTIMED_CORES[i], None, name, run_id))
    m_done, m_tot, a_done, a_tot = progress_of(name)
    say(f"campaign {name}: launch {run_id}; {len(workers)} worker(s); measured jobs done {m_done}/{m_tot}, "
        f"all jobs {a_done}/{a_tot}")
    stamp_file = os.path.join(REPO, "results", "campaigns", ".gurobi_sessions_closed")
    if any(w.license for w in workers) and os.path.exists(stamp_file):
        # Sessions of the previous campaign still count for a while after their
        # processes end; wait until they have expired before opening new ones.
        with open(stamp_file) as fh:
            closed = float(fh.read().strip() or 0)
        wait = closed + GUROBI_RESTART_DELAY - time.time()
        if wait > 0:
            say(f"waiting {wait:.0f} s for the Gurobi sessions of the previous campaign to expire")
            time.sleep(wait)
    for w in workers:
        w.start()
    last_report = time.time()
    while not all(w.finished for w in workers):
        time.sleep(5)
        stop = os.path.exists(os.path.join(d, "STOP"))
        for w in workers:
            if w.finished:
                continue
            if w.proc is None:
                if stop:
                    w.finished = True
                elif time.time() >= w.not_before:
                    w.start()
                continue
            code = w.proc.poll()
            if code is None:
                continue
            w.proc = None
            if code == 0 or stop:
                w.finished = True
                say(f"{w.name}: finished (exit code {code})")
            elif w.restarts >= MAX_RESTARTS:
                w.finished = True
                say(f"{w.name}: FAIL ended with code {code} {w.restarts} times; not started again")
            else:
                w.restarts += 1
                w.last_exit = code
                delay = GUROBI_RESTART_DELAY if w.license else 5
                w.not_before = time.time() + delay
                say(f"{w.name}: ended with code {code}" + (" (memory limit)" if code == 137 else "")
                    + f"; starting again in {delay} s (restart {w.restarts})")
        if time.time() - last_report > 600:
            m_done, m_tot, a_done, a_tot = progress_of(name)
            say(f"progress: measured {m_done}/{m_tot}, all jobs {a_done}/{a_tot}")
            last_report = time.time()
    if any(w.license for w in workers):
        with open(stamp_file, "w") as fh:
            fh.write(f"{time.time():.0f}\n")
    subprocess.run([os.path.join(REPO, "tools", "run.sh"), "campaign-collect", "--campaign",
                    f"results/campaigns/{name}"], cwd=REPO, env=dict(os.environ, IMAGE="opera-formulations:highs"))
    m_done, m_tot, a_done, a_tot = progress_of(name)
    say(f"campaign {name} {'stopped' if os.path.exists(os.path.join(d, 'STOP')) else 'finished'}: "
        f"measured {m_done}/{m_tot}, all jobs {a_done}/{a_tot}")
    return 0


def progress(_args):
    root = os.path.join(REPO, "results", "campaigns")
    names = sorted(n for n in os.listdir(root) if not n.startswith(".")) if os.path.isdir(root) else []
    if not names:
        print("no campaign yet")
    for n in names:
        try:
            m_done, m_tot, a_done, a_tot = progress_of(n)
            print(f"{n}: measured {m_done}/{m_tot}, all jobs {a_done}/{a_tot}")
        except (OSError, ValueError):
            print(f"{n}: (no plan)")
    return 0


def stop(args):
    d = campaign_dir(args.name)
    with open(os.path.join(d, "STOP"), "w") as fh:
        fh.write(stamp() + "\n")
    out = subprocess.run(["docker", "ps", "-q", "--filter", f"name=opf-{args.name}-"], capture_output=True, text=True)
    ids = out.stdout.split()
    if ids:
        subprocess.run(["docker", "stop", "-t", "30"] + ids, capture_output=True)
    say(f"campaign {args.name}: stop requested, {len(ids)} container(s) stopped; finished jobs are kept, "
        f"a new launch resumes the rest")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("launch")
    p.add_argument("name")
    p.add_argument("--timed", type=int, default=6)
    p.add_argument("--untimed", type=int, default=0)
    p.add_argument("--licenses", default="gurobi.lic,gurobi-2.lic,gurobi-3.lic")
    sub.add_parser("progress")
    p = sub.add_parser("stop")
    p.add_argument("name")
    args = ap.parse_args()
    return {"launch": launch, "progress": progress, "stop": stop}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
