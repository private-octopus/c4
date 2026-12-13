# Extract data from a set of qlog files.
#
# The tests of C4 generate a large number of qlog files, one for each connection.
# For each simulation spec, compute statistics on the qlogs of each run and write
# them in <stats_dir>/q_<spec>.csv, one line per run:
#  rep, time, ave_rtt, std_rtt, load, nb_sent, nb_lost, loss_rate, test
#
# test_loop.py calls spec_qlog_stats() after the runs of each spec, before it
# deletes most of the qlogs. Run this script on its own only to recompute the
# statistics of a run made with "test_loop.py --keep-qlogs all":
#
#   py scripts/qlogstats.py <run_dir> [--qlog-dir <dir>] [--out <dir>] [--specs <dir>]
#
# By default, it reads <run_dir>/cclog and writes <run_dir>/stats, for the specs
# listed in <run_dir>/stats/specs.txt. Specs whose qlogs were pruned are skipped.

import sys
import os
import argparse
import time
import concurrent.futures
import traceback

# The qlog parser comes from the qlogtools submodule, at the version pinned by this repository.
C4_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(C4_DIR, "qlogtools", "src"))
from qlogtools import qlogparse

SPEC_LIST_FILE = "specs.txt"
QLOG_NAME_LENGTH = 16 + len(".server.qlog")

class spec_data:
    def __init__(self, spec_file):
        self.spec_name = os.path.basename(spec_file)
        if self.spec_name.endswith(".txt"):
            self.spec_name = self.spec_name[:-4]
        self.spec_file = spec_file
        self.nb_connections = 0
        self.icid = ""
        self.data_rate_in_gbps = 0.0
        self.has_media = False
        self.qperf_log = ""

    def load_spec(self):
        for line in open(self.spec_file, "r"):
            line = line.strip()
            if len(line) == 0 or line[0] == '#':
                continue
            parts = line.split(":")
            if len(parts) < 2:
                continue
            head = parts[0].strip()
            text = parts[1].strip()

            if head == "nb_connections":
                self.nb_connections = int(text)
            elif head == "data_rate_in_gbps":
                self.data_rate_in_gbps = float(text)
            elif head == "icid":
                self.icid = text
            elif head == "qperf_log":
                self.qperf_log = text
            elif head == "media_stats_start" or \
                head == "media_latency_average" or \
                head == "media_latency_max" or \
                head == "media_excluded":
                self.has_media = True

    # (rep, connection index) of a qlog file of this spec, or None.
    # The file name is the icid, then 4 hex digits, the rep and the connection index.
    def qlog_rep(self, file_name):
        rep = None
        if len(file_name) == QLOG_NAME_LENGTH and file_name.startswith(self.icid) and \
            (file_name.endswith(".server.qlog") or file_name.endswith(".client.qlog")):
            try:
                rep = (int(file_name[12:14], 16), int(file_name[14:16], 16))
            except ValueError:
                rep = None
        return rep

    # Rep number of a media log of this spec, or None: rep 0 is <qperf_log>,
    # rep N is <qperf_log without .csv>_N.csv
    def media_rep(self, file_name):
        rep = None
        if len(self.qperf_log) > 0:
            base = self.qperf_log[:-4] if self.qperf_log.endswith(".csv") else self.qperf_log
            if file_name == self.qperf_log:
                rep = 0
            elif file_name.startswith(base + "_") and file_name.endswith(".csv"):
                n = file_name[len(base) + 1:-4]
                if n.isdigit():
                    rep = int(n)
        return rep

def load_spec(sim_spec_dir, spec_name):
    spec = spec_data(os.path.join(sim_spec_dir, spec_name + ".txt"))
    spec.load_spec()
    return spec

