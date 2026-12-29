# Script for testing the C4/C4R code.
#
# Run the simulation specs that match one or more patterns, each up to 100 times
# (20 for satellite specs), and collect the results in a run directory:
#
#   py scripts/test_loop.py [--run-dir <dir>] [--specs <dir>] [--reps <n>] [--clean]
#       [--keep-qlogs worst-median|all|none] [--exe <pico_sim>]
#       <pattern> [<pattern> ...] [-- <pico_sim options>]
#
# For example, to fill the c4, bbr and cubic columns of a report:
#
#   py scripts/test_loop.py --run-dir tmp/runs/base --exe <pico_sim> "c4_*" "bbr_*" "cubic_*" -- -S <picoquic dir>
#
# A pattern is a spec name, or a prefix ending with '*'. The simulator runs in
# <run_dir>. For each spec, the script writes:
# - <run_dir>/stats/<spec>.csv, the result of each run;
# - <run_dir>/stats/q_<spec>.csv, the qlog statistics of each run (see qlogstats.py);
# - <run_dir>/stats/m_<spec>.csv, for media specs, the estimated media quality of each run (see mediastats.py).
# It then keeps the qlogs (in <run_dir>/cclog) and the media logs (in <run_dir>/media)
# of a few runs only: by default, the worst run, the median run, and up to 5 failed
# runs, listed in <run_dir>/stats/kept_runs.csv. The specs of the run, and whether
# their qlogs were pruned, are listed in <run_dir>/stats/specs.txt.

import os
import sys
import argparse
import subprocess
import concurrent.futures
import time
import shutil
from pathlib import Path

import mediastats
import qlogstats

C4_DIR = Path(__file__).resolve().parent.parent
KEPT_RUNS_FILE = "kept_runs.csv"
MAX_FAILED_KEPT = 5

class run_config:
    def __init__(self, args, exe_options):
        self.sim_path = os.path.abspath(args.specs)
        self.exe_path = os.path.abspath(args.exe)
        self.exe_options = exe_options
        self.run_dir = os.path.abspath(args.run_dir)
        self.qlog_dir = os.path.join(self.run_dir, "cclog")
        self.stats_dir = os.path.join(self.run_dir, "stats")
        self.media_dir = os.path.join(self.run_dir, "media")
        self.reps = args.reps
        self.keep_qlogs = args.keep_qlogs

# Delete the qlogs and media logs of a spec, except those of the runs in keep_reps.
# Kept media logs move to the media directory. With keep_reps None, keep them all.
def prune_spec_files(spec, cfg, keep_reps):
    for f in os.listdir(cfg.qlog_dir):
        rc = spec.qlog_rep(f)
        if rc is not None and keep_reps is not None and not rc[0] in keep_reps:
            os.remove(os.path.join(cfg.qlog_dir, f))
    for d in (cfg.run_dir, cfg.media_dir):
        for f in os.listdir(d):
            rep = spec.media_rep(f)
            path = os.path.join(d, f)
            if rep is None or not os.path.isfile(path):
                continue
            if keep_reps is not None and not rep in keep_reps:
                os.remove(path)
            elif d == cfg.run_dir:
                shutil.move(path, os.path.join(cfg.media_dir, f))

# Delete all the files left by an earlier run of the same spec.
def clear_spec_files(spec, cfg):
    prune_spec_files(spec, cfg, set())

