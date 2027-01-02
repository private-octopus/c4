---
title: "Specification of Christian's Congestion Control Code (C4)"
abbrev: "C4 Specification"
category: exp

docname: draft-huitema-ccwg-c4-spec-latest
submissiontype: IETF
number:
date:
consensus: true
ipr: trust200902
area: "Web and Internet Transport"
keyword:
 - C4
 - Congestion Control
 - Realtime Communication
 - Media over QUIC

author:
 -
   ins: C. Huitema
   name: Christian Huitema
   org: Private Octopus Inc.
   email: huitema@huitema.net
 -
   ins: S. Nandakumar
   name: Suhas Nandakumar
   organization: Cisco
   email: snandaku@cisco.com
 -
   ins: C. Jennings
   name: Cullen Jennings
   organization: Cisco
   email: fluffy@iii.ca

normative:
   RFC2119:
   RFC3168:
   RFC8174:
informative:
   RFC6582:
   RFC9000:
   RFC9002:
   I-D.ietf-moq-transport:
   RFC9406:
   RFC9959:

--- abstract

Christian's Congestion Control Code is a new congestion control
algorithm designed to support Real-Time applications such as
Media over QUIC. It is designed to drive towards low delays,
with good support for the "application limited" behavior
frequently found when using variable rate encoding, and
with fast reaction to congestion to avoid the "priority
inversion" happening when congestion control overestimates
the available capacity. The design emphasizes simplicity and
avoids making too many assumptions about the "model" of
the network.

--- middle

# Introduction

Christian's Congestion Control Code (C4) is a congestion control
algorithm designed to support Real-Time multimedia applications, specifically
multimedia applications using QUIC {{RFC9000}} and the Media
over QUIC transport {{I-D.ietf-moq-transport}}.

The two main variables describing the state of a flow are the
"nominal rate" (see {{nominal-rate}}) and the
"nominal max RTT" (see {{nominal-max-rtt}}).
C4 organizes the management of the flow through a series of
states: Initial, during which the first assessment of nominal-rate
and nominal max RTT are obtained, possibly starting from remembered
values to implement careful resume {{RFC9959}}, Recovery in which a flow is
stabilized after the Initial, Probing or Pushing phase, Cruising during which
a flow uses the nominal rate, Probing during which the flow
tries to discover whether more resource mighht be available and Pushing during which the flow
tries to otain more resource  -- see {{c4-states}}.

C4 divides the duration of the connection in a set of "eras",
each corresponding to a packet round trip. Transitions between protocol
states typically happen at the end of an era, except if the
transition is forced by a congestion event.

C4 assumes that the transport stack is
capable of signaling events such
as acknowledgements, RTT measurements, ECN signals or the detection
of packet losses. It also assumes that the congestion algorithm
controls the transport stack by setting the congestion window
(CWND) and the pacing rate (see {{congestion-response}}).

C4 introduces the concept of "sensitivity" (see {{sensitivity}})
to ensure that flows using a large amount of bandwidth are more
"sensitive" to congestion signals than flows using fewer bandwidth,
and thus that multiple flows sharing a common bottleneck are driven
to share the resource evenly.


# Key Words

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL
NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED",
"MAY", and "OPTIONAL" in this document are to be interpreted as
described in BCP 14 {{RFC2119}} {{RFC8174}} when, and only when, they
appear in all capitals, as shown here.

# C4 variables

In addition to the nomnal rate and the nominal max RTT,
C4 maintains a set a variables per flow (see {{global-variables}})
and per era (see {{era-variables}}).

## Nominal rate {#nominal-rate}

The nominal rate is an estimate of the bandwidth available to the flow.
On initialization, the nominal rate is set to zero, and default values
are used when setting the pacing rate and CWND for the flow.

C4 evaluates the nominal rate after acknowledgements are received
using the number of bytes acknowledged since the packet was sent
(`bytes_acknowledged`) and the time delay it took to process these packets.

That delay is normally set to the difference between the time
at which the acknowledged packet was sent (`time_sent`),
and the current time (`current_time`). However, that difference
may sometimes be severely underestimated because of delay jitter
and ACK compression. We also compute a "send delay" as the difference
between the send time of the acknowledged packet and the send time
of the oldest "delivered" packet. 

~~~
delay_estimate = max (current_time - time_sent, send_delay)
rate_estimate = bytes_acknowledged /delay_estimate
~~~

If we are in a congestion situation, the rate estimate is capped
before updating the nominal rate:

~~~
if congested:
    rate_estimate = min(rate_estimate, recovery_rate_cap)
if rate_estimate > nominal_rate:
    nominal_rate = rate_estimate
~~~

Taken alone, the data rate measurements can only cause increases in
the nominal rate. The nominal rate is reduced following
congestion events, as specified in {{congestion-response}}, or
after a sudden drop of the path capacity, as specified in {{capacity-drop}}.

The "congested" condition is defined as being in the
recovery state and having either entered that state due
to a congestion event, or having received a congestion
event after entering recovery. There are two exceptions. If the
congestion event was received in the Initial state before the
seed was verified, measurements received during recovery do update the
nominal rate without a cap, see {{initial-seeded}}. If
the reaction to packet losses is undone, the "congested" condition ends, see {{spurious-losses}}.

Updating the nominal rate without a cap
in these conditions would cause a congestion bounce: the
nominal rate is reduced because of a congestion event,
C4 enters recovery, but then packets sent at the previous
rate are received during recovery, generating a new estimate
and resetting the nominal rate to a value close to the one
that caused congestion.

Ignoring the rate estimates entirely would have the opposite effect after a
probe or a push: the part of the rate increase that was actually delivered would be lost.
The cap is set by the first congestion signal received in the Probing or Pushing
state, or in the Recovery that follows them, to the pacing rate of the probe or push
reduced by the coefficient `beta` of that signal (see {{rate-reduction}}):

~~~
recovery_rate_cap = (1 - beta) * alpha_push * nominal_rate
~~~

In which `alpha_push` is the pacing coefficient of the probe or push.
In the other cases, for example after a congestion signal in the
Cruising state, the cap is zero and the rate estimates received
in recovery are ignored.


## Nominal max RTT {#nominal-max-rtt}

The nominal max RTT is an estimate of the maximum RTT
that can occur on the path in the absence of queues.
The RTT samples observed for the flow are the sum of four
components:

* the latency of the path
* the jitter introduced by processes like link layer contention
  or link layer retransmission
* queuing delays caused by competing applications
* queuing delays introduced by C4 itself.

C4's goal is to obtain a estimate of the combination of path latency
and maximum jitter. This is done by only taking measurements
when C4 is sending data at a rate not higher than the nominal transmission rate,
as happens for example in the recovery and cruising states. These measurements
will happen during the following era. C4 captures them
by recording the max RTT for packets sent in that era.
C4 will also progressively reduce the value of the
nominal max RTT over time, to account for changes in network
conditions.

~~~
# on end of era

if alpha_previous <= 1.0:
    if era_min_rtt < running_min_rtt:
        running_min_rtt = era_min_rtt
    else:
        running_min_rtt =
           (7*running_min_rtt + era_min_rtt)/8

    if era_max_rtt > running_min_rtt + MAX_JITTER:
        # cap RTT increases to MAX_JITTER, i.e., 250ms
        era_max_rtt = running_min_rtt + MAX_JITTER
    if era_max_rtt > nominal_max_rtt:
        nominal_max_rtt = era_max_rtt
    else:
        nominal_max_rtt =
          (7*nominal_max_rtt + era_max_rtt)/8
~~~

The decrease over time is tuned so that jitter
events will be remembered for several of the
cruising-pushing-recovery cycles, which is enough time for the
next jitter event to happen, at least on Wi-Fi networks.

