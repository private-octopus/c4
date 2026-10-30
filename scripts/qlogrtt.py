# Measure RTT samples per path from picoquic multipath qlog files.
#
# For each trace, the script collects:
# - sent packets (direction 0): time, path id from the event header, packet number,
#   and the PATH_ACK (or ACK) frames they carry;
# - received packets (direction 1): time, path id from the event header (the
#   path on which the ACK arrived), and the PATH_ACK (or ACK) frames.
#
# An RTT sample is computed when a received ACK frame acknowledges a new largest
# packet number for a path: receive time - send time of that packet, minus the
# ack delay. The sample is attributed to the data path (the path id in the ACK
# frame) and to the ACK path (the path id in the header of the received event).
# Later copies of the same ACK, e.g., sent on another path, are counted as duplicates.
#
# Usage: python qlogrtt.py [--samples samples.csv] [--acks acks.csv] file.qlog [file2.qlog ...]
#
# The script prints, for each trace:
# - the RTT statistics per data path and ACK path,
# - for ACKs sent by that endpoint, the number of packets per path carrying a new
#   ACK or repeating one, and the number of times the path of new ACKs changed.

import sys
import json
import argparse
import math

ack_frame_types = { "ack", "ack_ecn", "path_ack", "path_ack_ecn" }
pure_ack_frame_types = ack_frame_types | { "padding", "time_stamp" }

def largest_acked(frame):
    largest = -1
    if "acked_ranges" in frame:
        for r in frame["acked_ranges"]:
            if len(r) > 0 and r[-1] > largest:
                largest = r[-1]
    return largest

class rtt_stats:
    def __init__(self):
        self.nb = 0
        self.sum = 0
        self.sum_sq = 0
        self.min = 0
        self.max = 0

    def add(self, x):
        if self.nb == 0 or x < self.min:
            self.min = x
        if self.nb == 0 or x > self.max:
            self.max = x
        self.nb += 1
        self.sum += x
        self.sum_sq += x*x

    def mean(self):
        return self.sum / self.nb if self.nb > 0 else 0

    def stdev(self):
        v = 0
        if self.nb > 0:
            m = self.mean()
            v = self.sum_sq / self.nb - m*m
        return math.sqrt(v) if v > 0 else 0