# Compute the statistics of the runs of one spec from its server qlogs, connection 0
# for the main connection and 1 for the background connection, if any.
def spec_qlog_stats(spec, qlog_dir, stats_dir):
    qlogs = dict()
    bg_qlogs = dict()
    for f in os.listdir(qlog_dir):
        rc = spec.qlog_rep(f)
        if rc is not None and f.endswith(".server.qlog"):
            if rc[1] == 0:
                qlogs[rc[0]] = os.path.join(qlog_dir, f)
            elif rc[1] == 1:
                bg_qlogs[rc[0]] = os.path.join(qlog_dir, f)
    data_rate = int(spec.data_rate_in_gbps * 1000000000)
    output_file = os.path.join(stats_dir, "q_" + spec.spec_name + ".csv")
    with open(output_file, "wt") as F:
        F.write("rep,time,ave_rtt,std_rtt,load,nb_sent,nb_lost,loss_rate,test\n")
        cst = qlogparse.connection_stats()
        bg_cst = qlogparse.connection_stats()
        for rep in sorted(qlogs):
            cst.load_qlog(qlogs[rep])
            send_rate = cst.send_rate
            if rep in bg_qlogs:
                # A background connection competed for bandwidth during part
                # of this run. Restrict the send rate used for "load" to the
                # window where both connections were active, since the
                # solo portions (before/after the background connection)
                # aren't representative of competition. RTT stats are left
                # over the full connection duration.
                bg_cst.load_qlog(bg_qlogs[rep])
                overlap_rate = cst.overlap_send_rate(bg_cst.start, bg_cst.end)
                if overlap_rate is not None:
                    send_rate = overlap_rate
            load = send_rate / data_rate if data_rate > 0 else 0
            F.write(str(rep) + "," +  str(cst.duration) +
                    "," + str(cst.avg_rtt) +
                    "," + str(cst.std_rtt) +
                    "," + str(load) +
                    "," + str(cst.nb_sent) +
                    "," + str(cst.nb_lost) +
                    "," + str(cst.loss_rate) + "," + spec.spec_name + "\n")
    return len(qlogs)

# The list of specs of a run, kept by test_loop.py in <stats_dir>/specs.txt:
# one line per spec, "<spec name>,<qlogs kept>", where "qlogs kept" is all, worst-median or none.
def read_spec_list(stats_dir):
    spec_list = dict()
    path = os.path.join(stats_dir, SPEC_LIST_FILE)
    if os.path.isfile(path):
        for line in open(path, "r"):
            parts = line.strip().split(",")
            if len(parts) == 2 and len(parts[0]) > 0:
                spec_list[parts[0]] = parts[1]
    return spec_list

def write_spec_list(stats_dir, spec_list):
    with open(os.path.join(stats_dir, SPEC_LIST_FILE), "wt") as F:
        for spec_name in sorted(spec_list):
            F.write(spec_name + "," + spec_list[spec_name] + "\n")

def spec_stats_job(sim_spec_dir, spec_name, qlog_dir, stats_dir):
    spec = load_spec(sim_spec_dir, spec_name)
    return spec_qlog_stats(spec, qlog_dir, stats_dir)

# Main program
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compute per-run statistics from the qlogs of C4 simulations.")
    parser.add_argument("run_dir", help="run directory, as used by test_loop.py")
    parser.add_argument("--qlog-dir", help="qlog directory (default: <run_dir>/cclog)")
    parser.add_argument("--out", help="output directory (default: <run_dir>/stats)")
    parser.add_argument("--specs", default=os.path.join(C4_DIR, "sim_specs"), help="simulation specs directory")
    args = parser.parse_args()
    qlog_dir = args.qlog_dir if args.qlog_dir else os.path.join(args.run_dir, "cclog")
    out_dir = args.out if args.out else os.path.join(args.run_dir, "stats")
    os.makedirs(out_dir, exist_ok=True)

    spec_list = read_spec_list(out_dir)
    if len(spec_list) == 0:
        print("No spec list in " + os.path.join(out_dir, SPEC_LIST_FILE))
        exit(-1)
    spec_names = []
    for spec_name in sorted(spec_list):
        if spec_list[spec_name] == "all":
            spec_names.append(spec_name)
        else:
            print("Skipping " + spec_name + ": qlogs kept: " + spec_list[spec_name])
    time_start = time.time()
    ret = 0
    with concurrent.futures.ProcessPoolExecutor(max_workers = min(max(len(spec_names), 1), 16)) as executor:
        future_to_spec = {executor.submit(spec_stats_job, args.specs, n, qlog_dir, out_dir):n for n in spec_names }
        for future in concurrent.futures.as_completed(future_to_spec):
            spec_name = future_to_spec[future]
            try:
                nb_runs = future.result()
                print("Statistics for %s: %d runs" % (spec_name, nb_runs))
            except Exception as exc:
                traceback.print_exc()
                print("Statistics for %s generated an exception: %s" % (spec_name, exc))
                ret = -1
    print("Complete in " + str(time.time() - time_start))
    exit(ret)