The nominal max RTT is not updated while C4 suspects a drop of the path
capacity, and the RTT of the packets sent before the reaction to such a drop is
ignored, because these samples measure the queue caused by the
drop, see {{capacity-drop}}.

## Global variables {#global-variables}

In addition to the nominal rate and nominal MAX RTT,
C4 maintains a set of variables tracking the evolution of the flow:


- current state of the algorithm, which can be Initial, Recovery,
  Cruising, Probing or Pushing.
- running min RTT, an approximation of the min RTT for the flow,
- number of eras without increase (see {{c4-initial}}),
- the pacing coefficient, the history of growth and the evidence of "no growth"
  used during the Initial state (see {{initial-growth}}),
- the nominal rate before the push, the evidence of "no growth" and the total amount of data
  pushed, used during the Pushing state (see {{c4-pushing}}),
- the number of successive congestion events and the recent maximum rate,
  used to detect and manage persistent congestion (see {{persistent-congestion}}),
- the estimate of the backlog, as a fraction between 0 and 1 (see {{draining}}),
- the start time of the current signs of a capacity drop, and the nominal rate
  before the last reaction to such a drop (see {{capacity-drop}}),
- the nominal rate and nominal max RTT before the last reaction to packet losses
  (see {{spurious-losses}}),
- whether the previous era was application limited, and the number of eras before
  the peak rate can be used again (see {{app-limited-peak}}).


## Per era variables {#era-variables}

C4 keeps variables per era:

~~~
era_sequence; /* sequence number of first packet sent in this era */
alpha_current; /* coefficient alpha used in the current state */
alpha_previous; /* coefficient alpha used in the previous era */
era_max_rtt; /* max RTT observed during this era */
era_min_rtt; /* min RTT observed during this era */
~~~

These variables are initialized at the beginning of the era.

# States and Transition {#c4-states}


The state machine for C4 has the following states:

* "startup": the initial state, during which the CWND is
  set to twice the "nominal_CWND". The connection
  exits startup if the "nominal_cwnd" does not
  increase for 3 consecutive round trips. When the
  connection exits startup, it enters "recovery".
  When the application remembers the CWND and RTT of a previous
  connection, or after persistent congestion, the startup state
  begins with the remembered "seed" values, implementing
  a variation of the "careful resume" algorithm (see {{RFC9959}}).
* "recovery": the connection enters that state after
  "startup", "pushing", a congestion detection in
  a "cruising" state, or a sudden drop of the path capacity. It remains in that state for
  at least one roundtrip, until the first packet sent
  in "recovery" is acknowledged. Once that happens,
  the connection enters "pushing" if the previous probe or push resulted
  in an increase of "nominal rate", goes back to "startup" after
  several successive increases, or enters "cruising"
  otherwise.
* "cruising": the connection is sending using the
  "nominal_rate" and "nominal_max_rtt" value. If congestion is detected,
  the connection exits cruising and enters
  "recovery" after lowering the value of
  "nominal_cwnd".
  Otherwise, the connection will
  remain in "cruising" state until at least 4 RTT and
  the connection is not "app limited". At that
  point, it enters "pushing".
* "probing": the connection is using a rate and CWND 6.25%
  larger than "nominal_rate" and "nominal_CWND", or 3.125%
  if CE marks were received during the previous recovery. After
  1 RTT, it moves back to "recovery" in order to assess
  the results. If the data rate appears to have increased,
  the connection moves to the "pushing" state.
* "pushing": the connection is using a rate and CWND 25%
  larger than "nominal_rate" and "nominal_CWND".
  It remains in that state for two eras. During the second era,
  it slows down if the measured rate does not grow as expected, and moves to
  "recovery" early if the rate does not grow at all. At the
  end of the second era, C4 re-enters the
  initial state if the push was successful, and
  moves to "recovery" otherwise.

These transitions are summarized in the following state
diagram.

~~~
                    Start
                      |
                      v
                      +<-----------------------+
                      |                        |
                      v                        |
                 +----------+                  |
                 | Startup  |                  |
                 +----|-----+                  |
                      |                        |
                      v                        |
                 +------------+                |
  +--+---------->|  Recovery  |                |
  ^  ^           +----|---|---+                |
  |  |                |   | Rate increase      |
  |  |                |   +---------+          |
  |  |                |             |          |
  |  |                v             |          |
  |  |           +----------+       |          |
  |  |           | Cruising |       |          |
  |  |           +-|--|-----+       v          |
  |  | Congestion  |  |        +---------+     |
  |  +-------------+  |        | Pushing |     |
  |                   |        +----|--|-+     |
  |                   v             |  |       |
  |              +----------+       |  +-------+
  |              | Probing  |       |   Rapid
  |              +----|-----+       |   increase
  |                   |             |
  +<------------------+             |
  ^                                 |
  |                                 |
  +---------------------------------+

~~~

## Setting pacing rate, congestion window and quantum {#set_pace}

If the nominal rate or the nominal max RTT are not yet
assessed, C4 sets pacing rate, congestion window and
pacing quantum to initial values:

* pacing rate: set to the data rate of the outgoing interface,
* congestion window: set to the equivalent of 10 packets,
* congestion quantum: set to zero.


If the nominal rate or the nominal max RTT are both
assessed, C4 sets pacing rate, and congestion window 
to values that depends on these variables
and on a coefficient `alpha_current`:

~~~
pacing_rate = alpha_current * nominal_rate

if (c4_state == initial):
    margin = 0
else:
    margin = min(nominal_max_rtt/4, 15_milliseconds)

cwnd = max ((pacing_rate+margin) * nominal_max_rtt, 2*MTU)
~~~

During the initial phase, the pacing rate is set to a minimum
of 1,048,576 bps (128 KB/s) to avoid starting at too low a rate.
In these conditions, the transmission is expected to be limited
by the value of CWND.

~~~
if (c4_state == initial and pacing_rate < 1,048,576 bps):
    pacing_rate = 1,048,576 bps
~~~

The nominal rate is measured over a full RTT, and lags behind the
capacity of the path when that capacity is being discovered. C4 thus
also considers the "peak rate", defined as
the highest of the delivery rates measured on the path over short intervals,
of at least 1 millisecond. If the peak rate is larger than the pacing rate, the
pacing rate is set to the average of the two, and CWND is set to at least
half the product of the peak rate and the smoothed RTT:

~~~
if (c4_state == initial and peak_rate > pacing_rate):
    pacing_rate = (pacing_rate + peak_rate)/2
    cwnd = max (cwnd, peak_rate * smoothed_rtt / 2)
~~~

Finally, during the initial phase, the pacing rate is limited
to the product of the nominal rate and the coefficient `initial_alpha`,
if that coefficient is lower than 2, see {{initial-growth}}.
That limit takes precedence over the peak rate. It does not apply to CWND.

The pacing rate is never set lower than the rate required to send 2 packets per
nominal max RTT. Without that floor, the flow might not be able to send enough packets
to recover after heavy ECN marking.

~~~
pacing_rate = max (pacing_rate, 2*MTU/nominal_max_rtt)
~~~

Outside of the initial phase, application limited senders may use a higher pacing rate and
a larger CWND, see {{app-limited-peak}}.

The "margin" coefficient accounts for errors on the
estimate of the nominal max rtt, which could cause C4
to be stuck operating at a too low data rate. It is only
applied outside of the initial phase.

The coefficient `alpha` for the different states is:

