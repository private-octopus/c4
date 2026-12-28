# Estimate the quality of media from the media logs of the simulations.
#
# The media logs list the time at which each frame was ready to send and the time at
# which it was received. For each simulation spec, estimate the scores of each run
# and write them in <stats_dir>/m_<spec>.csv, one line per run:
#  rep, score, audio_mos, audio_latency, video_mos, video_latency, frozen, lip_sync, test
# Audio columns are empty for specs without audio, video columns for specs without video.
#
# The scores go from 1 (bad) to 5 (excellent). They imitate those of the "Media Transports
# Index", https://labs.livetok.io/media-transports-index. The weights, the latency curve and
# the lip sync curve are not published: they were inferred from the published results, and
# reproduce them within 0.03. The other parts are our own approximations:
# - Audio MOS: E-model of ITU-T G.107, using the loss robustness of G.711 with loss concealment.
# - Video MOS: the formula of the index is not known. We use the share of time without a new
#   frame, and the data rate of the best layer received in time compared to the best layer sent.
# - Video VMAF, 5% of the index, needs actual pictures. We leave it out.
# The simulations do not include capture, encoding, jitter buffers or playback. Use the scores to
# compare algorithms and versions, not to compare the simulations with the published results.
#
# test_loop.py calls spec_media_stats() after the runs of each spec, before it deletes
# most of the media logs. Run this script on its own only to recompute the statistics
# of a run made with "test_loop.py --keep-qlogs all":
#
#   py scripts/mediastats.py <run_dir> [--out <dir>] [--specs <dir>]

import argparse
import csv
import os
import re

import qlogstats

WEIGHT_AUDIO_MOS = 0.32
WEIGHT_VIDEO_MOS = 0.29
WEIGHT_LIP_SYNC = 0.14
WEIGHT_AUDIO_LATENCY = 0.11
WEIGHT_VIDEO_LATENCY = 0.09

# Curves are lists of (value in milliseconds, score), linear between the points
LATENCY_CURVE = [(150, 5.0), (250, 4.0), (400, 3.0), (800, 2.0), (1600, 1.0)]
AUDIO_EARLY_CURVE = [(10, 5.0), (90, 4.0), (180, 3.0), (270, 2.0), (360, 1.0)]
AUDIO_LATE_CURVE = [(10, 5.0), (250, 4.0), (370, 3.0), (490, 2.0), (610, 1.0)]

MOS_MAX = 4.41 # Best score of the E-model, also used by the index for video
G107_R_MAX = 93.2
G113_BPL = 25.1 # G.711 with packet loss concealment
FREEZE_MIN_MS = 150.0 # Same margin as the freeze count of WebRTC
LAYER_WAIT_MS = 150.0 # Do not wait longer than that for a better layer
MEDIA_COLUMNS = ["score", "audio_mos", "audio_latency", "video_mos", "video_latency", "frozen", "lip_sync"]