class qlog_rtt_trace:
    def __init__(self, file_name, trace):
        self.file_name = file_name
        self.vantage = "unknown"
        if "vantage_point" in trace and "type" in trace["vantage_point"]:
            self.vantage = trace["vantage_point"]["type"]
        self.ef = trace.get("event_fields", [])
        self.ack_delay_exponent = 3
        self.sent_time = {}         # (path, pn) -> send time
        self.highest_acked = {}     # data path -> largest pn acknowledged so far
        self.samples = []           # [time, data path, ack path, largest, raw rtt, ack delay, rtt]
        self.acks = []              # [time, direction, event path, ack frame path, largest, ack delay, is pure ack]
        self.stats = {}             # (data path, ack path) -> rtt_stats
        self.duplicates = {}        # (data path, ack path) -> count
        self.nb_unknown_sent = 0
        self.ack_sent_paths = {}    # (send path, is new ack) -> count of packets carrying ACK frames
        self.highest_ack_sent = {}  # data path -> largest pn sent in an ACK frame so far
        self.new_ack_path_changes = 0
        self.last_new_ack_path = None
        self.load(trace.get("events", []))

    def field(self, ev, name, default=None):
        if name in self.ef:
            i = self.ef.index(name)
            if i < len(ev):
                return ev[i]
        return default

    def frame_ack_delay(self, frame):
        return frame.get("ack_delay", 0) << self.ack_delay_exponent

    def on_parameters(self, data):
        if data.get("owner", "") == "remote" and "ack_delay_exponent" in data:
            self.ack_delay_exponent = int(data["ack_delay_exponent"])

    def on_packet_sent(self, t, path, data):
        header = data.get("header", {})
        frames = data.get("frames", [])
        is_pure_ack = len(frames) > 0
        ack_rows = []
        for frame in frames:
            ft = frame.get("frame_type", "")
            if ft not in pure_ack_frame_types:
                is_pure_ack = False
            if ft in ack_frame_types:
                ack_rows.append([t, 0, path, frame.get("path_id", 0), largest_acked(frame),
                    self.frame_ack_delay(frame), 0])
        if "packet_number" in header and data.get("packet_type", "") == "1RTT":
            self.sent_time[(path, header["packet_number"])] = t
        if len(ack_rows) > 0:
            # A packet carries a new ack if one of its frames acknowledges a new largest packet number.
            is_new_ack = False
            for a in ack_rows:
                a[6] = 1 if is_pure_ack else 0
                if a[4] > self.highest_ack_sent.get(a[3], -1):
                    self.highest_ack_sent[a[3]] = a[4]
                    is_new_ack = True
            key = (path, is_new_ack)
            self.ack_sent_paths[key] = self.ack_sent_paths.get(key, 0) + 1
            if is_new_ack:
                if self.last_new_ack_path is not None and path != self.last_new_ack_path:
                    self.new_ack_path_changes += 1
                self.last_new_ack_path = path
            self.acks.extend(ack_rows)

    def on_packet_received(self, t, path, data):
        frames = data.get("frames", []) if data.get("packet_type", "") == "1RTT" else []
        for frame in frames:
            ft = frame.get("frame_type", "")
            if ft in ack_frame_types:
                data_path = frame.get("path_id", 0)
                largest = largest_acked(frame)
                ack_delay = self.frame_ack_delay(frame)
                self.acks.append([t, 1, path, data_path, largest, ack_delay, 0])
                key = (data_path, path)
                if largest > self.highest_acked.get(data_path, -1):
                    self.highest_acked[data_path] = largest
                    if (data_path, largest) in self.sent_time:
                        raw_rtt = t - self.sent_time[(data_path, largest)]
                        rtt = raw_rtt - ack_delay if raw_rtt > ack_delay else raw_rtt
                        self.samples.append([t, data_path, path, largest, raw_rtt, ack_delay, rtt])
                        if key not in self.stats:
                            self.stats[key] = rtt_stats()
                        self.stats[key].add(rtt)
                    else:
                        self.nb_unknown_sent += 1
                else:
                    self.duplicates[key] = self.duplicates.get(key, 0) + 1

    def load(self, events):
        for ev in events:
            t = self.field(ev, "relative_time", 0)
            path = self.field(ev, "path_id", 0)
            name = self.field(ev, "event", "")
            data = self.field(ev, "data", {})
            if name == "parameters_set":
                self.on_parameters(data)
            elif name == "packet_sent":
                self.on_packet_sent(t, path, data)
            elif name == "packet_received":
                self.on_packet_received(t, path, data)

    def report(self):
        print("# " + self.file_name + ", " + self.vantage + ": " + str(len(self.samples)) + " RTT samples")
        print("Data path, Ack path, Nb, Min, Mean, Max, Stdev, Duplicates")
        keys = sorted(set(self.stats.keys()) | set(self.duplicates.keys()))
        for k in keys:
            s = self.stats.get(k, rtt_stats())
            print(str(k[0]) + ", " + str(k[1]) + ", " + str(s.nb) + ", " + str(s.min) + ", " + \
                str(int(s.mean())) + ", " + str(s.max) + ", " + str(int(s.stdev())) + ", " + str(self.duplicates.get(k, 0)))
        if self.nb_unknown_sent > 0:
            print("New acks of packets not found in sent log: " + str(self.nb_unknown_sent))
        nb_delay = sum(1 for a in self.acks if a[1] == 1 and a[5] > 0)
        nb_recv = sum(1 for a in self.acks if a[1] == 1)
        print("Received ACK frames with non zero ack delay: " + str(nb_delay) + " of " + str(nb_recv))
        print("Sent ACKs, Path, Packets with new ACK, Packets repeating ACK")
        for p in sorted(set(k[0] for k in self.ack_sent_paths.keys())):
            print("sent, " + str(p) + ", " + str(self.ack_sent_paths.get((p, True), 0)) + ", " + \
                str(self.ack_sent_paths.get((p, False), 0)))
        print("Path changes between successive packets with new ACK: " + str(self.new_ack_path_changes))

def qlog_rtt_parse(file_name):
    traces = []
    with open(file_name, "r") as F:
        qlog_object = json.load(F)
        for trace in qlog_object.get("traces", []):
            traces.append(qlog_rtt_trace(file_name, trace))
    return traces

def write_csv(file_name, header, traces, rows_of):
    with open(file_name, "wt") as F:
        F.write("file, vantage, " + header + "\n")
        for trc in traces:
            for r in rows_of(trc):
                F.write(trc.file_name + ", " + trc.vantage + ", " + ", ".join(str(x) for x in r) + "\n")

parser = argparse.ArgumentParser(description="RTT samples per data path and ACK path in multipath qlogs")
parser.add_argument("--samples", help="write all RTT samples to this CSV file")
parser.add_argument("--acks", help="write all sent (direction 0) and received (direction 1) ACK frames to this CSV file")
parser.add_argument("qlogs", nargs="+")
args = parser.parse_args()

all_traces = []
for qlog_file in args.qlogs:
    for trc in qlog_rtt_parse(qlog_file):
        trc.report()
        all_traces.append(trc)

if args.samples:
    write_csv(args.samples, "time, data_path, ack_path, largest, raw_rtt, ack_delay, rtt",
        all_traces, lambda trc: trc.samples)
if args.acks:
    write_csv(args.acks, "time, direction, event_path, ack_frame_path, largest, ack_delay, is_pure_ack",
        all_traces, lambda trc: trc.acks)
