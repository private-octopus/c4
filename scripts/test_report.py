# Write a test report from the list of results.
#
# The statistics directory (<run_dir>/stats) has one CSV file per test case,
# written by test_loop.py, and one "q_" CSV per test case, written by qlogstats.py
# with the RTT, load and packet loss of each run. Media test cases also have one "m_"
# CSV, written by mediastats.py with the estimated media quality of each run.
# The test CSV has column for:
#  - result: Success or Fail
#  - rep: from 1 to N, the repeat number
#  - time: the execution time of the test
#  - av_latency: for "media" time of tests, the average frame latency.
#  - max_latency: for "media" time of tests, the max frame latency.
#  - test: the name of the test
#
# we could do graphs, or compute key statistics like media, top 95% and max for
# the time, av_latency and max_latency. We can do that with panda, e.g.:
#   q75 = df['Column2'].quantile(q=0.75)
#   qmax = df['Column2'].max()
#
# The name of the file is normally the name of the test. That name is
# composed the for: <alg_name> "_" <test_case> ".csv". 
#
# We should group the test by test cases, and possibly the test cases by related
# groups like "single connection", "wi-fi", "Compete", etc. We may see results
# for c4, bbr and cubic. We want to present them in a comparison table.
# Maybe write all that in markdown.
#

import math
import sys
import os
from pathlib import Path
import pandas as pd
import traceback

# Times, RTT and latencies are in microseconds in the stats files
US_TO_S = 1.0e-6
US_TO_MS = 1.0e-3

# dict of valid algorithms
algo_dict = {
    "c4":0,
    "bbr":1,
    "cubic":2 }

# groups of tests

test_groups = [
    [ "network events", ["alone", "alone_200", "alone_1_5M", "alone_512k", "low_and_up", "staircase", "up_long_rtt", "false_up", "drop_and_back", "blackhole", "short_long", "satellite", "satellite_loss"], "time", "Reaction to network events" ],
    [ "compete", [ "vs_bbr", "vs_c4", "vs_cubic", "after_c4", "before_c4", "vs_c4_lg", "vs_c4_lg2", "vs_bbr_lg", "vs_bbr_lg2", "vs_cubic_lg", "vs_cubic_lg2", "cubic_leaves"], "time", "Competition" ],
    [ "buffer bloat", [ "bbloat", "bbloat_c4", "bbloat_bbr", "bbloat_cubic" ], "time", "Buffer bloat" ],
    [ "wifi", [ "wifi_bad", "wifi_fade", "wifi_suspension", "wifi_bad_bbr", "wifi_bad_c4", "wifi_bad_cubic" ], "time", "Wi-Fi"],
    [ "ecn", [ "ecn", "ecn_c4", "ecn_cubic", "ecn_bbr", "ecn_c4_lg", "ecn_cubic_lg", "ecn_bbr_lg" ], "time", "ECN" ],
    [ "media", [ "media", "media10", "media_600fr", "media_short_long", "media_wb", "media_wf", "media_ws", "media_ecn", "media_backload", "audio_loss", "media_loss", "media_pause_drop", "media_down", "media_back", "layer_up", "audio_squeeze", "audio_video_wb", "audio_video_cubic", "four_calls", "media_blackhole", "bench_clean", "bench_3g", "bench_lossy_wifi", "bench_low_bw", "bench_bw_drop" ], "media", "Media" ],
]


# Operations on a test report.

def safe_round(x):
    if math.isnan(x):
        v = 0
    else:
        v = int(round(x))
    return v

class test_report:
    def __init__(self, test_case, algo):
        self.df = None
        self.test_case = test_case
        self.algo = algo

    def load(self, file_name):
        self.df = pd.read_csv(file_name)
    
    def average(self, metric, scale=1):
        x = self.df[metric].mean() * scale
        return safe_round(x)

    def average_f(self, metric, scale=1.0):
        x = self.df[metric].mean() * scale
        return 0.0 if math.isnan(x) else x

    def top90_f(self, metric, scale=1.0):
        x = self.df[metric].quantile(q=0.9, interpolation='linear') * scale
        return 0.0 if math.isnan(x) else x

    def top90_combo_f(self, metric_a, metric_b, scale=1.0):
        x = (self.df[metric_a] + self.df[metric_b]).quantile(q=0.9, interpolation='linear') * scale
        return 0.0 if math.isnan(x) else x

    def average_2d(self, metric, scale=1):
        x = 0.0
        if metric in self.df:
            x = self.df[metric].mean() * scale
        return 0.0 if math.isnan(x) else round(x, 2)

    # Average and worst 10% of a media estimate, or None if the test case does not have it
    def media_average(self, metric):
        x = self.df[metric].mean()
        return None if math.isnan(x) else x

    def media_low10(self, metric):
        x = self.df[metric].quantile(q=0.1, interpolation='linear')
        return None if math.isnan(x) else x

    def top90(self, metric, scale=1):
        x = self.df[metric].quantile(q=0.9, interpolation='linear') * scale
        return safe_round(x)

    def top90_combo(self, metric_a, metric_b):
        x = (self.df[metric_a] + self.df[metric_b]).quantile(q=0.9, interpolation='linear')
        return safe_round(x)