# Choose the runs to keep: the worst and the median by the key metric (max_latency
# for media specs, completion time otherwise), and the first failed runs.
def select_kept_runs(spec, results):
    kept = []
    metric = "max_latency" if spec.has_media else "time"
    ranked = sorted(results, key=lambda r: (r[metric], r["rep"]))
    if len(ranked) > 0:
        worst = ranked[-1]
        median = ranked[(len(ranked) - 1) // 2]
        kept.append((worst["rep"], "worst", metric, worst[metric]))
        if median["rep"] != worst["rep"]:
            kept.append((median["rep"], "median", metric, median[metric]))
    nb_failed = 0
    for r in results:
        if r["result"] == "Fail" and nb_failed < MAX_FAILED_KEPT:
            nb_failed += 1
            if not r["rep"] in [k[0] for k in kept]:
                kept.append((r["rep"], "fail", metric, r[metric]))
    return kept

def run_one_test(t_name, cfg, bucket_id):
    ret = 0
    kept_rows = []
    test_path = os.path.join(cfg.sim_path, t_name)
    spec = qlogstats.spec_data(test_path)
    stats_path = os.path.join(cfg.stats_dir, spec.spec_name + ".csv")
    if not os.path.isfile(test_path):
        print (str(bucket_id) + ": " + test_path + " is not a file!")
        ret = -1
    else:
        spec.load_spec()
        clear_spec_files(spec, cfg)
        range_max = cfg.reps
        if range_max == 0:
            range_max = 20 if t_name.endswith(("_satellite.txt", "_satellite_loss.txt")) else 100
        cmd = [cfg.exe_path, "-N", str(range_max)] + cfg.exe_options + [test_path]
        results = []
        try:
            res = subprocess.run(cmd, cwd=cfg.run_dir, capture_output=True, text=True).stdout
            with open(stats_path, "wt") as stats:
                stats.write("result,rep,time,av_latency,max_latency,test\n")
                for l in res.split('\n'):
                    if l.startswith("Success,") or l.startswith("Fail,"):
                        stats.write(l + '\n')
                        p = [x.strip() for x in l.split(",")]
                        results.append({"result": p[0], "rep": int(p[1]), "time": int(p[2]),
                            "av_latency": int(p[3]), "max_latency": int(p[4])})
                    if l.startswith("Fail,"):
                        print(l)
            qlogstats.spec_qlog_stats(spec, cfg.qlog_dir, cfg.stats_dir)
            mediastats.spec_media_stats(spec, cfg.run_dir, cfg.stats_dir)
            if cfg.keep_qlogs == "all":
                prune_spec_files(spec, cfg, None)
            else:
                kept = select_kept_runs(spec, results) if cfg.keep_qlogs == "worst-median" else []
                prune_spec_files(spec, cfg, set(k[0] for k in kept))
                for k in kept:
                    kept_rows.append(spec.spec_name + "," + str(k[0]) + "," + k[1] + "," + k[2] + "," + str(k[3]))
        except Exception as exc:
             print('Spec ' + t_name + ' generated an exception: %s' % (exc))
             ret = -1
    return (ret, spec.spec_name, kept_rows)

def run_one_list(tb):
    outcomes = []
    for t_name in tb.test_list:
        outcomes.append(run_one_test(t_name, tb.cfg, tb.id))
    return outcomes

class test_bucket:
    def __init__(self, bucket_id, test_list, cfg):
        self.id = bucket_id
        self.test_list = test_list
        self.cfg = cfg

# Replace the rows of the specs just run in kept_runs.csv, keep the others.
def update_kept_runs(stats_dir, spec_names, new_rows):
    path = os.path.join(stats_dir, KEPT_RUNS_FILE)
    rows = []
    if os.path.isfile(path):
        for line in open(path, "r").read().splitlines()[1:]:
            if len(line) > 0 and not line.split(",")[0] in spec_names:
                rows.append(line)
    rows += new_rows
    with open(path, "wt") as F:
        F.write("spec,rep,reason,metric,value\n")
        for line in sorted(rows):
            F.write(line + "\n")

def list_tests(patterns, sim_path):
    test_list = []
    spec_files = sorted(f for f in os.listdir(sim_path) if f.endswith(".txt"))
    for pattern in patterns:
        pattern = pattern.strip()
        if pattern.endswith("*"):
            prefix = os.path.basename(pattern)[:-1]
            matches = [f for f in spec_files if f.startswith(prefix)]
        else:
            name = pattern if pattern.endswith(".txt") else pattern + ".txt"
            matches = [name]
        for t_name in matches:
            if not t_name in test_list:
                test_list.append(t_name)
    return test_list

# Main loop

def main():
    argv = sys.argv[1:]
    exe_options = []
    if "--" in argv:
        exe_options = argv[argv.index("--") + 1:]
        argv = argv[:argv.index("--")]
    exe_name = "pico_sim.exe" if os.name == "nt" else "pico_sim"
    parser = argparse.ArgumentParser(description="Run the C4 simulation specs with pico_sim.",
        epilog="Options after '--' are passed to pico_sim, e.g. -- -S <picoquic dir>")
    parser.add_argument("--run-dir", default=str(C4_DIR / "tmp" / "run"), help="directory for the qlogs (cclog), media logs (media) and results (stats)")
    parser.add_argument("--specs", default=str(C4_DIR / "sim_specs"), help="simulation specs directory")
    parser.add_argument("--exe", default=os.path.join(".", exe_name), help="path to pico_sim")
    parser.add_argument("--reps", type=int, default=0, help="runs per spec (default: 100, 20 for satellite specs)")
    parser.add_argument("--keep-qlogs", choices=["worst-median", "all", "none"], default="worst-median",
        help="qlogs and media logs to keep after computing the statistics (default: worst-median)")
    parser.add_argument("--clean", action="store_true", help="delete all the files of earlier runs in the run directory")
    parser.add_argument("patterns", nargs="+", help="spec names, or prefixes ending with '*'")
    args = parser.parse_args(argv)

    cfg = run_config(args, exe_options)
    print("Executable: " + cfg.exe_path)
    print("Run dir: " + cfg.run_dir)
    if args.clean:
        for d in (cfg.qlog_dir, cfg.stats_dir, cfg.media_dir):
            if os.path.isdir(d):
                shutil.rmtree(d)
    for d in (cfg.qlog_dir, cfg.stats_dir, cfg.media_dir):
        os.makedirs(d, exist_ok=True)
    print("Sim path: ", cfg.sim_path)
    test_list = list_tests(args.patterns, cfg.sim_path)
    print("Found " + str(len(test_list)) + " tests.")

    # now that we have a list, consider breaking it in multiple "buckets"
    # that can be run in parallel. Each subprocess will execute a fraction
    # of the list, writing the results in a separate file. When all is
    # done, list the results of the tests
    nb_process = os.cpu_count()
    print("Aiming for " + str(nb_process) + " processes")
    process_left = nb_process

    bucket_list = []
    first_test = 0
    next_test = 1
    bucket_id = 0
    while first_test < len(test_list):
        if process_left == 1:
            next_test = len(test_list)
        else:
            step = int((len(test_list) - first_test + process_left - 1) / process_left);
            next_test = first_test + step;
            if next_test > len(test_list):
                next_test = len(test_list)
        bucket_list.append(test_bucket(bucket_id, test_list[first_test:next_test], cfg))
        first_test = next_test
        bucket_id += 1
        process_left -= 1
    print("Prepared " + str(len(bucket_list)) + " buckets.")
    start_time = time.time()
    ret = 0
    outcomes = []
    with concurrent.futures.ProcessPoolExecutor(max_workers = nb_process) as executor:
        future_to_bucket = {executor.submit(run_one_list, bucket):bucket for bucket in bucket_list }
        for future in concurrent.futures.as_completed(future_to_bucket):
            bucket = future_to_bucket[future]
            try:
                outcomes += future.result()
            except Exception as exc:
                print('Bucket ' + str(bucket.id) + ' generated an exception: %s' % (exc))
                ret = -1

    spec_list = qlogstats.read_spec_list(cfg.stats_dir)
    kept_rows = []
    spec_names = set()
    for spec_ret, spec_name, rows in outcomes:
        if spec_ret != 0:
            ret = -1
        else:
            spec_list[spec_name] = args.keep_qlogs
            spec_names.add(spec_name)
            kept_rows += rows
    qlogstats.write_spec_list(cfg.stats_dir, spec_list)
    update_kept_runs(cfg.stats_dir, spec_names, kept_rows)

    bucket_time = time.time()
    print("Complete in " + str(bucket_time - start_time))

    exit(ret)

if __name__ == '__main__':
    main()