state | alpha | comments
------|-------|----------
Initial | 2, or 5/4 | See {{c4-initial}} for the setting of CWND, {{initial-growth}} for the limit on the pacing rate, and {{initial-seeded}} for the use of remembered values
Recovery | 15/16, 7/8 or 3/4 | (see {{draining}})
Cruising | 1 |
Probing | 33/32 or 17/16 | see {{c4-probing}} for rules on choosing 33/32 or 17/16
Pushing | 5/4, then between 17/16 and 5/4 | see {{c4-pushing}} for the variations during the second era

Setting the pacing quantum is a tradeoff between two requirements.
Using a large quantum enables applications to send large batches of
packets in a single transaction, which improves performance. But
sending large batches of packets creates "instant queues" and
causes some Active Queue Management mechanisms to mark packets as
ECN/CE, or drop them. As a compromise, we set the quantum to
4 milliseconds worth of transmission, while capping it to 64KB.

~~~
quantum = max ( min (pacing_rate*4_milliseconds, 64KB), 2*MTU)
~~~

### Application limited senders {#app-limited-peak}

The nominal rate tracks the rate actually achieved. If the sender is application limited, for example
when sending real-time video, competition or packet losses can bring the nominal rate close to the average rate of the
application. Pacing a large video frame at that rate would delay it, although
the path could carry it faster.

If the application limited the transmission at any time during the previous era, C4 uses the peak rate defined in {{set_pace}}
if it is much higher than the nominal rate:

~~~
target_rate = 0.9 * peak_rate

if (c4_state != initial and
    previous_era_was_app_limited and
    peak_hold_eras == 0 and
    target_rate > 1.5 * nominal_rate and
    target_rate > pacing_rate):
    pacing_rate = target_rate
    cwnd = max(cwnd, target_rate * nominal_max_rtt)
~~~

The quantum is then computed from the resulting pacing rate.
If the peak rate is close to the nominal rate there is little to gain, and using it would
build queues on slow links.

The variable `peak_hold_eras` is initially zero. When C4 receives a congestion signal
caused by excessive delays or CE marks outside of the Initial state, it sets that variable to 3. The variable is then decremented,
down to zero, each time a new era starts, including the era that starts when C4 enters Recovery.
Packet losses do not change it, because they may be random, while delays and CE marks show that a queue
is building up.

Losses combined with a high delay show that the bottleneck buffer is full. The link may have become slower
than when the peak rate was measured, but competing connections may cause the same signals. C4 thus
reduces the peak rate progressively. When it receives a congestion signal caused by packet losses
outside of the Initial and Recovery states:

~~~
if previous_era_was_app_limited and
   rtt_sample > nominal_max_rtt + delay_threshold:
    peak_rate = max(0.75 * peak_rate, rate_estimate)
~~~

If in addition `rate_estimate` is lower than half the nominal rate, the high RTT is probably caused by a queue
and not by jitter. C4 then does not reenter the Initial state because of high jitter,
as specified after a capacity drop (see {{capacity-drop}}).

This rule does not directly change the nominal rate, the nominal max RTT or the state of C4.

The peak rate is forgotten, and measured again, after a capacity drop (see {{capacity-drop}}),
and when C4 enters the Initial state again.

## Initial state {#c4-initial}

When the flow is first initialized, it enters the Initial state,
during which it does a first assessment of the
"nominal rate" and "nominal max RTT".
The coefficient `alpha_current` is set to 2. The
"nominal rate" is initialized to zero, which will cause the
pacing rate to be set to a default initial value.
The "nominal max RTT" is initialized to the current value of
the smoothed RTT maintained by the transport. If no RTT has been
measured yet, that will be the default initial RTT of the transport,
for example 250 milliseconds. The nominal max RTT is then not changed
before the end of the initial phase, even if the first RTT
measurements are much lower.

Starting with a large value is deliberate. The nominal max RTT is used to compute
a lower bound of CWND. If it was set to the first measured RTT, that bound would
be much lower on paths with high delay jitter, and C4 could exit the Initial state
with an underestimated nominal rate.

During the initial state, the nominal rate is updated
after receiving acknowledgements, see {{nominal-rate}}.
The pacing rate is set as specified in {{set_pace}}, with
a minimum of 1,048,576 bps (128 KB/s) to avoid starting
at too low a rate.
When the nominal rate stops growing as fast as the pacing rate
would allow, C4 progressively reduces the pacing rate, and
exits the Initial state after about one RTT without growth,
as specified in {{initial-growth}}.

C4 will also exit the Initial state and enter Recovery if the 
nominal rate does not increase for 3 consecutive eras,
omitting the eras for which the transmission was
"application limited", or during which the sender was blocked
by flow control. The increase is evaluated by comparing
the growth of the nominal rate during the era
to the growth allowed by the lowest value of
`initial_alpha` during the last RTT.

During the initial state, C4 maintains an "initial_cwnd" variable,
which is initialized to the value of CWND at the beginning of the
initial state, and is incremented aftre each acknowledgement
using the formula:

initial_cwnd += nb_bytes_acknowledged >> (3 * nb_eras_no_increase)

As long as the `nominal_rate` increases, the `nb_eras_no_increase`
will be zero, and the increment of `initial_cwnd` will mimic those
of TCP Reno {{RFC6582}}. When the `nominal_rate` stops increasing, the increment
will get progressively slower, similar to the reduced increment
of Hystart++ {{RFC9406}}.

The CWND variable will be set to the maximum of the initial_cwnd
and the product of the nominal rate times the nominal max RTT times
`alpha_current`.

C4 exit the Initial when receiving a congestion signal if the
following conditions are true:

1- If the signal is due to "delay" or "ECN", C4 will only exit the
   initial state if the `nominal_rate` did not increase
   in the last 2 eras. For "ECN" signals, C4 also requires that the last
   RTT sample exceeds the delay threshold.

2- If the signal is due to "loss", C4 will only exit the
   initial state if more than 20 packets have been received.

3- If the Initial state was entered after a successful push (see {{initial-after-push}}),
   "ECN" signals are handled as "loss" signals: C4 exits the
   initial state if more than 20 packets have been received before the ECN/CE notification.

The restriction on delay signals and ECN is meant to prevent spurious exit
due to delay jitter or competing connections. The restriction on loss
signals is meant to ensure that enough packets have been received to properly
assess the loss rate.

On exiting the Initial state, C4 computes an estimate of the nominal
max RTT as the quotient of the half the last CWND divided by the last
nominal rate, and updates the "nominal max RTT" accordingly. That estimate
would be too large if the application did not send enough data to use the CWND,
because `initial_cwnd` grows even if it is not used. The nominal max RTT is thus capped to
the larger of the smoothed RTT and the max RTT observed during the current era:

~~~
nominal_max_rtt = min ((initial_cwnd/2) / nominal_rate,
                       max (smoothed_rtt, era_max_rtt))
~~~

C4 also sets the backlog fraction to the estimate obtained
in {{initial-growth}}.

### Pacing as a function of growth {#initial-growth}

If the path has spare capacity, sending at twice the nominal
rate causes the nominal rate to double after one RTT. If the path is
saturated, the nominal rate does not grow, and the excess traffic
builds queues or causes losses. C4 measures what happens between these two
extremes by computing the "efficiency" of the push, i.e., the ratio between the
growth of the nominal rate during the last RTT and the growth allowed by the pacing
rate in force one RTT ago.

C4 divides the Initial phase in "quarter-RTT intervals". An interval ends
when receiving the first acknowledgement more than
one fourth of the smoothed RTT after its beginning. At the end of each interval,
C4 stores the nominal rate and the coefficient `initial_alpha`. It keeps the
values stored at the end of the last five intervals, so that the
oldest ones, `old_rate` and `old_alpha`, were in force
about one RTT ago. The history is cleared and
`initial_alpha` is set to 2 when entering the Initial state, except when
entering it from the Pushing state, see {{initial-after-push}}.