def curve_score(curve, x):
    if x <= curve[0][0]:
        return curve[0][1]
    for (x0, y0), (x1, y1) in zip(curve, curve[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return curve[-1][1]

def audio_mos(loss_rate):
    loss_pct = 100.0 * loss_rate
    r = G107_R_MAX - 95.0 * loss_pct / (loss_pct + G113_BPL)
    mos = 1.0 + 0.035 * r + r * (r - 60.0) * (100.0 - r) * 7.0e-6
    return max(1.0, mos)

def lip_sync_score(audio_latency, video_latency):
    if audio_latency < video_latency:
        return curve_score(AUDIO_EARLY_CURVE, video_latency - audio_latency)
    return curve_score(AUDIO_LATE_CURVE, audio_latency - video_latency)

# A media stream of the scenario. See doc/quicperf.md in picoquic for the syntax.
class media_stream:
    def __init__(self, text):
        self.id = ""
        self.frequency = 0
        self.is_audio = False
        self.nb_frames = 1
        self.frame_size = 0
        self.group_size = 0
        self.first_size = 0
        for token in text.strip().split(":"):
            token = token.strip()
            if token.startswith("="):
                if len(self.id) == 0:
                    self.id = token[1:]
            elif re.fullmatch(r"[smd]\d+", token) and self.frequency == 0:
                self.frequency = int(token[1:])
                self.is_audio = token[0] == "d"
            elif re.fullmatch(r"n\d+", token):
                self.nb_frames = int(token[1:])
            elif re.fullmatch(r"G\d+", token):
                self.group_size = int(token[1:])
            elif re.fullmatch(r"I\d+", token):
                self.first_size = int(token[1:])
            elif token.isdigit():
                self.frame_size = int(token)
        if self.group_size == 0:
            self.group_size = self.nb_frames
        if self.first_size == 0:
            self.first_size = self.frame_size
        self.start = None
        self.received = dict() # frame number -> (send time, receive time), in milliseconds

    # Very slow streams are timers, used to start other streams
    def is_media(self):
        return len(self.id) > 0 and self.frequency >= 10

    def interval(self):
        return 1000.0 / self.frequency

    # Average data rate, in bytes per second
    def data_rate(self):
        return self.frequency * (self.frame_size + (self.first_size - self.frame_size) / self.group_size)

def load_scenario(spec_file):
    streams = []
    stats_start = 0.0
    for line in open(spec_file, "r"):
        parts = line.strip().split(":", 1)
        if len(parts) == 2 and parts[0].strip() == "main_scenario_text":
            streams = [media_stream(x) for x in parts[1].split(";") if len(x.strip()) > 0]
        elif len(parts) == 2 and parts[0].strip() == "media_stats_start":
            stats_start = float(parts[1]) / 1000.0
    return [s for s in streams if s.is_media()], stats_start

# Streams "v1", "v2", etc. are different participants of a conference, heard in "a1", "a2", etc.
# Otherwise, there is one participant, and the video streams are layers of the same video.
def list_participants(streams):
    numbers = [s.id[1:] for s in streams if re.fullmatch(r"v\d+", s.id)]
    if len(numbers) < 2:
        return [streams]
    return [[s for s in streams if s.id in ("a" + n, "v" + n)] for n in numbers]

def load_media_log(path, streams):
    by_id = dict()
    for s in streams:
        s.start = None
        s.received = dict()
        by_id[s.id] = s
    with open(path, "r") as F:
        for row in csv.reader(F):
            if len(row) < 6 or not row[0].strip() in by_id:
                continue
            s = by_id[row[0].strip()]
            frame = int(row[2]) * s.group_size + int(row[3])
            send_time = int(row[4]) / 1000.0
            s.received[frame] = (send_time, int(row[5]) / 1000.0)
            start = send_time - frame * s.interval()
            s.start = start if s.start is None else min(s.start, start)
    # A stream without any frame received is supposed to start with the others
    starts = [s.start for s in streams if s.start is not None]
    for s in streams:
        if s.start is None and len(starts) > 0:
            s.start = min(starts)
    return len(starts) > 0

# Returns loss rate and average latency, or None if there is no audio
def audio_stats(streams, stats_start):
    nb_sent = 0
    latencies = []
    for s in streams:
        for frame in range(0, s.nb_frames):
            if s.start + frame * s.interval() >= stats_start:
                nb_sent += 1
                if frame in s.received:
                    latencies.append(s.received[frame][1] - s.received[frame][0])
    if nb_sent == 0:
        return None
    latency = sum(latencies) / len(latencies) if len(latencies) > 0 else LATENCY_CURVE[-1][0]
    return 1.0 - len(latencies) / nb_sent, latency

# Returns video MOS, average latency and share of time without a new picture, or None if
# there is no video. For each picture, show the best layer received shortly after the first one.
def video_stats(streams, stats_start):
    if len(streams) == 0:
        return None
    interval = max(s.interval() for s in streams)
    first = min(s.start for s in streams)
    pictures = dict() # picture number -> [rate of best layer sent, [(rate, send time, receive time) of layers received]]
    for s in streams:
        rate = s.data_rate()
        for frame in range(0, s.nb_frames):
            send_time = s.start + frame * s.interval()
            if send_time < stats_start:
                continue
            p = pictures.setdefault(int((send_time - first) / interval + 0.01), [0.0, []])
            p[0] = max(p[0], rate)
            if frame in s.received:
                p[1].append((rate, s.received[frame][0], s.received[frame][1]))
    if len(pictures) == 0:
        return None
    nb_shown = 0
    sum_quality = 0.0
    sum_latency = 0.0
    frozen = 0.0
    previous = None
    for n in sorted(pictures):
        rate_sent, layers = pictures[n]
        if len(layers) == 0:
            frozen += interval
            continue
        deadline = min(x[2] for x in layers) + LAYER_WAIT_MS
        rate_received, send_time, receive_time = max(x for x in layers if x[2] <= deadline)
        # Pictures are shown in order: if one is late, the next ones wait
        show_time = receive_time if previous is None else max(receive_time, previous[1])
        if previous is not None:
            pause = (show_time - previous[1]) - (send_time - previous[0])
            if pause > FREEZE_MIN_MS:
                frozen += pause
        previous = (send_time, show_time)
        nb_shown += 1
        sum_quality += (rate_received / rate_sent) ** 0.5
        sum_latency += show_time - send_time
    if nb_shown == 0:
        return 1.0, LATENCY_CURVE[-1][0], 1.0
    frozen = min(1.0, frozen / (len(pictures) * interval))
    mos = 1.0 + (MOS_MAX - 1.0) * (sum_quality / nb_shown) * (1.0 - frozen)
    return mos, sum_latency / nb_shown, frozen

# Estimates for one participant, as a dict of MEDIA_COLUMNS
def participant_stats(streams, stats_start):
    r = dict()
    audio = audio_stats([s for s in streams if s.is_audio], stats_start)
    video = video_stats([s for s in streams if not s.is_audio], stats_start)
    terms = []
    if audio is not None:
        r["audio_mos"] = audio_mos(audio[0])
        r["audio_latency"] = audio[1]
        terms.append((WEIGHT_AUDIO_MOS, r["audio_mos"]))
        terms.append((WEIGHT_AUDIO_LATENCY, curve_score(LATENCY_CURVE, audio[1])))
    if video is not None:
        r["video_mos"], r["video_latency"], r["frozen"] = video
        terms.append((WEIGHT_VIDEO_MOS, r["video_mos"]))
        terms.append((WEIGHT_VIDEO_LATENCY, curve_score(LATENCY_CURVE, video[1])))
    if audio is not None and video is not None:
        r["lip_sync"] = lip_sync_score(audio[1], video[1])
        terms.append((WEIGHT_LIP_SYNC, r["lip_sync"]))
    if len(terms) > 0:
        r["score"] = sum(w * x for w, x in terms) / sum(w for w, x in terms)
    return r

# Estimates for one media log, average of the participants, or None if nothing was received.
# Latencies are written in microseconds, as in the other statistics.
def media_log_stats(path, streams, stats_start):
    if not load_media_log(path, streams):
        return None
    results = [participant_stats(p, stats_start) for p in list_participants(streams)]
    r = dict()
    for c in MEDIA_COLUMNS:
        x = [p[c] for p in results if c in p]
        if len(x) > 0:
            r[c] = sum(x) / len(x)
            if c.endswith("_latency"):
                r[c] = int(round(1000.0 * r[c]))
    return r

# Compute the estimates of the runs of one spec. Returns the number of runs.
def spec_media_stats(spec, media_dir, stats_dir):
    output_file = os.path.join(stats_dir, "m_" + spec.spec_name + ".csv")
    logs = dict()
    streams, stats_start = load_scenario(spec.spec_file)
    if spec.has_media and len(streams) > 0:
        for f in os.listdir(media_dir):
            rep = spec.media_rep(f)
            if rep is not None:
                logs[rep] = os.path.join(media_dir, f)
    if len(logs) == 0:
        # Do not leave the results of an earlier run
        if os.path.isfile(output_file):
            os.remove(output_file)
        return 0
    with open(output_file, "wt") as F:
        F.write("rep," + ",".join(MEDIA_COLUMNS) + ",test\n")
        for rep in sorted(logs):
            r = media_log_stats(logs[rep], streams, stats_start)
            if r is not None:
                values = [str(round(r[c], 4)) if c in r else "" for c in MEDIA_COLUMNS]
                F.write(str(rep) + "," + ",".join(values) + "," + spec.spec_name + "\n")
    return len(logs)

# Main program
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Estimate the media quality of the runs of C4 simulations.")
    parser.add_argument("run_dir", help="run directory, as used by test_loop.py")
    parser.add_argument("--out", help="output directory (default: <run_dir>/stats)")
    parser.add_argument("--specs", default=os.path.join(qlogstats.C4_DIR, "sim_specs"), help="simulation specs directory")
    args = parser.parse_args()
    out_dir = args.out if args.out else os.path.join(args.run_dir, "stats")
    os.makedirs(out_dir, exist_ok=True)
    spec_list = qlogstats.read_spec_list(out_dir)
    if len(spec_list) == 0:
        print("No spec list in " + os.path.join(out_dir, qlogstats.SPEC_LIST_FILE))
        exit(-1)
    for spec_name in sorted(spec_list):
        spec = qlogstats.load_spec(args.specs, spec_name)
        if spec.has_media:
            if spec_list[spec_name] == "all":
                print("Media statistics for %s: %d runs" % (spec_name, spec_media_stats(spec, os.path.join(args.run_dir, "media"), out_dir)))
            else:
                print("Skipping " + spec_name + ": media logs kept: " + spec_list[spec_name])