class test_case_group:
    def __init__(self, tc, nb_alts):
        self.tc = tc
        self.alg_report = [ None, None, None ]
        self.q_alg_report = [ None, None, None ]
        self.m_alg_report = [ None, None, None ]
        for i in range(0,nb_alts):
            self.alg_report.append(None)
            self.q_alg_report.append(None)
            self.m_alg_report.append(None)

# Grouping of reports

# The specs of a run, listed by test_loop.py in <stats dir>/specs.txt, or None for
# an older stats dir without the list.
def read_spec_names(dir_path):
    names = None
    path = os.path.join(dir_path, "specs.txt")
    if os.path.isfile(path):
        names = set()
        for line in open(path, "r"):
            name = line.strip().split(",")[0]
            if len(name) > 0:
                names.add(name)
    return names

class report_list:
    def __init__(self, nb_alts):
        self.test_cases=dict()
        self.reported = set()
        self.nb_alts = nb_alts
        self.missing = []

    def add_dir(self, dir_path, n):
        spec_names = read_spec_names(dir_path)
        files = set(os.listdir(dir_path))
        if spec_names is not None:
            for name in sorted(spec_names):
                if not (name + ".csv") in files or not ("q_" + name + ".csv") in files:
                    self.missing.append(dir_path + ": " + name)
        for report_name in sorted(files):
            if report_name.endswith(".csv"):
                is_q = report_name.startswith("q_")
                is_m = report_name.startswith("m_")
                base_name = report_name[2:] if is_q or is_m else report_name
                algo_case = base_name[:-4]
                if spec_names is not None and not algo_case in spec_names:
                    continue
                algo_case_part = algo_case.split("_")
                if len(algo_case_part) > 1:
                    algo = algo_case_part[0]
                    if algo in algo_dict and (n == 0 or algo == "c4"):
                        tc = algo_case[(len(algo) + 1):]
                        rp = test_report(algo, tc)
                        rp.load(os.path.join(dir_path, report_name))
                        if not tc in self.test_cases:
                            self.test_cases[tc] = test_case_group(tc, self.nb_alts)
                        if n == 0:
                            algo_rank = algo_dict[algo]
                        else:
                            algo_rank = n+2
                        if is_q:
                            self.test_cases[tc].q_alg_report[algo_rank] = rp
                        elif is_m:
                            self.test_cases[tc].m_alg_report[algo_rank] = rp
                        else:
                            self.test_cases[tc].alg_report[algo_rank] = rp


    # digits: None to print the value as is, else the number of decimals
    def do_metric_report(self, F, grp, tl, title, report_attr, value_fn, suffix="", digits=None):
        top = " " + title + " for " + grp + " tests"

        F.write("### " + top + "\n\n")
        F.write("| " + top + "| c4 | bbr | cubic |")
        for i in range(0, self.nb_alts):
            F.write(" c4_" + str(i+1) + " |")
        F.write("\n")

        F.write("| --------- | ---:| ---:| ---:|")
        for i in range(0, self.nb_alts):
            F.write(" ---:|")
        F.write("\n")

        for tc in tl:
            if not tc in self.test_cases:
                continue
            tc_data = self.test_cases[tc]
            reports = getattr(tc_data, report_attr)

            sm = "| " + tc + " | "
            has_metric = False
            for i in range(0,3 + self.nb_alts):
                x = None if reports[i] is None else value_fn(reports[i])
                if x is None:
                    sm += " |"
                else:
                    sx = str(x) if digits is None else f"{x:.{digits}f}"
                    sm += " " + sx + suffix + " |"
                    if x > 0:
                        has_metric = True
            if has_metric:
                F.write(sm + '\n')
                self.reported.add(tc)

        F.write("\n")

    def do_case_metrics(self, F, grp, tl, metric_type):
        if metric_type == 'time':
            self.do_metric_report(F, grp, tl, "average time (s)", 'alg_report', lambda rp: rp.average_f('time', US_TO_S), digits=2)
            self.do_metric_report(F, grp, tl, "top 90% time (s)", 'alg_report', lambda rp: rp.top90_f('time', US_TO_S), digits=2)
            self.do_metric_report(F, grp, tl, "average RTT (ms)", 'q_alg_report', lambda rp: rp.average_f('ave_rtt', US_TO_MS), digits=0)
            self.do_metric_report(F, grp, tl, "top 90% of RTT + standard deviation (ms)", 'q_alg_report', lambda rp: rp.top90_combo_f('ave_rtt', 'std_rtt', US_TO_MS), digits=0)
            if grp in ('compete', 'wifi', 'buffer bloat'):
                self.do_metric_report(F, grp, tl, "average load", 'q_alg_report', lambda rp: rp.average('load', 100), suffix="%")
                self.do_metric_report(F, grp, tl, "top 90% load", 'q_alg_report', lambda rp: rp.top90('load', 100), suffix="%")
        else:
            self.do_metric_report(F, grp, tl, "average av_latency (ms)", 'alg_report', lambda rp: rp.average_f('av_latency', US_TO_MS), digits=0)
            self.do_metric_report(F, grp, tl, "top 90% max_latency (ms)", 'alg_report', lambda rp: rp.top90_f('max_latency', US_TO_MS), digits=0)
        self.do_metric_report(F, grp, tl, "average packet loss rate", 'q_alg_report', lambda rp: rp.average_2d('loss_rate', 100), suffix="%")
        if metric_type == 'media':
            self.do_media_estimates(F, grp, tl)

    # Estimates computed by mediastats.py, if the stats directories have them
    def do_media_estimates(self, F, grp, tl):
        if not any(rp is not None for tc in tl if tc in self.test_cases for rp in self.test_cases[tc].m_alg_report):
            return
        F.write("The following tables are estimates of the media quality, from 1 (bad) to 5 (excellent). They imitate the\n")
        F.write("[Media Transports Index](https://labs.livetok.io/media-transports-index), but cannot be compared with its\n")
        F.write("results: the simulations do not encode, buffer or play the media, and part of the formula is not published.\n")
        F.write("The best possible score is about 4.6.\n\n")
        self.do_metric_report(F, grp, tl, "average estimated score", 'm_alg_report', lambda rp: rp.media_average('score'), digits=2)
        self.do_metric_report(F, grp, tl, "worst 10% estimated score", 'm_alg_report', lambda rp: rp.media_low10('score'), digits=2)
        self.do_metric_report(F, grp, tl, "average estimated audio MOS", 'm_alg_report', lambda rp: rp.media_average('audio_mos'), digits=2)
        self.do_metric_report(F, grp, tl, "average estimated video MOS", 'm_alg_report', lambda rp: rp.media_average('video_mos'), digits=2)
        self.do_metric_report(F, grp, tl, "average estimated lip sync score", 'm_alg_report', lambda rp: rp.media_average('lip_sync'), digits=2)

    def do_report(self, F):
        self.reported = set()
        F.write("# Statistics\n")
        F.write("Here is a collection of statistics on all test cases.\n\n")
        for tg in test_groups:
            F.write("## " + tg[3] + "\n\n")
            F.write("Here the statistics for the " + tg[0] + " test cases.\n\n")
            self.do_case_metrics(F, tg[0], tg[1], tg[2])
            F.write("\n")
         
        if len(self.test_cases) > len(self.reported):
            F.write("## others\n")
            F.write("Here the statistics for the other test cases.\n\n")
            F.write("| average time (s) | c4 | bbr | cubic |\n")
            F.write("|----| ---:| ---:| ---:|\n")
            for tc in self.test_cases:
               if not tc in self.reported:
                    sm = "| " + tc + " | " 
                    has_metric = False
                    for i in range(0,3):
                        x = 0
                        if self.test_cases[tc].alg_report[i] == None:
                            sm += " |"
                        else:
                            x = self.test_cases[tc].alg_report[i].average_f('time', US_TO_S)
                            sm += " " + f"{x:.2f}" + " |"
                        if x > 0:
                            has_metric = True
                    if has_metric:
                        F.write(sm + '\n')

            F.write("\n")

        if len(self.missing) > 0:
            F.write("## Missing results\n")
            F.write("These specs are listed in specs.txt, but their results or qlog statistics are missing.\n\n")
            for m in self.missing:
                F.write("- " + m + "\n")
            F.write("\n")

def usage(ret_code):
    print("Usage: " + sys.argv[0] + " <output.md> <stats-dir> [<alt-dir>*]\n") 
    print("Stats dir contains stats summary for tests with C4 (current), BBR and Cubic.")
    print("If a stats dir has a specs.txt file (written by test_loop.py), only the specs it lists are reported.")
    print("Each optional alt dir contains resuls with a version of C4 in development.")
    print("Results lines will show results for C4, BBR, Cubic and each version in test.")
    if ret_code != 0:
        exit(ret_code)

# main

if len(sys.argv) < 3:
    usage(-1)

rl = report_list(len(sys.argv) - 3)

for i in range(2, len(sys.argv)):
    rl.add_dir(sys.argv[i], i-2)

with open(sys.argv[1], "wt") as F:
    rl.do_report(F)