After each acknowledgement, C4 updates `initial_alpha`:

~~~
if old_rate is not available:
    # less than 1 RTT since entering initial
    push = 0
    efficiency = 1
else:
    push = old_alpha - 1
    growth = max(0, nominal_rate - old_rate) / old_rate
    efficiency = min(1, growth / push)

if nominal_rate <= 1,048,576 bps:
    initial_alpha = 2
else:
    initial_alpha = 9/8 + (2 - 9/8) * efficiency^2
~~~

The minimum value of 9/8 is large enough to discover that
more capacity is available. If that happens, the efficiency
increases, and `initial_alpha` quickly returns to 2.

At the end of each interval, C4 updates two variables, both set to zero when
entering the Initial state: `no_growth`, which measures the evidence
that the push is not causing growth, as a number of intervals,
and `initial_backlog`, which estimates the data that was pushed but
not delivered, as a fraction of the RTT:

~~~
if the interval was not application limited:
    no_growth = (no_growth + 1) * (1 - efficiency)
    initial_backlog =
        (initial_backlog + push/4) * (1 - efficiency)
else:
    no_growth = 0
~~~

The interval is considered "not application limited" if at least one
acknowledgement received during the interval either increased the
nominal rate, or showed that the number of bytes delivered since the acknowledged
packet was sent was larger than the product of the nominal rate and the running min RTT.
That condition must be evaluated for each interval. An evaluation per era would not
be reliable for the intervals that end shortly after the beginning of an era.

An interval during which the sender was blocked by flow control, i.e., could not send
because the peer's limit on the amount of data that can be sent on the connection or on a stream
was reached, is handled as an application limited interval. The nominal rate still grows during
such intervals when it starts from a low value, and they would otherwise be counted as "not
application limited" although the growth of the rate is limited by the peer, not by the path.

C4 exits the Initial state and enters Recovery if:

~~~
no_growth >= 3.5 and nominal_rate > 1,048,576 bps
~~~

The intervals during which the push is partially efficient count
for less than one, and a fully efficient push
resets `no_growth` to zero. The exit thus happens after about one RTT
without any growth, or later if the nominal rate is still growing slowly.

These computations only depend on the nominal rate. They do not
use the RTT samples as a signal, because these samples would be affected
by delay jitter. The RTT is only used to set the duration of the intervals.

### Reentering the initial state

When reentering the initial state, C4 already has an estimate of the
current nominal rate, and the transport has measured the smoothed RTT.
The nominal max RTT is set to the smoothed RTT, and `initial_cwnd` is set to the product of
nominal rate and nominal max RTT. The initial state then operates as
specified in {{c4-initial}}.

### Entering the initial state after a successful push {#initial-after-push}

If a push was successful, the path probably has more spare capacity, but C4 does not know how much. If
it immediately doubled the pacing rate, it would cause large queues or
many packet losses when the capacity is only slightly larger than the new nominal rate.
When entering the Initial state from the Pushing state, C4 thus increases the pacing rate progressively:

* the history of nominal rates and coefficients is not cleared. C4 keeps the values
  stored during the push (see {{c4-pushing}}), so the growth can be evaluated immediately,
* `initial_alpha` is set to 5/4,
* CE marks cause an exit from the Initial state as losses would, see {{c4-initial}},
* until the end of that Initial phase, after computing `initial_alpha` as specified in
  {{initial-growth}}, C4 limits the growth component of `initial_alpha` to twice
  the value in force about one RTT ago:

~~~
initial_alpha = min(initial_alpha, 1 + 2*(old_alpha - 1))
~~~

If the nominal rate keeps growing as fast as allowed, the pacing rate increases from 125%
to 150% of the nominal rate after one RTT, and to 200% after two RTTs. If the growth slows down,
the efficiency decreases and C4 slows down or exits as in any other Initial phase. The limit remains in
place until the end of the phase. If it was removed once
`initial_alpha` reaches 2, the pacing rate could jump from 9/8 to 2 times
the nominal rate after a temporary slow down.

### Entering the initial state with a seed {#initial-seeded}

C4 enters the Initial state with "seed" values, implementing careful resume
{{RFC9959}}, in two cases:

* when the application remembers the CWND and RTT of a previous connection
  between the same endpoints: `seed_cwnd` is set to the remembered CWND, and `seed_rate`
  to the quotient of `seed_cwnd` by the smoothed RTT,
* when the transport declares persistent congestion, see {{transport-persistent-congestion}}.

In both cases, C4 then reduces `seed_rate` and `seed_cwnd` to 80% of these values,
so that pushing 5/4 above the seed sends at the remembered rate. 

The seed is not a rate measurement. It may be out of date, or it may have been obtained
on a different path. C4 does not use it to update the nominal rate. Instead, the seed sets the
pacing rate and CWND until it is verified, as follows:

* `initial_alpha` is set to 5/4, and stays at 5/4 until the seed is verified. The progressive
  increase of `initial_alpha` specified in {{initial-after-push}} only applies after that,
  while the rules for CE marks apply at once,
* the history of rates used to evaluate growth (see {{initial-growth}}) is filled with
  the larger of the nominal rate and `seed_rate`, and the history of coefficients with 5/4,
  so that the growth is measured against the seed,
* the nominal max RTT is set to the smoothed RTT if the seed was remembered by the application,
  or to the larger of its current value and the smoothed RTT after persistent congestion.
  The remembered seed is only used after the first RTT measurement confirms
  that the path RTT is close to the remembered RTT. At that point, the nominal max RTT is still
  the default initial RTT of the transport, which would inflate the CWND if the path RTT is shorter,
* `initial_cwnd` is set to `seed_cwnd`,
* until the seed is verified, the pacing rate and CWND are computed as specified in
  {{set_pace}}, using the larger of the nominal rate and `seed_rate` instead of the nominal rate:

~~~
base_rate = max(nominal_rate, seed_rate)
pacing_rate = initial_alpha * base_rate
cwnd = max(initial_cwnd, initial_alpha * base_rate * nominal_max_rtt)
~~~

The seed is verified when a rate measurement is at least equal to `seed_rate`.
C4 then uses the nominal rate as in any other Initial state.

A loss rate above the threshold received before the seed is verified indicates
that the seed was too high. So do delay signals received before the seed is verified,
once more than one era passed without growth. A single delay sample is not sufficient,
because it may only reflect the queue created by sending a pacing quantum (see {{set_pace}}):
on short paths, a quantum of 4 milliseconds exceeds the delay threshold.
C4 then drops the seed:

* if the nominal rate was measured, C4 exits the Initial state and enters Recovery, without
  reducing the nominal rate. The packets sent at the seed rate were not all
  acknowledged when the signal was received, and the nominal rate may underestimate
  the capacity of the path. The acknowledgements received during that recovery
  measure the rate of the bottleneck, and they update the nominal rate without the cap specified
  in {{nominal-rate}}.
* if no rate was measured yet, C4 restarts the Initial state without seed, with a CWND set
  to the equivalent of 10 packets.

An application limited sender may never send at the seed rate, and could not verify the seed.
In the Initial state entered with a seed, the eras without growth are thus counted even if the
transmission was application limited, unless the sender was blocked by flow control. The
Initial state ends after 3 such eras, and C4 then uses the measured nominal rate.

When exiting the Initial state entered with a seed, C4 does not compute the nominal max RTT from
`initial_cwnd` as specified in {{c4-initial}}, because the CWND was derived from the seed,
not from the growth of the window.

## Recovery state {#c4-recovery}

The recovery state is entered from the Initial, Probing or Pushing state,
or from the Cruising state in case of congestion or after a sudden drop of the path capacity
(see {{capacity-drop}}).
The coefficient `alpha_current` is set to 15/16. Because the multiplier
is lower than 1, the new value of CWND may well be lower
than the current number of bytes in transit. C4 will wait
until acknowledgements are received and the number of bytes
in transit is lower than CWND to send new packets.

The Recovery ends when the first packet sent during that state
is acknowledged. That means that acknowledgement and congestion
signals received during recovery are the consequence of packets
sent before. C4 assumes that the required reduction of the nominal rate
was already applied when entering recovery. Events arriving during recovery do
not cause further reductions. However, they indicate that queues are still building up. If a
congestion event is received when the coefficient `alpha_current` is 15/16, C4
sets it to 7/8 and restarts the recovery era.
Losses of packets sent before entering recovery do not cause a new reaction, but they are
counted when deciding whether the losses were spurious (see {{spurious-losses}}).
Excess delays are congestion events if they are measured on packets sent during
the previous probe or push (see {{delay-signal}}).

Rate increases are detected if the previous state was Probing, 
and if acknowledgements received during recovery
reflect a successful "probe" during the Probing phase, that is if the
probing did not trigger any congestion event
and if the data rate did increase.

If a succesful probing was detected, C4 immediately enters the Pushing state.

The growth is also evaluated if the previous state was Pushing. The packets sent at the end of the push
are acknowledged during recovery, and the nominal rate may still increase. If at the end of recovery
the nominal rate is at least 17/16th of its value before the push, there may be more
capacity available, even if the push was not efficient enough to move to the Initial state. C4 then
enters the Pushing state again. If that second push results in the same increase, C4 re-enters
the Initial state.

There is one exception to these rules. If CE marks were received when entering recovery
or during recovery, the queue at the bottleneck is full, even if the rate grew. C4 then
does not push again: it resets the probe level to its default value and enters Cruising
(see {{c4-cruising}}).

C4 re-enters "Initial" at the end of the recovery period if 
high jitter requires restarting the Initial phase (see
{{restart-high-jitter}}). Otherwise, C4 enters cruising.

Receiving of a congestion signal during the Initial phase does not
cause a change in the `nominal_rate` or `nominal_max_RTT`.

### Restarting Initial if High Jitter {#restart-high-jitter}

The "nominal max RTT" is not updated during the Initial phase,
because excessive queues can happen, and incorporating these queues
in the nominal max RTT would create an undesirable feedback loop.
This can lead to underestimation of the "nominal
rate" if the flow is operating on a path with high jitter.

C4 will reenter the "initial" phase if
high jitter is detected for the flow. The high jitter
is detected after updating the "nominal max RTT" at the
end of the recovery era, if:

~~~
running_min_rtt < nominal_max_rtt*2/5
~~~

To avoid spurious r-entry, 
this re-entry of the initial phase should only happen if
at least 1 second has elapsed since the end of the recovery phase
that followed the previous initial phase. It should also not happen after a
reaction to a drop of the path capacity, until the nominal rate grows again,
because the high RTT is then caused by the queue, not by jitter, see {{capacity-drop}}.

## Cruising state {#c4-cruising}

The Cruising state is entered from the Recovery state. 
The coefficient `alpha_current` is set to 1.

C4 will transition from Cruising state to Probing state
after 2 eras.

C4 will transition to Recovery before that if
a loss or ECN congestion signal is received before transition to Probing.
Delay signals are ignored in that state, see {{delay-signal}},
unless they are combined with low rate measurements, see {{capacity-drop}}.

## Probing state {#c4-probing}

The probing state is entered from the Cruising state.

The coefficient `alpha_current` is set to 17/16, unless ECN-CE
marks have been received during the previous recovery, in which case it is set to 33/32.
The presence of ECN/CE means that an
on path router is implementing active queue management with ECN marking,
which keeps the queues short.

C4 exits the probing state after one era, or if a congestion
signal is received before that.

## Pushing state {#c4-pushing}

The pushing state is entered from the Recovery state if a previous
probing or pushing was successful, as stated in {{c4-recovery}}. 

The coefficient `alpha_current` is set to 5/4, and C4 remembers
the current value of the nominal rate as `rate_before_push`.

The pushing phase lasts for two eras, unless C4 finds out before that
that the push is not effective. During the first
era, acknowledgements correspond to packets sent during the recovery
phase, which cannot show a rate increase. C4 does not draw any conclusion from them,
and keeps sending at 5/4th of the nominal rate.

The acknowledgements received during the second era correspond to packets
sent during the push. The nominal rate is measured over about one RTT, so the effect of
the push appears progressively: the growth expected from the push increases from zero at the beginning of
the second era to 1/4 one RTT later. After each
acknowledgement, C4 computes the "efficiency" of the push as the ratio between the growth observed and
the growth expected at that time:

~~~
ramp = min(1, (current_time - second_era_start) / smoothed_rtt)
growth = max(0, nominal_rate - rate_before_push) / rate_before_push
if ramp == 0:
    efficiency = 1
else:
    efficiency = min(1, growth / (ramp/4))
~~~

As in the Initial state, C4 divides the second era in quarter-RTT intervals. At the end of each interval,
it stores the nominal rate and the coefficient `alpha_current` in the history
described in {{initial-growth}}, and updates three variables: `alpha_current`;
`push_no_growth`, which measures the evidence that
the push is not causing growth; and `push_total`, which measures the amount of data
sent above the nominal rate since the beginning of the push, as a fraction of the data sent in one RTT. At the beginning of the second era,
`push_no_growth` is set to 0, `push_total` is set to 1/4, the amount pushed during the first era,
and all the entries in the history are set to the current nominal rate and a coefficient of 5/4.

~~~
push_total = push_total + (alpha_current - 1)/4
if the interval was not application limited:
    push_no_growth = (push_no_growth + 1) * (1 - efficiency)
    alpha_current = 17/16 + (5/4 - 17/16) * efficiency^2
else:
    push_no_growth = 0
~~~

The evaluation of "application limited" for an interval is specified in {{initial-growth}}.

C4 exits the Pushing state in three cases:

* if the second era ends and the efficiency is at least 3/4, the push was successful.
  C4 enters the Initial state, as specified in {{initial-after-push}}.
* if the second era ends and the efficiency is lower than 3/4, C4 enters Recovery.
* if `push_no_growth` reaches 3/2, C4 enters Recovery
  without waiting for the end of the second era. If the nominal rate does not grow at all,
  that happens after two intervals, i.e., about half an RTT.

When entering Recovery in the last two cases, C4 adds to the backlog (see {{draining}}) the part
of the push that was not delivered:

~~~
backlog = backlog + (1 - efficiency) * push_total
~~~

Pushing for two eras gives C4 the time to find out whether more capacity is available. Slowing down
as soon as the growth is lower than expected limits the queues created when there is none, or when that
capacity is used by competing connections.

C4 also exits the pushing state if a congestion
signal is received. In an exception to
standard congestion processing, the reduction in `nominal_rate` and
`nominal_max_RTT` are not applied if the congestion signal
is tied to a packet sent during the Pushing state.
The push is not added to the backlog in that case.

# Handling of congestion signals {#congestion-response}

C4 responds to congestion events by reducing the nominal rate, and
in some condition also reducing the nominal max RTT. C4 monitors
3 types of congestion events:

1. Excessive increase of measured RTT,
2. Excessive rate of packet losses (but not mere Probe Time Out, see {{no-pto}}),
3. ECN/CE marks

C4 monitors successive RTT measurements and compare them to
a reference value, defined as the sum of the "nominal max rtt"
and a "delay threshold". C4 monitors the arrival of packet losses
and computes a loss rate, and compares it to a
"loss threshold". When the path supports ECN, C4 treats
the arrival of ECN/CE marks as a congestion signal. The reduction of the nominal rate after
a congestion event depends on the sensitivity coefficient defined in {{sensitivity}}.

## Variable Sensitivity {#sensitivity}

The reduction of the nominal rate after a congestion event is
function of the "sensitivity" coefficient,
which increases with the nominal rate of the flow. Flows
operating at a low data rate have a low sensitivity coefficient
and back off less than flows operating
at a higher rate. If multiple flows share the same bottleneck and
receive the same congestion signals,
the flows with higher data rate will give back a larger fraction of their rate. This will
drive these flows towards sharing the available resource evenly.

The sensitivity coefficient varies from 0 to 1, as a function of the logarithm of
the nominal rate:

~~~
rate_min = 64,000 B/s        # 512 kbps
rate_max = 12,500,000 B/s    # 100 Mbps

if nominal_rate <= rate_min:
    sensitivity = 0
else if nominal_rate >= rate_max:
    sensitivity = 1
else:
    sensitivity = log(nominal_rate/rate_min) / log(rate_max/rate_min)
~~~

The logarithm does not need to be very precise. Implementations
can for example use a linear interpolation between powers of 2.

The sensitivity coefficient does not affect the detection of congestion:
the delay and loss thresholds are the same for all flows. It is used in {{rate-reduction}}.

## Detecting Excessive Delays {#delay-signal}

The delay threshold is function of the nominal max RTT:

~~~
    delay_threshold = min(25ms, nominal_max_rtt/16)
~~~

A delay congestion signal is detected if:

~~~
    rtt_sample > nominal_max_rtt + delay_threshold
~~~

Delay signals are only considered for packets sent faster than the nominal rate,
in the Probing and Pushing states, as well as Initial under the conditions specified in {{c4-initial}} and {{initial-seeded}}.
Such packets may be acknowledged during the following Recovery: their excess delay is then
handled as a congestion event received during Recovery (see {{c4-recovery}}).

Delay signals are ignored for packets sent in the Cruising or Recovery states, i.e., when
C4 was sending at or below the nominal rate. In this case, the larger RTT is used to
update the nominal max RTT, as specified in {{nominal-max-rtt}}.

## Detecting Excessive Losses {#loss-signal}

C4 computes a loss rate over a window composed of the current era and the previous era:

~~~
nb_lost = number of packets sent in these two eras and declared lost
nb_sent = number of packets sent in these two eras
loss_rate = nb_lost / max(nb_sent, 64)
~~~

The loss rate is evaluated each time a packet is declared lost. Losses of packets sent before the
beginning of the window are ignored. The minimum value of 64
ensures that the loss of a single packet is never treated as
a congestion signal. If a packet declared lost is acknowledged later, the
loss was spurious, and that packet is removed from `nb_lost`.
Losses detected solely based on timer are not counted (see {{no-pto}}), and
are thus not removed either.

A loss signal is detected if the loss rate is larger than 2%.
In that case, the coefficient `beta` is set to 1/4.

The window is cleared when entering the Initial state and when exiting the Recovery state, so that
losses caused by a previous sending rate are not counted against the new one.

### Do not react to Probe Time Out {#no-pto}

QUIC normally detect losses by observing gaps in the sequences of acknowledged
packet. That's a robust signal. QUIC will also inject "Probe time out"
packets if the PTO timeout elapses before the last sent packet has not been acknowledged.
This is not a robust congestion signal, because delay jitter may also cause
PTO timeouts. When testing in "high jitter" conditions, we realized that we should
not change the state of C4 for losses detected solely based on timer, and
only react to those losses that are detected by gaps in acknowledgements.

## Detecting CE Marks {#process-ecn}

C4 marks its packets as ECN/ECT(0). C4 reacts to
CE marks as it would to packet losses, as required by {{RFC3168}}.

C4 processes the ECN counts in samples of at least 16 packets. Flows sending at a low rate
may receive acknowledgements that only cover one or two packets, and grouping the counts in
samples avoids reacting several times to marks received in quick succession. The sample
is updated as follows:

~~~
delta_ce = increase in the reported CE marks
delta_ect = increase in the reported ECT(0) and ECT(1) marks

if delta_ce + delta_ect >= 16:
    if delta_ce > 0:
        report congestion
    start a new sample
~~~

Congestion detection causes C4 to enter recovery. The sample
is restarted when entering the Initial state and on exit of recovery,
and the marks received before that are forgotten.

## Applying congestion signals

On congestion signal, if C4 was not in recovery state, it
will enter recovery.

As stated in {{c4-initial}} and {{c4-pushing}}, detecting
a congestion in the Initial, Probing or Pushing state does not cause
a change in the `nominal_rate` or `nominal_max_RTT`, because
the pacing rate in these states is larger than the
`nominal_rate`, including when the Initial state was entered with a seed (see {{initial-seeded}}).
Rate reduction only happens if recovery
was entered from the Cruising state.

### Rate Reduction on Congestion {#rate-reduction}

On entering recovery from one of these states, C4 reduces the
`nominal_rate` by the factor "beta"
corresponding to the congestion signal:

~~~
    nominal_rate = (1-beta)*nominal_rate
~~~

The coefficient `beta` differs depending on the nature of the congestion
signal. For packet losses, it is set to `1/4`, similar to the
value used in Cubic. 

For delay based losses, it is proportional to the
difference between the measured RTT and the target RTT divided by
the acceptable margin, capped to `1/4`:

~~~
    beta = min(1/4,
              (rtt_sample - (nominal_max_rtt + delay_threshold)/
               delay_threshold))
~~~

If the signal is caused by ECN/CE marks, `beta` is set to `1/4`, as for packet losses.

In all cases, `beta` is then scaled as a function of the sensitivity
(see {{sensitivity}}) before being applied. The fastest flows use the full value, and the slowest
flows half of it:

~~~
    beta = beta * (1 + sensitivity)/2
~~~

If the signal was caused by packet losses, the nominal max RTT is reduced
by the same factor:

~~~
    nominal_max_rtt = (1-beta)*nominal_max_rtt
~~~

### Undoing the reaction to spurious losses {#spurious-losses}

Some networks deliver packets out of order, for example if a router spreads the load over
several paths of different lengths. The transport may declare the late packets lost,
and only find out that these losses were spurious when the packets are acknowledged. If more than 2%
of the packets are late, C4 sees a loss signal although there is no congestion. Without a correction,
C4 would reduce the nominal rate again and again.

When C4 enters Recovery because of a loss signal, it remembers the previous values, before applying
any reduction:

~~~
undo_rate = nominal_rate
undo_max_rtt = nominal_max_rtt
~~~

During Recovery, C4 updates the loss rate each time a loss is found to be spurious, as specified in {{loss-signal}}.
The window then covers the packets sent during that Recovery and during the era before it.
If the updated loss rate is not larger than 2%, the
remaining losses do not indicate congestion, and C4 undoes the reaction:

~~~
nominal_rate = max(nominal_rate, undo_rate)
nominal_max_rtt = max(nominal_max_rtt, undo_max_rtt)
~~~

C4 then remains in Recovery until the end of the era, but as if no congestion signal was received: the rate estimates
update the nominal rate without a cap (see {{nominal-rate}}), and that Recovery is not counted
in the number of successive congestion events (see {{persistent-congestion}}), unless
another congestion signal is received.

The remembered values are forgotten once the reaction is undone, and at the end of the Recovery. They are also forgotten if CE marks or excess delays
are detected during that Recovery, because these signals confirm the congestion.

The exit from the Initial state after a loss signal is not undone.

### Reaction to persistent congestion {#persistent-congestion}

C4 makes a distinction between intermittent congestion, which is handled
by reducing the nominal rate as specified in {{rate-reduction}}, and
persistent congestion, which is detected if 2 congestion events
appear in rapid succession.

C4 handles two variables to manage the reaction to persistent congestion:
the number of successive congestion events and the "recent maximum rate":

- The number of successive congestion events is managed upon exiting
  a recovery era. It is reset to zero if no congestion signal was received
  upon entering that era or during that era, and is incremented by 1 otherwise.

- The "recent maximum rate" is the maximum rate measurement observed since
  the end of the previous recovery period, i.e., the recovery period that
  preceded the current one.

If the number of successive congestion events is larger than 1, C4 will
check if at least one rate measurement has been received since the end
of the previous recovery period, i.e, if the "recent maximum rate" is larger
than 0. If so, C4 will reset
the "nominal rate" to the "recent maximum rate".

### Persistent congestion declared by the transport {#transport-persistent-congestion}

The QUIC transport declares "persistent congestion" when all packets
sent during a long interval are lost, see {{Section 7.6 of RFC9002}}. This typically happens when the path
was interrupted. The nominal rate may still be valid after the interruption, but it
needs to be verified. The interruption also
lasted long enough to drain the queues created by C4.

If the nominal rate is known, C4 clears the backlog, the loss window and the ECN state, and
enters the Initial state with the seed values (see {{initial-seeded}}):

~~~
seed_rate = nominal_rate
seed_cwnd = nominal_rate * nominal_max_rtt
~~~

If persistent congestion is declared during the Initial state, the nominal max RTT is first set to
the smoothed RTT, because its initial value may be much larger than the actual RTT.

## Reacting to sudden capacity drops {#capacity-drop}

If the capacity of the path drops suddenly and the bottleneck has a large buffer, there may
be no packet loss and no CE mark. C4 would only see larger RTTs, which are
ignored in the Cruising state, and lower rate measurements,
which do not reduce the nominal rate. C4 detects these drops by looking
at the RTT and at the measured rate together.

### Detection

An acknowledgement is a sign of a capacity drop if all these conditions are true:

~~~
rtt_sample > nominal_max_rtt + delay_threshold
rate_estimate < nominal_rate/2
send_delay < rtt_sample*4/5 or bytes_in_transit + 2*MTU >= cwnd
~~~

In which `rate_estimate` and `send_delay` are specified in {{nominal-rate}}. The last condition verifies that
the low rate is caused by the network. An application limited
sender also gets low rate measurements, but its packets are acknowledged as fast as they are
sent. The acknowledgements of packets sent before the last
reaction to a capacity drop are never signs of a new drop.

C4 reacts if all the acknowledgements received during one nominal max RTT are signs of a capacity drop.
A single acknowledgement that does not meet the conditions restarts the test. A
few packets delayed by jitter are thus not mistaken for a drop.
The test is not performed in the Initial and Recovery states, or if the smoothed RTT is not larger than 1 ms.
While the test is in progress, C4 does not end the current era, and thus does not update the nominal max RTT.

### Reaction

When a capacity drop is detected, C4 enters Recovery, after setting:

~~~
saved_rate = nominal_rate
undo_rtt = max(rtt_sample*7/8,
               3*nominal_max_rtt + 4*MTU/rate_estimate)
nominal_rate = rate_estimate
recent_maximum_rate = rate_estimate
peak_rate = 0
backlog = 1
~~~

The nominal rate is set to the last measurement, not to the highest one received during the test,
because older measurements may include packets delivered before the drop. If the last
measurement is too low, the ones received during Recovery will
increase the nominal rate, as no congestion signal was received. The probe level
is reset to its default value.

This is not a congestion event. The coefficient `beta` is not applied, and the event is not counted in
the number of successive congestion events (see {{persistent-congestion}}).

The queue caused by the drop will take some time to drain. Until then, the RTT remains high. The RTT samples
of packets sent before the reaction are not used to update the nominal max RTT. C4 also
does not reenter the Initial state because of high jitter (see {{restart-high-jitter}}) until one of these events happens:
the nominal rate has grown at the end of a Recovery, the reaction is undone, or C4 enters the Initial state for another reason.

### Undoing the reaction

The same signs may appear if the path suddenly becomes longer instead of slower: the RTT increases,
and the rate measurements remain low until the congestion window is adapted to the
new RTT. C4 can only tell the difference after draining the queue. If
the path became slower, the RTT comes back close to its previous value. If it became
longer, the RTT remains high.

C4 waits until the bytes in transit are lower than or equal to CWND, and then until a packet sent after that
is acknowledged. At that point:

~~~
if rtt_sample > undo_rtt and saved_rate > nominal_rate:
    # the path became longer
    nominal_rate = saved_rate
    recent_maximum_rate = saved_rate
    nominal_max_rtt = max(nominal_max_rtt, rtt_sample)
~~~

In both cases, the `saved_rate` is then forgotten. It is also
forgotten if a congestion signal caused by packet losses or CE marks is received before that, because
these signals confirm that the capacity did drop.

## Trimming an overestimated nominal rate {#trimming}

Despite taking precautions to make the rate estimation reliable, there
are bound to be mistakes, and the nominal rate may be a little too high.
This will cause the slow building of queues, and a slow increase of
the RTT, until the network queues eventually fill up and a congestion
signal is received.

C4 avoids the slow building of queues by "trimming" the nominal RTT
before exiting the recovery phase, if:

* The nominal data rate did not grow during the previous cycle,
* No congestion was notified, and,
* The connection was not application limited during the pushing phase.

If those conditions are all verified, the "nominal rate" is set to the
maximum the "maximum rate" for this cycle and for the previous
non-application-limited cycle.

## Draining the standing queues {#draining}

Queues may build up if C4 has been sending data at a rate higher than the actual path
capacity, and if the number of bytes in transit is higher than the bandwidth
delay product. This can happen during an Initial phase, during a Pushing phase,
or if the path RTT is reduced. C4 manages these events using two variables,
the "backlog" fraction and the "draining needed" flag.

The backlog fraction is initialized to zero. Upon exit of the Initial phase, it
is set to the value of `initial_backlog` (see {{initial-growth}}), capped to 1 (100%).
If C4 enters Recovery after the Pushing phase without a congestion signal, the backlog fraction is incremented by the part
of the push that was not delivered, see {{c4-pushing}}.
The backlog is set to 1 after a sudden drop of the path capacity, see {{capacity-drop}}.
The "draining needed" flag is set if the RTT is reduced.

Upon entering the recovery phase, the coefficient "alpha" is set
to:

- 15/16 if the backlog value is lower or equal to 1/16th
- else, 7/8th if the backlog value is lower or equal to 1/8th
- else, 3/4th.

Upon exiting the recovery phase, the backlog fraction is reduced by
(1 - alpha), or set to zero if the backlog is less than (1 - alpha).

# Path changes {#path-changes}

When the connection moves to a new path, the nominal rate and the nominal max RTT
of the old path are not valid anymore. C4 resets its state, and enters the Initial
state with the default CWND.

In some cases, the transport discovers later that the change was spurious, for example if it was
caused by a few packets received from an unexpected address, and the connection moves back
to the previous path. C4 thus remembers the nominal rate, nominal max RTT, running min RTT
and recent maximum rate that were in use before the reset. If the change was
spurious and C4 was not in the Initial state before the reset, these values are restored and C4 enters the
Cruising state. If it was in the Initial state, C4 restarts that state with the CWND in use before the reset.

# Implementation considerations

Implementing C4 ought to be straightforward, but developers need to pay
attention to measurement of data rates and to pacing issues when the
CPU load is high.

## Rate measurement should be conservative

The standard algorithm for rate measurement is to consider the amount
of data acknowledged in an interval of time, and divide that amount
by the duration of the interval. This algorithm can result in
over-estimates of the rate in presence of data jitter. These
excessive estimates could cause C4 to set a nominal rate higher
than the network path bandwidth, resulting in queue build-up and
excessive delays.

There are two known ways to reduce the effect of jitter: filter out
measurements in which the data rate measured through acknowledgements
is larger than the send rate; and, make sure that the measurement
interval are long enough so jitter only has a small influence. Cautious
implementations should use both strategies.

## Pacing and CPU load

C4 relies on pacing during to avoid sending data too fast.
Pacing is often implemented
using a "leaky bucket" algorithm, which refills the bucket at the
pacing rate, allows transmission as long as there are enough tokens
in the bucket, and forces transmission to wait when all tokens are
consumed. The wait time is computed based on the pacing rate
and the number of desired tokens, and is implemented using
operating system commands such as `select()`, `poll()`,
`epoll()` or `sleep()`. In high CPU load conditions, we observe
that these commands often return after more than the specified
wait time, resulting in a lower sending rate than the desired
pacing rate.

This phenomenom is particularly visible in low-latency paths.
The generic solution would probably be to estimate how much slower
the actual pacing is compared to the desired rate, and increase the
programmed pacing rate by a value proportional to these measurements.
This generic solution is not yet specified. In between, implementations
had success with a simple fix: increase the pacing rate 3/64th in
"cruising" state when the RTT is less than 1ms. This definitely
improved performance in low-latency environment, in particular
loopback interfaces.

## Nominal max RTT on low latency links

When doing tests on low latency links, we observed on some systems
a lot of measurement jitter. The measured RTT is the sum of the
actual RTT and some system wakeup delay, which can vary between a
few microseconds and maybe 1 millisecond. The default algorithm
will adapt the nominal RTT after each roundtrip, which can lead
to excessively low values, causing a slowdown of the transmission.
A solution is to set a "floor" value to the nominal max RTT,
updating it to the maximum of the measured value and the floor.
Setting the floor value to 1ms did improve performance.

# Security Considerations

We do not believe that C4 introduce new security issues. Or maybe there are,
such as what happen if applications can be fooled in going to fast and
overwhelming the network, or going too slow and underwhelming the application.
Discuss!

# IANA Considerations

This document has no IANA actions.

--- back

# Acknowledgments
{:numbered="false"}

TODO acknowledge.

# Changes since previous versions
{:numbered="false"}

This section should be deleted before publication as an RFC

## Changes since draft-huitema-ccwg-c4-spec-05
{:numbered="false"}

* during the Initial phase, set the pacing rate as a function of the growth
  of the nominal rate, and exit after about one RTT without growth, see {{initial-growth}}
* set the backlog after the Initial phase to an estimate of the data pushed but
  not delivered, instead of one full RTT
* on exit of the Initial phase, do not set the nominal max RTT to a value larger than
  the measured RTT, which could happen if the connection was application limited
* compute the sensitivity from the logarithm of the nominal rate, and use it to scale the rate
  reduction instead of the detection thresholds, see {{sensitivity}} and {{rate-reduction}}
* push for two eras, evaluate the growth four times per RTT during the second era, slow down or stop pushing
  if the rate does not grow, and set the backlog after the push to an estimate of the data pushed but not delivered,
  see {{c4-pushing}}
* after a successful push, enter the Initial state and increase the pacing rate progressively, see {{initial-after-push}}
* specify that C4 can push again after the recovery that follows a push, as already done in the implementation, see {{c4-recovery}}
* use fixed thresholds for delay (1/16th of nominal max RTT) and loss (2%)
* consider delay signals only for packets sent faster than the nominal rate, including
  when these packets are acknowledged during Recovery, see {{delay-signal}}
* after a congestion signal in a probe or push, or in the Recovery that follows,
  update the nominal rate with rate estimates capped at the pacing rate of the push reduced
  by beta, instead of ignoring them, see {{nominal-rate}}
* do not push again after a Recovery in which CE marks were received, see {{c4-recovery}}
* compute the loss rate over two eras instead of averaging it for each packet
* mark packets as ECT(0) instead of ECT(1), and react to CE marks as to packet losses,
  instead of comparing the rate of CE marks to a threshold, see {{process-ecn}}
* process ECN counts in samples of at least 16 packets
* exit an Initial state entered after a push on CE marks, as on losses, see {{c4-initial}}
* replace the Resuming state by an Initial state entered with 80% of the remembered values,
  pushing 5/4th above that seed and measuring the growth against it. The seed sets the pacing rate
  and CWND until a rate measurement verifies it, but does not update the nominal rate.
  Until then, the pacing coefficient stays at 5/4, and delay signals only drop the seed
  after eras without growth. Application limited senders exit that state, see {{initial-seeded}}
* enter the Initial state with a seed if the transport declares persistent congestion
* do not count as "no growth" the eras and intervals during which the sender was blocked by
  flow control, see {{initial-growth}}
* set a floor of 2 packets per RTT for the pacing rate
* detect and react to sudden drops of the path capacity that do not cause losses or CE marks, see {{capacity-drop}}
* if the sender is application limited, use the peak rate to set the pacing rate and CWND, see {{app-limited-peak}}
* undo the reaction to packet losses if they are found to be spurious, for example because packets were
  delivered out of order, see {{spurious-losses}}
* specify the reset after path changes, and the recovery from spurious changes, see {{path-changes}}
* align the text with the implementation: congestion events received during recovery, initial value of the nominal max RTT,
  and use of the peak rate during the Initial phase
* fix a typo in the pseudocode for updating the nominal rate: the comparison was
  reversed (the implementation was correct)

## Changes since draft-huitema-ccwg-c4-spec-04
{:numbered="false"}

* trimming of the nominal rate if it does not increase for the cycle
* draining of the network queues and managing backlog
* make sure that C4 does not stall in bad wifi conditions

## Changes since draft-huitema-ccwg-c4-spec-03
{:numbered="false"}

Introduce a minimum pacing rate during the initial phase.

## Changes since draft-huitema-ccwg-c4-spec-02
{:numbered="false"}

Added a "resuming" state for implementing the "careful resume"
algorithm.

Separate "probing" state, which lasts just one RTT before
success is evaluated, and a more aggressive "pushing" state,
which lasts until rate measurements stop growing. This replaces
the use of "probe level" introduced in draft-02.

Added a faster "reaction to persistent congestion".

## Changes since draft-huitema-ccwg-c4-spec-01
{:numbered="false"}

Revised the description of the initial state do derive the CWIN
from a Reno like algorithm, avoiding the need to estimate max RTT
during the initial startup.

Introduces a "probe level" with progressively increasing rates of
probing as previous trials succeed.

Added implementation considerations.

## Changes since draft-huitema-ccwg-c4-spec-00
{:numbered="false"}

Rewrote the description of the Initial state in {{c4-initial}}
to remove dependency on nominal max RTT.

Added the specification of reaction to ECN in {{process-ecn}}
and in {{rate-reduction}}. Update section {{c4-pushing}} to
modulate pushing rate based on observed rate of ECN/CE marks.

Added the RTT margin consideration in {{set_pace}}, and 
changed the computation of the "quantum" from:

~~~
quantum = max ( min (cwnd / 4, 64KB), 2*MTU)
~~~

to:

~~~
quantum = max ( min (pacing_rate*4_milliseconds, 64KB), 2*MTU)
~~~

The old formula caused long bursts of packets that would
trigger packet drops or ECN/CE marking by active queue management
algorithms.






