---
title: "Testing of Christian's Congestion Control Code (C4)"
abbrev: "C4 Tests"
category: info

docname: draft-huitema-ccwg-c4-test-latest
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
informative:
   RFC9000:
   I-D.ietf-moq-transport:
   RFC9959:
   RFC9743:

   Picoquic:
    target: https://https://github.com/private-octopus/picoquic
    title: "Picoquic"
    date: "2025"
    seriesinfo: "GitHub Repository"
    author:
    -
      ins: C. Huitema

   Picoquic_ns:
    target: https://https://github.com/private-octopus/picoquic_ns
    title: "Picoquic Network Simulator"
    date: "2025"
    seriesinfo: "GitHub Repository"
    author:
    -
      ins: C. Huitema

   MediaTransportsIndex:
    target: https://labs.livetok.io/media-transports-index
    title: "Media Transports Index"
    date: "2026"
    author:
    -
      org: LiveTok

   G107:
    target: https://www.itu.int/rec/T-REC-G.107
    title: "The E-model: a computational model for use in transmission planning"
    seriesinfo: "ITU-T Recommendation G.107"
    date: "2015"
    author:
    -
      org: ITU-T
   
--- abstract

Christian's Congestion Control Code is a new congestion control
algorithm designed to support Real-Time applications such as
Media over QUIC. It is designed to drive towards low delays,
with good support for the "application limited" behavior
frequently found when using variable rate encoding, and
with fast reaction to congestion to avoid the "priority
inversion" happening when congestion control overestimates
the available capacity. The design was validated by
series of simulations, and also by initial deployments
in control networks. We describe here these simulations and
tests.

--- middle

# Introduction

Christian's Congestion Control Code (C4) is a new congestion control
algorithm designed to support Real-Time multimedia applications, specifically
multimedia applications using QUIC {{RFC9000}} and the Media
over QUIC transport {{I-D.ietf-moq-transport}}. The design was validated by
series of simulations, and also by initial deployments
in control networks. We describe here these simulations (see {{simulations}}),
the simulation results for each of the test cases (see {{results}}),
and the live networking tests (see {{live-tests}}).

# Tests and metrics

For each simulation scenario, we measure up to 5 different metrics:

* The average execution time,defined as the simulated time
  necessary to execute the scenario, which we express as two numbers:

  - the average execution time of all the simulations for the scenario,
  - and, the top 90th percentile of that time.

* The RTT observed during the connection, which we express as two numbers:

  - the average RTT value for all RTT measurements, measured for
    each simulation and averaged over all simulation.
  - and, the top 90th percentile over all tests of the sum of the average RTT
    for a connection and the standard deviation of the RTT for that
    connection.

* The load factor, defined as the share of the bandwidth used
  by the "main" connection over the period when the two connections
  compete, or, if there is only one connection, over the duration of
  the connection. We monitor:

  - the average of the load factor over all simulations for the scenario,
  - and, the top 90th percentile of that load factor.

* The frame latency, defined as the average time delay between the
  moment a media frame is scheduled and its arrival at the receiver.
  We monitor:

  - the average value of the average frame latency per connection,
  - the top 90th percentile of the max frame latency per connection.

* The estimated media quality, a score between 1 (bad) and 5 (excellent)
  computed from the delivery times of the media frames, as explained
  in {{media-quality}}. We monitor:

  - the average score over all simulations for the scenario,
  - the 10th percentile of the score, i.e., the score of the worst 10% of simulations,
  - and, the averages of the main components of the score: audio quality,
    video quality and lip synchronization.

The 5 different metrics and their variants do not make sense for
all scenarios:

  - we monitor the execution time for all scenarios except the media
    scenarios, for which the execution time is fixed by the scenario.
  
  - we monitor the RTT for all scenarios except the media
    scenarios, for which the frame latency provides better information.
  
  - for the media transmission tests, we only monitor the frame latency
    and the estimated media quality; we do not monitor them for the other
    test scenarios.
  
  - we only monitor the load factor for scenarios that involve multiple
    competing connections.
 
We do not try to assign fixed target values for the different scenarios.
Instead, we run three variants for each test: one in which the "main"
connection uses C4, one in which it uses BBR, and one in which it uses
Cubic. We want C4 to demonstrate that it is "better" than BBR and Cubic
for a majority of the scenarios. Depending on the scenario, we may
discuss whether better means a shorter execution time, a shorter
RTT, a load factor in the acceptable range, or a shorter frame latency.
When C4 does not provde the best results, we want to ensure that it
is not worse than both BBR and Cubic, and that the difference to the
best scenarios are reasonably small.

# Description of simulation tests  {#simulations}

We test the design by running a series of simulations, which cover:

* reaction to network events

* competition with other congestion control algorithms

* handling of buffer bloat

* handling of high jitter environments

* handling of multimedia applications

* handling of ECN

We are running the tests using the picoquic network simulator {{Picoquic_ns}}.
The simulator embeds the picoquic implementation of QUIC {{Picoquic}}.
Picoquic itself comes with support for a variety of congestion control
protocols, including Cubic and BBR. We added an implementation of C4.

That implementation is designed so that the same code can be used
in execution over the network and in simulations, the main difference being
a replacement of the socket API by a simulation API. When running in
simulation, the code runs in "virtual time", with a virtual clock driven
by simulation events such as arrival and departure of packets from
simulated queues. With the virtual clock mechanism, we can simulate
in a fraction of a second a connection that would last 10 seconds in "real time".

## Reaction to network events

The first series of simulation test how C4 behaves in simple scenarios
when it is the sole user of a link. The list of test includes:

* a 20Mbps connection,
* a 200Mbps connection,
* a geostationary satellite connection, with and without packet losses,
* a sudden increase in path capacity, i.e. "low and up"
* a series of increases in path capacity, i.e. a "staircase"
* a sudden increase in path capacity on a path with a long RTT, i.e. "up long RTT"
* a series of short increases in path capacity that do not last, i.e. "false up"
* a sudden decrese in path capacity followed by a return to normal, i.e. "drop and back"
* a sudden drop to 0 of path capacity for 2 seconds, i.e. a "black hole"
* a sudden increase in path latency, from "short" to "long"

### Simulation of a simple 20Mbps connection (alone)

This scenario simulates a 10MB download over a 20 Mbps link,
with an 80ms RTT, and a bottlneck buffer capacity corresponding
to 1 BDP.

In a typical simulation, we see a initial phase complete in less
than 800ms, followed by a recovery phase in which the
transmission rate stabilizes to the line rate. After that,
the RTT remains very close to the path RTT, except for
periodic small bumps during the "push" transitions.

### Simulation of a simple 200Mbps connection (alone_200)

This scenario simulates a 20MB download over a 200 Mbps link,
with a 40ms RTT, and a bottleneck buffer capacity corresponding
to 1 BDP.

This short test shows that the initial phase correctly discover
the path capacity, and that the transmission operates at
the expected rate after that.

### Simulation of a simple 1.5Mbps connection (alone_1_5M)

This scenario simulates a 4MB download over a 1.5 Mbps link,
with a 40ms RTT, and a bottleneck buffer capacity corresponding
to 1.25 BDP.

This short test shows that the initial phase correctly discover
the path capacity, and that the transmission operates at
the expected rate after that.

### Simulation of a simple 512kbps connection (alone_512k)

This scenario simulates a 1MB download over a 512 kbps link,
with a 34ms RTT, and a bottleneck buffer capacity corresponding
to 50ms of transmission.

This short test shows that the initial phase correctly discover
the path capacity, and that the transmission operates at
the expected rate after that.

### Low and up

The "low and up" scenario simulates a sudden increase in the
capacity of the path. At the beginning of the simulation,
the simulated bandwidth is set at 5 Mbps. It increases to
10 Mbps after 2.5 seconds. The RTT remains constant at
100ms.

The goal of the test is to verify that C4 promptly
discovers the increase in bandwidth, and
increases the transmission rate.

### Staircase (staircase)

The "staircase" scenario simulates a series of increases in the
capacity of the path, during a 45MB download. At the beginning of the simulation,
the simulated bandwidth is set at 10 Mbps. It increases by about 30%
every 2 seconds, until it reaches 82 Mbps after 16 seconds.
The RTT remains constant at 80ms, and the bottleneck
buffer can hold 80ms of traffic.

The goal of the test is to verify that C4 can follow repeated
increases in bandwidth. Each increase is only slightly larger than
the 25% increase in pacing rate used when pushing, so the test
exercises the transitions between the cruising, pushing
and initial states. The results should be assessed by looking at the
packet loss rate as well as the completion time, because reacting too strongly
to the increases causes packet losses.

### Up with a long RTT (up_long_rtt)

The "up long RTT" scenario simulates a sudden increase in the
capacity of a path with a long RTT, during a 40MB download.
At the beginning of the simulation,
the simulated bandwidth is set at 10 Mbps. It increases to
30 Mbps after 5 seconds. The RTT remains constant at
300ms, and the bottleneck buffer can hold 300ms of traffic.

The goal of the test is to verify that C4 discovers the increase
in a reasonable time, even if the RTT is long and each
era takes more time. An algorithm that waits several RTTs before
reacting, or grows slowly, will take much longer to
complete the download.

### False up (false_up)

The "false up" scenario simulates a series of increases in the
capacity of the path that do not last, during a 20MB download. The simulated
bandwidth is set at 20 Mbps, but increases to 40 Mbps for
300ms every 1.5 seconds. After six such increases, it remains
at 20 Mbps. The RTT remains constant at
80ms, and the bottleneck buffer can hold 80ms of traffic.

The goal of the test is to verify the behavior of C4 when
it discovers an increase in bandwidth and that increase
disappears a few RTTs later. The other scenarios favor
algorithms that increase their sending rate quickly. This one
shows the cost of doing so: the sending rate is too high when the
bandwidth returns to normal, which causes queues and packet losses.

### Drop and back

The "drop and back" scenario simulates a sudden decrease in the
capacity of the path, followed by return to normal.
At the beginning of the simulation,
the simulated bandwidth is set at 10 Mbps. It decreases
to 5 Mbps after 1.5 second, then returns to 10 Mbps
after 2 seconds. The RTT remains constant at
100ms.

The goal of the test is to verify that C4 adapts
promptly to changes in the available bandwidth on a
path.

### Black Hole

The "black hole" scenario simulates a sudden decrease in the
capacity of the path, followed by return to normal.
At the beginning of the simulation,
the simulated bandwidth is set at . After 2 seconds,
the path capacity is set to 0, and is restored to normal
2 seconds later. The RTT remains constant at
70ms.

The goal of the test is to verify that C4 recovers
promptly after a short suspension of the path.

### Short and long

The "short and long" scenario simulates a sudden increase in the
latency of the path.
At the beginning of the simulation,
the simulated RTT is set at 30ms. After 1 second, the
latency increases to 100ms. The data rate remains constant at
100ms.

The goal of the test is to verify that C4 react properly
exercises the "slow down" mechanism to discover the new RTT.

### Simulation of a geostationary satellite connection (satellite)

This scenario simulates a 100MB download over a 250 Mbps link,
with a 600ms RTT, and a bottleneck buffer capacity corresponding
to 1 BDP, i.e., simulating a geostationary satellite connection.
The scenario also tests the support for careful resume
{{RFC9959}} by setting
the remembered CWND to 18750000 bytes and the
remembered RTT to 600.123ms.

### Simulation of a satellite connection with packet losses (satellite_loss)

This scenario repeats the geostationary satellite simulation, with the same
100MB download and the same careful resume parameters, over a link that
drops 1 packet out of 100 in each direction. These losses are caused by
transmission errors, not by congestion. The scenario verifies that
C4 keeps using the available capacity when the packet loss rate remains
below the 2% loss threshold. The losses are evenly spaced, not random.

## Buffer Bloat

The buffer bloat simulations test the behavior of C4 when
the simulated path is configured with very large network buffers.
This tests the recommendation in {{RFC9743}} that algorithms
"ought to try to avoid maintaining excessive queues in the network".

All test variants use the same transmission scenario: The RTT of
the path is always 80ms.

We use 4 variants of this test: a "single connection" variant,
and 3 competition scenarios in which the background connection
uses C4, BBR or Cubic.

### Single connection with Buffer Bloat (bbloat)

The single connection with buffer bloat test simulates a
single connection trying to download 30 MB of data over a 20Mbit/s path.
The path has an 80ms RTT, and the network buffers
are configured to hold up to 20 seconds of traffic. 

The goal is to verify that C4 is about as efficient as Cubic,
while maintaining reasonably short RTTs.

### Compete with C4 over Buffer Bloat (bbloat_c4)

The compete against C4 with buffer bloat test simulates a
main connection trying to download 30 MB of data over a 20Mbit/s path,
while the background connection using C4 that starts at the same
time is trying to download 20 MB. The path has an 80ms RTT, and the network buffers
are configured to hold up to 20 seconds of traffic. 

The goal is to verify that C4 competes reasonably against itself
in the presence of buffer bloat.

### Compete with BBR over Buffer Bloat (bbloat_bbr)

The compete against C4 with buffer bloat test simulates a
main connection trying to download 30 MB of data over a 20Mbit/s path,
while the background connection using BBR that starts at the same
time is trying to download 20 MB. The path has an 80ms RTT, and the network buffers
are configured to hold up to 20 seconds of traffic. 

The goal is to verify that C4 competes reasonably against BBR
in the presence of buffer bloat.

### Compete with Cubic over Buffer Bloat (bbloat_cubic)

The compete against C4 with buffer bloat test simulates a
main connection trying to download 30 MB of data over a 20Mbit/s path,
while the background connection using Cubic that starts at the same
time is trying to download 20 MB. The path has an 80ms RTT, and the network buffers
are configured to hold up to 20 seconds of traffic. 

We already know that the Cubic algorithm only backs off in response
to packet losses, and thus will essentially never back off during
our tests. In this test, we want to verify that
C4 is not "shut off" when competing with Cubic, even if that means
accepting larger RTTs.


## Competition

In accordance with {{RFC9743}}, we evaluate competition between
C4 connections, or between C4 and Cubic or BBR. We design a series of tests,
each correponding to a competition scenario between a "main" connection and
a "background" connection. For each test, we run the test using either C4,
Cubic or BBR for the "main" connection. The test scenario specifies the
algorithm managing the background connection, as well as scenario details.

We test that the bandwidth is shared reasonably by monitoring the
"load" of the network, defined as the share of the bandwidth used
by the "main" connection over the period when the two connections
compete.

According to {{RFC9743}}, a proposed congestion control algorithm
such as C4 shall avoid having a significantly negative
impact on flows using a standard congestion control. Impact here
encompasses causing packet losses or long queues, or simply consuming
too much of the available bandwidth. Using less than 50% of the capacity would
be considered good, using more than 70% would be considered bad, and more
than 80% really bad. This has a negative side too: using less
than 30% of the bandwidth means that algorithm is too during
competing period, and using less than 20% would be really bad.

### Short main connection versus C4 (vs_c4)

Our first test simulates a main connection starting at the
same time as a background C4 connection. The path has a 20Mbps data rate
and 80ms RTT. The background connection
tries to download 10MB, the main connection downloads 5MB.

### Short background C4 connection first (after_c4)

The "background first" test simulates a main connection competing
with the background C4 connection that started
0.5 seconds before the main connection. The path has a 20Mbps data rate
and 80ms RTT. The background connection
tries to download 10MB, the main connection downloads 5MB.

### Short background C4 connection last (before C4)

The "background last"  simulates a main connections competing
with the background connection that starts
0.5 seconds after the main connection. The path has a 50Mbps data rate
and 30ms RTT. The background connection
tries to download 20MB, the main connection downloads 10MB.

### Two long connections 

The long connection test simulates a main connections starting at the
same time as the background. The path has a 20Mbps data rate
and 80ms RTT. The background connection
tries to download 30MB, the main connection downloads 20MB.

There are three variants of that test, depending on the background
connection algorithm: C4 (vs_c4_lg), Cubic (vs_cubic_lg) or BBR
(vs_bbr_lg).

### Long background connection last

The long "background last" test simulates a main connections competing
with the background connection starting
1 second after it. The path has a 10Mbps data rate
and 70ms RTT. The background connection
tries to download 15MB, the main connection downloads 10MB.

There are three variants of that test, depending on the background
connection algorithm: C4 (vs_c4_lg2), Cubic (vs_cubic_lg2) or BBR
(vs_bbr_lg2).

### Background Cubic connection leaves (cubic_leaves)

The "Cubic leaves" test simulates a main connection starting at the
same time as a background Cubic connection. The path has a 20Mbps data rate
and 80ms RTT. The background connection
tries to download 8MB, the main connection downloads 30MB. The main
connection is alone on the path after the background connection completes
its download.

The goal of the test is to verify that the main connection promptly uses the
capacity that becomes available when the background connection completes,
which differs from an increase in the capacity of the path
because the bottleneck buffer is initially filled by the background connection.
We only test with a background connection using Cubic, because Cubic is widely
deployed, and because the results of Cubic and BBR do not
change with each version of C4.


## Handling of High Jitter Environments {#c4-wifi}

In the design of C4, we have been paying special attention to
"bad Wi-Fi" environments, in which the usual delays of a few
milliseconds could spike to 50 or even 200ms. We spent a lot of time trying to
understand what causes such spikes. Our main hypothesis is that
this happens when multiple nearby Wi-Fi networks operate on the
same frequency or "channel", which causes collisons due to the
hidden node problem. This causes collisions and losses, to which
Wi-Fi responses involves two leves of exponential back-off.

We built a model to simulate this jitter by combining two generators:

* A random value r between 0 and 1 ms to model collision avoidance,
* A Poisson arrival model with lambda=1 providing the number N1 of short scale 1ms intervals
  to account for collision defferal and retry,
* A Poisson arrival arrival model with lambda = 12,
  and an interval length of 7.5ms to account for Wi-Fi packet restransmission.

We combine these generators models by using a coefficient "x" that indicates the general
degree of collisions and repetitions:

* For a fraction (1-x) of the packets, we set the number N2 to 0.
* For a fraction (x) of the packets, we compute N2 from the Poisson arrival model with lambda = 12,
  and an interval length of 7.5ms.

The latency for a single sample will be:
~~~
latency = N1*1ms + N2*7.5ms
if N1 >= 1:
    latency -= r
~~~
The coefficient x is derived from the target average jitter value. If the target is
1ms or less, we set x to zero. If it is higher than 91ms, we set x to 1. If
it is in between, we set:
~~~
x = (average_jitter - 1ms)/90ms
~~~
We have been using this simulation of jitter to test our implementation of multiple
congestion control algorithms.

### Bad Wi-Fi test {#bad-wifi}

The "bad Wi-Fi" test simulates a connection experiencing a high level of
jitter. The average jitter is set to 7ms, which implies multiple spikes
of 100 to 200ms every second. The data rate is set to 10Mbps, and the base
RTT before jitter is set to 2ms, i.e., simulating a local server.

### Wifi fade trial {#wifi-fade}

The "Wi-Fi fade" trial simulates varying conditions. The connection starts
with a data rate of 20Mbps, an 80ms latency, and Wi-Fi jitter
with average 1ms. After 1 second, the data rate drops to 2Mbps
and the jitter average increases to 12ms. After another 2 seconds,
data rate and jitter return to the original condition.

### Wifi suspension trial {#wifi-suspension}

The "Wi-Fi suspension" test simulates a connection experiencing
multiple "suspensions". For every 1.8 second of a 2 second interval,
the data rate is set to 20Mbps, and the base
RTT before jitter is set to 10ms. For the last 200ms of these
intervals, the data rate is set to 0. This model was developed
before we got a better understanding of the Wi-Fi jitter. It is
obsolete, but we kept it as a test case anyhow.

### Compete over bad Wi-Fi

The "compete over bad Wi-Fi" test simulates a main connection using 
a "bad Wi-Fi" path and competing on the same path with a background
connection, with the main
connection starting 1 second after the background connection.
The path has a 10Mbps data rate and 2ms RTT, plus Wi-Fi jitter
set to 7ms average -- 
the same jitter characteristics as in the "bad Wi-Fi" test (see {{bad-wifi}}).
The background connection
tries to download 10MB, the main connection downloads 4MB.

There are three variants of that test, depending on the background
connection algorithm: C4 (wifi_bad_c4), Cubic (wifi_bad_cubic) or BBR
(wifi_bad_bbr).

## L4S and ECN {#ecn-simulations}

To evaluate the handling of ECN, we run a series of tests in which the
bottleneck queue is managed by the "duaQ" adaptie queue management
algorithm (AQM) specified for L4S {{RFC9743}}

### Basic ECN test (ecn) {#ecn-test}

The "ECN" test simulates a 20 Mbps link,
with an 80ms RTT, and a bottleneck buffer capacity corresponding
to 1 BDP. 

C4, Cubic and BBR mark their packets ECT(0), and are handled
by the classic queue of the AQM. Only Prague marks its packets ECT(1),
signaling support of L4S.

### Competition with other algorithms

The "compete over ECN" tests simulates a main connection competing
against a background connection, using the same network path characteristics
as the "ECN" test (see {{ecn-test}}).

There are three variants of this test, with the background connection using
either C4 (ecn_c4), Cubic (ecn_cubic) or BBR (ecn_bbr). 


## Handling of Multimedia Applications

C4 is specifically designed to properly handle multimedia applications. We test
that function by running simulations of a call including:

* a simulated audio stream sending 80 bytes simulated audio segments every 20 ms.
* a simulated compressed video stream, sending 30 frames per second, organized
  as groups of 30 frames each starting with a 37500 bytes simulated I-Frame
  followed by 149 3750 bytes P-frames.
* a simulated less compressed video stream, sending 30 frames per second, organized
  as groups of 30 frames each starting with a 62500 bytes simulated I-Frame
  followed by 149 6250 bytes P-frames.

The simulation sends each simulated audio segment as QUIC datagram, with
QUIC priority 2, and each group of frames as a separate QUIC stream with priority
4 for the compressed stream, and a priority 6 for the less compressed stream.

If the frames delivered on the less compressed stream fall are delivered
more than 250ms later than the expected time, the receiver sends a "STOP SENDING"
request on the QUIC stream to cancel it; transmission will restart with
the next group of frame, simulating a plausible "simulcast" behavior.

The simulator collects statistics on the delivery of media frame, which are
summarized as average and maximum frame delivery delay. For each test, the
simulation specifies an expected average and an expected maximum delay, as
well as a "start measurement" time, typically set long enough to start after
the initial "startup" phase. The
test passes if the average and max value for the simulated audio and for
the simulated compressed video measured after the start time
are below the specified values.

### Media on High Speed Connection (media) {#media_tests}

The "media" test verifies simulates the handling of media on a 100 Mbps
connection with a 30ms RTT. The test lasts for 5 video groups of frames,
i.e. 5 seconds. The measurements start 200ms after the
start of the connection. 

### Media on 10 Mbps Connection (media10)

The "media10" test verifies the handling of media on a 10 Mbps
connection with a 40ms RTT.  The test lasts for 5 video groups of frames,
i.e. 5 seconds. The measurements start 200ms after the
start of the connection.

### Media for 20 seconds (media600)

The "media600" media checks that media performance does not
degrade over time, simulating a 100Mbps connection with a 30ms RTT.
The test lasts for 20 video groups of frames, i.e. 20 seconds. 
The measurements start 200ms after the
start of the connection.

### Media over varying RTT (media_short_long)

The "media_short_long" media test verifies that media performance does not
degrade over time, simulating a 100Mbps connection with a 30ms RTT,
that changes to a 100ms RTT after 1 second.
The test lasts for 10 video groups of frames, i.e. 10 seconds. 
The measurements start 5 seconds after the
start of the connection.

### Media over bad Wi-Fi (media_wb)

The "bad Wi-Fi" media test verifies that media performance does not
degrade too much on a connection that has the kind of jitter
discussed in {{c4-wifi}}. The connection has the characteristics
similar to the "bad Wi-Fi" scenario described in {{bad-wifi}}.
The average jitter is set to 7ms, which implies multiple spikes
of 100 to 200ms every second. The data rate is set to 20Mbps, and the base
RTT before jitter is set to 2ms, i.e., simulating a local server.
The test lasts for 5 video groups of frames,
i.e. 5 seconds. The measurements start 200ms after the
start of the connection.

### Media over fading Wi-Fi (media_wf)

The "fading Wi-Fi" media test verifies that media performance does not
degrade too much on a connection that hast characteristics
similar to the "fading Wi-Fi" scenario described in {{wifi-fade}}.
The connection starts
with a data rate of 20Mbps, 40ms RTT, and Wi-Fi jitter
with average 1ms. After 1 second, the data rate drops to 2Mbps
and the jitter average increases to 12ms.
The test lasts for 5 video groups of frames,
i.e. 5 seconds. The measurements start 200ms after the
start of the connection.

### Media with Wi-Fi suspensions (media_ws)

The "varying Wi-Fi" media test verifies that media performance does not
degrade too much on a connection experiences suspensions as
discussed in {{wifi-suspension}}.
For every 1.8 second of a 2 second interval,
the data rate is set to 20Mbps, and the base
RTT before jitter is set to 10ms. For the last 200ms of these
intervals, the data rate is set to 0.
The test lasts for 5 video groups of frames,
i.e. 5 seconds. The measurements start 200ms after the
start of the connection.

### Media over an ECN capable connection (media_ecn)

The "varying Wi-Fi" media test verifies that media works as expected
on a path managed using ECN/L4S. The set up is similar to the "ECN" test
discussed in {{ecn-simulations}}.

### Media with a congested feedback path (media_backload)

The "media backload" test verifies the performance of media transmission
when the feedback path is congested. The test uses the same network
characteristics as the "media" test (see {{media_tests}}), but adds
traffic on the feedback path, simulating a Cubic connection downloading
10 MB of data, starting 2 seconds into the test. Using Cubic, the
congestion window of this connection will grows steadily, building a queue
and increasing the RTT values measured by the media connection.

### Audio only with packet losses (audio_loss)

The other media tests mix audio and video. This test only simulates an audio
stream, sending an 80 bytes datagram every 20ms for 30 seconds, over a 1 Mbps
connection with a 100ms RTT. Two packets are dropped in a row after every 198
packets delivered, for a packet loss rate of about 1% in each direction. At
such a low packet rate the two losses amount to 3% of the 64 packets over
which C4 computes the loss rate, above the 2% threshold. The test verifies
that the reaction to these losses does not delay the audio frames too much.
Datagrams are not repeated, so the latency is measured on the frames that
are received.

### Media with packet losses (media_loss)

The "media loss" test simulates audio and video over a 20Mbps connection with
a 40ms RTT. As in the "audio loss" test, two packets are dropped in a row after every 198
packets delivered, for a packet loss rate of about 1% in each direction. The
test lasts for 30 video groups of frames, i.e. 30 seconds. The losses are not caused by
congestion, and the test verifies that they do not degrade the media performance too much.

### Media over a sudden capacity drop (media_down, media_back) {#media-down}

These tests simulate a 10 seconds call over a path with a 20ms RTT. The call
includes audio, a low definition video that uses about 0.6Mbps, and a high
definition video that uses about 3.2Mbps. The data rate of the path is set to
10Mbps, and then suddenly drops to 1Mbps, which is not enough for the high
definition video. In the "media down" test, the drop happens after 4 seconds and lasts
20 seconds. In the "media back" test, it happens after 2 seconds and lasts 2 seconds.
The bottleneck buffer is not limited, so the network does not drop any packet. The losses
reported in these tests are spurious: packets waiting in the queue are declared
lost before their acknowledgement arrives. The limits on delays apply to the audio and the low definition video,
which have a higher priority than the high definition video.

The goal is to verify that the congestion control algorithm notices the drop quickly.
Until it does, the queue at the bottleneck grows, and
the priorities set by the application cannot protect the audio
and the low definition video. These tests are equivalent to the tests "mediatest_video2_down"
and "mediatest_video2_back" of picoquic.

### Application limited media tests {#app-limited}

The media tests described above do not include long pauses or large changes of the
media rate. In practice, real-time applications are often "application limited":
they send much less than the path capacity, stop sending video for some
time, or suddenly send much more. During the limited periods
the congestion control algorithm cannot measure the path capacity,
and what it remembers may be out of date when the application needs it.
The next tests verify the behavior of C4 in these conditions.

#### Capacity drop during a video pause (media_pause_drop)

The "media pause drop" test simulates a 40 seconds call over a path with a
40ms RTT. The call includes audio and video for the first 10 seconds,
only audio for the next 19 seconds, and then audio and video again for 10 seconds.
The data rate of the path is set to 20Mbps, and drops to 6Mbps after 20 seconds,
when only audio is sent.

The goal is to verify that the video restarts properly although the
capacity measured before the pause is not available anymore.

#### Addition of a video layer (layer_up)

The "layer up" test simulates a 20 seconds call over a 20Mbps connection
with a 40ms RTT. During the first 10 seconds, the call includes audio and a low
definition video that uses about 0.4Mbps. It then switches to a high
definition video that uses about 6Mbps and starts with a 125000 bytes I-Frame.

The goal is to verify that the application can send more
data without excessive delays, although it did not use much of the path capacity before.

#### Audio with a very low data rate (audio_squeeze)

The "audio squeeze" test simulates an audio stream, sending an 80 bytes datagram
every 20ms for 30 seconds over a 1Mbps connection with a 50ms RTT.
After 10 seconds, the data rate of the path drops to 30kbps
for 10 seconds, and then returns to 1Mbps. The audio stream requires 32kbps
before counting the packet headers, so it does not
fit in the path capacity during these 10 seconds. Some packets will be lost.

The goal is to verify that the delays remain bounded when the path capacity is too low,
and that the audio returns to normal after that. The latency is measured on the
frames that are received.

#### Video starting over bad Wi-Fi (audio_video_wb)

The "audio video over bad Wi-Fi" test uses the same path characteristics
as the "bad Wi-Fi" media test: 20Mbps, base RTT of 2ms, and an
average Wi-Fi jitter of 7ms. The connection carries audio for 40 seconds. Video
starts after 29 seconds, and lasts for 10 seconds. The limits
on delays apply to the audio and the compressed video, not to the less compressed video.

The goal is to verify that the video can start without excessive delays after a long period
during which the connection only sent audio and experienced jitter.

#### Video starting in competition with Cubic (audio_video_cubic)

The "audio video versus Cubic" test simulates a 40 seconds call over
a 20Mbps connection with a 40ms RTT. The connection carries audio for 40 seconds.
A background Cubic connection starts a 100MB download after 20 seconds, and continues until
the end of the test. Video starts after 29 seconds, when the Cubic connection is using
all the available capacity, and lasts for 10 seconds.

The goal is to verify that the connection obtains enough capacity
for the video, about 3Mbps, when starting from the low data rate of audio in
competition with Cubic. The delays include the queues built by Cubic, up to 100ms.

#### Four simultaneous calls (four_calls)

The "four calls" test simulates four media connections sharing a 15Mbps path with a
40ms RTT. All connections use the same congestion control algorithm. The first
one starts immediately, the three others after 2 seconds. Each call includes
audio and video for 20 seconds. The four calls
require on average about 13Mbps, most of the path capacity, and the I-Frames cause
temporary congestion. The delays are measured on the first connection. The limits on delays
apply to the audio and the compressed video, not to the less compressed video.

The goal is to verify that application limited connections can
share a path without causing excessive delays.

#### Media through outages (media_blackhole)

The "media blackhole" test simulates a 12 seconds call with audio and video over
a 20Mbps connection with a 50ms RTT. All packets are lost in both directions
for one second starting at 3 seconds, and again for one second starting at 7 seconds.
Each outage lasts long enough for the transport to declare persistent congestion.

The goal is to verify that an application limited connection resumes
sending at the media rate after each outage, without remaining stuck
with the values remembered before the outage.
The limits on delays include the frames delayed by the outages.

### Media benchmark scenarios (bench) {#media-bench}

The Media Transports Index {{MediaTransportsIndex}} is a public benchmark that
compares how media transports behave during a 60 seconds call with audio and 720p video,
on a clean network and on several kinds of degraded networks. The "bench" tests simulate a
similar call in the same network conditions:

| Test | Data rate | One way delay | Packet loss |
| --- | --- | --- | --- |
| bench_clean | 100Mbps | 20ms | none |
| bench_3g | 1.5Mbps | 75ms | 0.5% |
| bench_lossy_wifi | 8Mbps | 60ms | 5% |
| bench_low_bw | 700kbps | 40ms | none |
| bench_bw_drop | 4Mbps, then 700kbps for 20 seconds, then 4Mbps | 40ms | none |

The benchmark publishes the data rates, delays and loss rates of the
degraded networks, except for the delay of the "bandwidth drop" scenario. We chose that
delay, as well as the data rate and delay of the clean network. The benchmark applies the degraded conditions
either to the sender or to the receiver. We apply them to both directions of the path.
The losses are simulated by dropping one packet after every 199 packets for a 0.5% loss rate,
or after every 19 packets for a 5% loss rate. The bottleneck buffer
holds at most 100ms of traffic, so congestion can cause additional losses.

The simulated call lasts 60 seconds. It includes the same audio as the other media tests, sending
80 bytes every 20ms, and three simulcast video layers of 30 frames per second,
organized as groups of 30 frames:

* a low definition layer with a 12500 bytes I-Frame and 1250 bytes P-Frames, about 0.4Mbps, with priority 4,
* a medium definition layer with a 20000 bytes I-Frame and 2000 bytes P-Frames, about 0.6Mbps, with priority 6,
* a high definition layer with a 62500 bytes I-Frame and 6250 bytes P-Frames, about 2Mbps, with priority 8.

The three layers and the audio require about 3Mbps. That fits in the clean and lossy Wi-Fi networks, but not
in the 3G or low bandwidth networks, or during the bandwidth drop. In these cases, we expect
the audio and the low definition layer to be delivered without excessive delays, while the higher layers are
delivered only partially. As in the other tests, the receiver stops the current group of frames of the medium and
high definition layers if the frames arrive more than 250ms late. The limits on
delays apply to the audio and the low definition video. The estimated media quality
accounts for all the layers.

### Estimated media quality {#media-quality}

The Media Transports Index gives each call a score between 1 and 5, the
weighted average of several components: audio quality, video quality, audio latency, video latency,
and lip synchronization. The weights and part of the formulas are not
published. We compute a similar score for all the media tests, using the times at which the frames
were ready to send and were received:

| Component | Weight | Computation |
| --- | --- | --- |
| Audio quality | 0.32 | E-model {{G107}}, as a function of the audio frame loss rate |
| Video quality | 0.29 | Data rate of the best layer received in time, and share of time without a new picture |
| Lip synchronization | 0.14 | Difference between the average audio and video latencies |
| Audio latency | 0.11 | 5 up to 150ms, 4 at 250ms, 3 at 400ms, 2 at 800ms, 1 from 1.6 seconds |
| Video latency | 0.09 | Same as audio latency |

The sum is divided by the total weight of the components present in the test, so the tests
that only include audio also have a score. We inferred the weights and the latency and lip synchronization curves
from the published results of the benchmark. The video quality formula is our own approximation, and we do not
evaluate the quality of the pictures, which is about 5% of the benchmark score.
The best possible score is about 4.6.

The simulations do not include the capture, encoding, buffering and playback of the
media. The scores can be used to compare congestion control algorithms in the
same simulated conditions, but they cannot be compared with the scores published by the benchmark.

# Simulation results {#results}

Simulations include random events, such as network jitter or the
precise timing of packet arrivals and departure. Minute changes in starting
conditions can have cascading effects. To get reliable results, we run each test 100
times. The simulator produces a log of each test execution (in QLOG format), and a summary
of each test results, including the completion time for each test, and for tests
checking media the average and max frame delivery time.

We present here a summary of the results, including the average and the 90th percentile
of the completion time for each test. For media tests, we also report the average frame
delivery time and the 90th percentile of the max frame delivery time.

We run these tests for C4, Cubic and BBR, and present the results for these 3
congestion control algorithms in a set of tables. All times are expressed in microseconds,
and for all results lower time values are considered better.

# Statistics
Here is a collection of statistics on all test cases.

## Reaction to network events

Here the statistics for the network events test cases.

###  average time (s) for network events tests

|  average time (s) for network events tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| alone |  4.60 | 4.69 | 4.53 | 4.59 | 4.64 |
| alone_200 |  1.10 | 1.16 | 1.11 | 1.10 | 1.15 |
| alone_1_5M |  21.75 | 21.69 | 21.51 | 21.75 | 21.68 |
| alone_512k |  16.28 | 16.18 | 16.20 | 16.28 | 16.28 |
| low_and_up |  7.56 | 7.92 | 8.05 | 7.56 | 8.03 |
| staircase |  14.85 | 15.46 | 14.92 | 14.85 | |
| up_long_rtt |  16.30 | 18.64 | 16.88 | 16.39 | |
| false_up |  8.34 | 8.75 | 7.65 | 8.33 | |
| drop_and_back |  7.51 | 7.31 | 7.59 | 7.51 | 7.91 |
| blackhole |  5.66 | 5.76 | 5.77 | 5.66 | 5.67 |
| short_long |  17.72 | 26.35 | 22.30 | 17.72 | 17.80 |
| satellite |  6.92 | 6.64 | 6.64 | 6.90 | 7.15 |
| satellite_loss |  9.26 | 9.58 | 9.29 | 9.54 | |

###  top 90% time (s) for network events tests

|  top 90% time (s) for network events tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| alone |  4.99 | 4.72 | 4.57 | 4.99 | 4.91 |
| alone_200 |  1.10 | 1.16 | 1.11 | 1.10 | 1.19 |
| alone_1_5M |  21.75 | 21.70 | 21.51 | 21.75 | 21.68 |
| alone_512k |  16.28 | 16.18 | 16.22 | 16.28 | 16.29 |
| low_and_up |  7.63 | 7.93 | 8.12 | 7.55 | 8.04 |
| staircase |  14.86 | 15.57 | 14.93 | 14.86 | |
| up_long_rtt |  16.37 | 18.75 | 16.88 | 16.40 | |
| false_up |  8.38 | 8.75 | 7.66 | 8.33 | |
| drop_and_back |  7.51 | 7.32 | 7.60 | 7.51 | 7.92 |
| blackhole |  5.66 | 5.76 | 5.77 | 5.66 | 5.67 |
| short_long |  17.74 | 26.37 | 22.32 | 17.74 | 17.80 |
| satellite |  6.92 | 6.64 | 6.64 | 6.91 | 7.16 |
| satellite_loss |  9.24 | 10.44 | 10.01 | 9.97 | |

###  average RTT (ms) for network events tests

|  average RTT (ms) for network events tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| alone |  93 | 90 | 139 | 93 | 94 |
| alone_200 |  43 | 58 | 56 | 43 | 57 |
| alone_1_5M |  49 | 67 | 86 | 49 | 51 |
| alone_512k |  66 | 87 | 95 | 66 | 63 |
| low_and_up |  107 | 114 | 119 | 107 | 110 |
| staircase |  85 | 88 | 91 | 85 | |
| up_long_rtt |  319 | 324 | 366 | 320 | |
| false_up |  101 | 91 | 125 | 101 | |
| drop_and_back |  116 | 131 | 130 | 116 | 115 |
| blackhole |  119 | 150 | 128 | 119 | 135 |
| short_long |  193 | 226 | 302 | 193 | 195 |
| satellite |  641 | 631 | 612 | 628 | 601 |
| satellite_loss |  630 | 621 | 607 | 633 | |

###  top 90% of RTT + standard deviation (ms) for network events tests

|  top 90% of RTT + standard deviation (ms) for network events tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| alone |  111 | 101 | 171 | 110 | 112 |
| alone_200 |  52 | 79 | 74 | 52 | 84 |
| alone_1_5M |  54 | 84 | 91 | 54 | 60 |
| alone_512k |  80 | 98 | 106 | 80 | 74 |
| low_and_up |  127 | 137 | 147 | 123 | 128 |
| staircase |  97 | 115 | 109 | 97 | |
| up_long_rtt |  367 | 449 | 447 | 366 | |
| false_up |  127 | 112 | 156 | 126 | |
| drop_and_back |  142 | 164 | 161 | 142 | 140 |
| blackhole |  421 | 511 | 303 | 420 | 460 |
| short_long |  233 | 298 | 407 | 233 | 235 |
| satellite |  726 | 682 | 626 | 688 | 603 |
| satellite_loss |  707 | 663 | 617 | 714 | |

###  average packet loss rate for network events tests

|  average packet loss rate for network events tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| alone |  0.71% | 3.39% | 4.97% | 0.5% |  |
| alone_200 |  0.0% | 0.0% | 3.04% | 0.0% |  |
| alone_1_5M |  0.52% | 3.7% | 10.21% | 0.52% | |
| alone_512k |  2.63% | 10.47% | 20.54% | 2.62% |  |
| low_and_up |  0.33% | 1.16% | 2.83% | 0.31% |  |
| staircase |  0.07% | 0.25% | 0.76% | 0.07% | |
| up_long_rtt |  0.01% | 0.1% | 0.51% | 0.01% | |
| false_up |  0.84% | 0.44% | 1.94% | 0.81% | |
| drop_and_back |  2.88% | 3.56% | 7.76% | 2.88% |  |
| blackhole |  0.07% | 0.81% | 4.85% | 0.07% |  |
| short_long |  0.01% | 0.2% | 1.92% | 0.01% |  |
| satellite_loss |  0.99% | 0.99% | 0.99% | 0.99% | |


## Competition

Here the statistics for the compete test cases.

###  average time (s) for compete tests

|  average time (s) for compete tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  3.39 | 4.64 | 3.39 | 3.40 | 2.77 |
| vs_c4 |  4.38 | 6.27 | 5.22 | 4.39 | 4.96 |
| vs_cubic |  4.08 | 5.67 | 4.60 | 4.07 | 4.07 |
| after_c4 |  6.14 | 7.44 | 8.19 | 6.16 | 6.22 |
| before_c4 |  2.73 | 2.97 | 3.16 | 2.76 | 2.70 |
| vs_c4_lg |  20.96 | 21.83 | 23.42 | 20.96 | 21.41 |
| vs_c4_lg2 |  20.84 | 21.63 | 21.96 | 20.87 | 21.18 |
| vs_bbr_lg |  18.45 | 21.78 | 24.31 | 18.32 | 17.05 |
| vs_bbr_lg2 |  17.35 | 17.91 | 21.26 | 17.27 | 17.55 |
| vs_cubic_lg |  18.11 | 19.87 | 21.07 | 18.25 | 18.67 |
| vs_cubic_lg2 |  15.85 | 17.33 | 20.89 | 15.81 | 16.23 |
| cubic_leaves |  15.97 | 16.73 | 16.38 | 15.95 | |

###  top 90% time (s) for compete tests

|  top 90% time (s) for compete tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  3.75 | 5.63 | 3.70 | 3.75 | 2.78 |
| vs_c4 |  4.82 | 7.26 | 6.52 | 4.89 | 5.64 |
| vs_cubic |  4.86 | 6.41 | 6.01 | 4.80 | 4.49 |
| after_c4 |  7.02 | 7.92 | 9.45 | 6.99 | 6.37 |
| before_c4 |  3.08 | 3.82 | 3.71 | 3.09 | 2.84 |
| vs_c4_lg |  21.05 | 22.70 | 24.56 | 21.07 | 21.58 |
| vs_c4_lg2 |  21.05 | 22.06 | 22.43 | 21.08 | 21.24 |
| vs_bbr_lg |  19.83 | 22.54 | 25.37 | 19.96 | 20.84 |
| vs_bbr_lg2 |  18.39 | 18.74 | 21.75 | 18.34 | 18.24 |
| vs_cubic_lg |  19.84 | 21.07 | 21.64 | 20.12 | 19.64 |
| vs_cubic_lg2 |  16.42 | 17.97 | 21.07 | 16.38 | 17.72 |
| cubic_leaves |  16.11 | 17.24 | 17.10 | 16.04 | |

###  average RTT (ms) for compete tests

|  average RTT (ms) for compete tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  122 | 113 | 136 | 122 | 124 |
| vs_c4 |  113 | 129 | 132 | 111 | 113 |
| vs_cubic |  131 | 141 | 133 | 131 | 130 |
| after_c4 |  126 | 117 | 114 | 125 | 117 |
| before_c4 |  73 | 73 | 77 | 72 | 68 |
| vs_c4_lg |  115 | 106 | 116 | 115 | 107 |
| vs_c4_lg2 |  119 | 117 | 110 | 118 | 118 |
| vs_bbr_lg |  132 | 106 | 120 | 132 | 135 |
| vs_bbr_lg2 |  122 | 120 | 118 | 122 | 121 |
| vs_cubic_lg |  132 | 134 | 130 | 132 | 131 |
| vs_cubic_lg2 |  126 | 131 | 132 | 126 | 125 |
| cubic_leaves |  108 | 100 | 117 | 108 | |

###  top 90% of RTT + standard deviation (ms) for compete tests

|  top 90% of RTT + standard deviation (ms) for compete tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  158 | 149 | 166 | 154 | 154 |
| vs_c4 |  149 | 157 | 159 | 148 | 152 |
| vs_cubic |  157 | 163 | 163 | 158 | 153 |
| after_c4 |  160 | 154 | 153 | 160 | 148 |
| before_c4 |  111 | 101 | 110 | 110 | 107 |
| vs_c4_lg |  152 | 139 | 151 | 153 | 143 |
| vs_c4_lg2 |  150 | 149 | 141 | 150 | 151 |
| vs_bbr_lg |  157 | 140 | 155 | 157 | 162 |
| vs_bbr_lg2 |  149 | 149 | 149 | 150 | 151 |
| vs_cubic_lg |  152 | 159 | 166 | 152 | 152 |
| vs_cubic_lg2 |  150 | 151 | 159 | 149 | 150 |
| cubic_leaves |  151 | 137 | 157 | 151 | |

###  average load for compete tests

|  average load for compete tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  63% | 47% | 69% | 63% | 81% |
| vs_c4 |  49% | 34% | 47% | 49% | 46% |
| vs_cubic |  54% | 38% | 50% | 54% | 52% |
| after_c4 |  37% | 28% | 26% | 37% | 38% |
| before_c4 |  60% | 53% | 49% | 59% | 60% |
| vs_c4_lg |  51% | 33% | 36% | 51% | 48% |
| vs_c4_lg2 |  57% | 51% | 40% | 57% | 52% |
| vs_bbr_lg |  68% | 49% | 46% | 68% | 75% |
| vs_bbr_lg2 |  72% | 69% | 46% | 72% | 71% |
| vs_cubic_lg |  69% | 60% | 50% | 68% | 66% |
| vs_cubic_lg2 |  78% | 71% | 55% | 79% | 77% |
| cubic_leaves |  63% | 40% | 50% | 63% | |

###  top 90% load for compete tests

|  top 90% load for compete tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  70% | 57% | 75% | 69% | 82% |
| vs_c4 |  56% | 39% | 62% | 56% | 49% |
| vs_cubic |  65% | 42% | 67% | 64% | 53% |
| after_c4 |  46% | 32% | 33% | 46% | 40% |
| before_c4 |  70% | 59% | 59% | 70% | 62% |
| vs_c4_lg |  55% | 38% | 43% | 56% | 55% |
| vs_c4_lg2 |  61% | 54% | 45% | 61% | 53% |
| vs_bbr_lg |  73% | 58% | 53% | 74% | 83% |
| vs_bbr_lg2 |  77% | 72% | 54% | 77% | 74% |
| vs_cubic_lg |  78% | 68% | 57% | 77% | 69% |
| vs_cubic_lg2 |  82% | 74% | 57% | 82% | 81% |
| cubic_leaves |  78% | 49% | 66% | 78% | |

###  average packet loss rate for compete tests

|  average packet loss rate for compete tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  0.81% | 1.46% | 9.05% | 0.79% |  |
| vs_c4 |  2.22% | 1.37% | 9.19% | 2.12% |  |
| vs_cubic |  2.64% | 2.1% | 3.24% | 2.67% |  |
| after_c4 |  5.14% | 2.34% | 5.3% | 4.85% |  |
| before_c4 |  4.53% | 0.8% | 4.58% | 4.4% |  |
| vs_c4_lg |  1.43% | 0.55% | 2.36% | 1.46% |  |
| vs_c4_lg2 |  2.68% | 2.45% | 2.76% | 2.74% |  |
| vs_bbr_lg |  1.1% | 0.46% | 2.56% | 1.05% |  |
| vs_bbr_lg2 |  1.55% | 1.25% | 2.47% | 1.54% |  |
| vs_cubic_lg |  0.61% | 0.59% | 0.82% | 0.55% |  |
| vs_cubic_lg2 |  0.91% | 0.95% | 2.41% | 0.93% |  |
| cubic_leaves |  0.53% | 0.48% | 0.91% | 0.54% | |


## Buffer bloat

Here the statistics for the buffer bloat test cases.

###  average time (s) for buffer bloat tests

|  average time (s) for buffer bloat tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  12.86 | 13.10 | 12.58 | 12.86 | 12.79 |
| bbloat_c4 |  20.88 | 21.51 | 20.38 | 20.86 | 20.99 |
| bbloat_bbr |  20.22 | 21.76 | 16.16 | 20.29 | 14.88 |
| bbloat_cubic |  20.93 | 23.15 | 20.71 | 20.91 | 20.66 |

###  top 90% time (s) for buffer bloat tests

|  top 90% time (s) for buffer bloat tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  12.87 | 13.10 | 12.58 | 12.87 | 12.79 |
| bbloat_c4 |  20.99 | 22.33 | 20.74 | 20.98 | 21.07 |
| bbloat_bbr |  20.77 | 22.17 | 17.56 | 20.80 | 14.95 |
| bbloat_cubic |  21.14 | 23.86 | 20.74 | 21.08 | 20.72 |

###  average RTT (ms) for buffer bloat tests

|  average RTT (ms) for buffer bloat tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  82 | 90 | 219 | 82 | 92 |
| bbloat_c4 |  249 | 153 | 632 | 252 | 183 |
| bbloat_bbr |  243 | 134 | 360 | 245 | 168 |
| bbloat_cubic |  307 | 120 | 665 | 327 | 713 |

###  top 90% of RTT + standard deviation (ms) for buffer bloat tests

|  top 90% of RTT + standard deviation (ms) for buffer bloat tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  88 | 113 | 310 | 88 | 137 |
| bbloat_c4 |  533 | 258 | 1070 | 551 | 292 |
| bbloat_bbr |  405 | 207 | 702 | 424 | 220 |
| bbloat_cubic |  833 | 229 | 1343 | 847 | 1068 |

###  average load for buffer bloat tests

|  average load for buffer bloat tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  96% | 94% | 98% | 96% | 97% |
| bbloat_c4 |  51% | 41% | 55% | 51% | 50% |
| bbloat_bbr |  61% | 49% | 77% | 61% | 83% |
| bbloat_cubic |  48% | 23% | 55% | 49% | 61% |

###  top 90% load for buffer bloat tests

|  top 90% load for buffer bloat tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  96% | 94% | 98% | 96% | 97% |
| bbloat_c4 |  55% | 45% | 64% | 55% | 52% |
| bbloat_bbr |  64% | 54% | 84% | 63% | 84% |
| bbloat_cubic |  56% | 31% | 64% | 56% | 61% |

###  average packet loss rate for buffer bloat tests

No losses.

## Wi-Fi

Here the statistics for the wifi test cases.

###  average time (s) for wifi tests

|  average time (s) for wifi tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  3.80 | 5.08 | 4.05 | 3.72 | 3.57 |
| wifi_fade |  5.13 | 5.51 | 5.29 | 5.12 | 5.06 |
| wifi_suspension |  4.66 | 4.57 | 4.59 | 4.66 | 4.58 |
| wifi_bad_bbr |  5.78 | 9.03 | 5.34 | 5.78 | 7.14 |
| wifi_bad_c4 |  10.82 | 13.39 | 11.23 | 10.79 | 10.81 |
| wifi_bad_cubic |  10.06 | 12.97 | 10.20 | 10.26 | 9.00 |

###  top 90% time (s) for wifi tests

|  top 90% time (s) for wifi tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  4.26 | 5.57 | 4.33 | 4.18 | 3.79 |
| wifi_fade |  5.44 | 5.63 | 5.56 | 5.53 | 5.29 |
| wifi_suspension |  4.67 | 4.57 | 4.60 | 4.67 | 4.58 |
| wifi_bad_bbr |  6.23 | 11.13 | 5.70 | 6.23 | 11.13 |
| wifi_bad_c4 |  12.13 | 14.37 | 14.00 | 12.32 | 11.99 |
| wifi_bad_cubic |  12.23 | 15.31 | 13.83 | 12.29 | 11.97 |

###  average RTT (ms) for wifi tests

|  average RTT (ms) for wifi tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  126 | 56 | 94 | 141 | 147 |
| wifi_fade |  144 | 134 | 140 | 143 | 140 |
| wifi_suspension |  12 | 17 | 27 | 12 | 14 |
| wifi_bad_bbr |  194 | 98 | 234 | 199 | 198 |
| wifi_bad_c4 |  219 | 135 | 221 | 219 | 229 |
| wifi_bad_cubic |  219 | 139 | 206 | 220 | 238 |

###  top 90% of RTT + standard deviation (ms) for wifi tests

|  top 90% of RTT + standard deviation (ms) for wifi tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  285 | 103 | 148 | 279 | 260 |
| wifi_fade |  210 | 178 | 191 | 215 | 206 |
| wifi_suspension |  26 | 39 | 45 | 26 | 32 |
| wifi_bad_bbr |  311 | 174 | 332 | 308 | 324 |
| wifi_bad_c4 |  330 | 312 | 338 | 330 | 323 |
| wifi_bad_cubic |  315 | 303 | 321 | 317 | 322 |

###  average load for wifi tests

|  average load for wifi tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  92% | 66% | 89% | 94% | 100% |
| wifi_fade |  84% | 77% | 83% | 84% | 87% |
| wifi_suspension |  88% | 90% | 91% | 88% | 90% |
| wifi_bad_bbr |  73% | 43% | 93% | 73% | 64% |
| wifi_bad_c4 |  33% | 17% | 41% | 35% | 39% |
| wifi_bad_cubic |  36% | 18% | 39% | 34% | 46% |

###  top 90% load for wifi tests

|  top 90% load for wifi tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  103% | 73% | 98% | 105% | 106% |
| wifi_fade |  87% | 78% | 89% | 89% | 90% |
| wifi_suspension |  88% | 90% | 91% | 88% | 90% |
| wifi_bad_bbr |  80% | 53% | 117% | 83% | 83% |
| wifi_bad_c4 |  52% | 28% | 77% | 55% | 48% |
| wifi_bad_cubic |  59% | 38% | 70% | 56% | 64% |

###  average packet loss rate for wifi tests

|  average packet loss rate for wifi tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  4.25% | 0.48% | 7.63% | 5.03% |  |
| wifi_fade |  2.67% | 1.34% | 4.94% | 2.58% |  |
| wifi_suspension |  0.08% | 0.08% | 2.19% | 0.08% | |
| wifi_bad_bbr |  3.79% | 0.04% | 15.66% | 4.29% |  |
| wifi_bad_c4 |  10.48% | 2.88% | 13.78% | 10.18% |  |
| wifi_bad_cubic |  4.9% | 0.95% | 6.06% | 4.93% | |


## ECN

Here the statistics for the ecn test cases.

###  average time (s) for ecn tests

|  average time (s) for ecn tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| ecn |  4.66 | 4.80 | 7.89 | 4.67 | 4.65 |
| ecn_c4 |  10.28 | 10.36 | 14.16 | 10.27 | 11.28 |
| ecn_cubic |  7.84 | 6.94 | 10.93 | 7.81 | 8.53 |
| ecn_bbr |  13.58 | 12.59 | 17.86 | 13.78 | 13.25 |
| ecn_c4_lg |  21.63 | 22.40 | 24.73 | 21.63 | |
| ecn_cubic_lg |  19.20 | 20.05 | 22.78 | 19.30 | |
| ecn_bbr_lg |  21.51 | 22.64 | 26.34 | 21.43 | |

###  top 90% time (s) for ecn tests

|  top 90% time (s) for ecn tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| ecn |  4.71 | 4.94 | 8.03 | 4.73 | 4.65 |
| ecn_c4 |  12.06 | 11.24 | 15.73 | 11.65 | 12.80 |
| ecn_cubic |  8.41 | 7.09 | 12.45 | 8.46 | 9.32 |
| ecn_bbr |  14.85 | 14.97 | 18.62 | 14.94 | 13.53 |
| ecn_c4_lg |  22.04 | 23.01 | 26.12 | 21.91 | |
| ecn_cubic_lg |  20.73 | 21.29 | 24.31 | 20.49 | |
| ecn_bbr_lg |  22.06 | 23.48 | 27.64 | 22.08 | |

###  average RTT (ms) for ecn tests

|  average RTT (ms) for ecn tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| ecn |  84 | 89 | 88 | 84 | 84 |
| ecn_c4 |  92 | 93 | 91 | 92 | 108 |
| ecn_cubic |  92 | 90 | 90 | 92 | 115 |
| ecn_bbr |  95 | 94 | 87 | 95 | 111 |
| ecn_c4_lg |  88 | 88 | 88 | 89 | |
| ecn_cubic_lg |  90 | 89 | 92 | 90 | |
| ecn_bbr_lg |  90 | 87 | 88 | 90 | |

###  top 90% of RTT + standard deviation (ms) for ecn tests

|  top 90% of RTT + standard deviation (ms) for ecn tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| ecn |  94 | 106 | 101 | 95 | 95 |
| ecn_c4 |  109 | 112 | 103 | 109 | 133 |
| ecn_cubic |  111 | 109 | 99 | 111 | 131 |
| ecn_bbr |  115 | 115 | 100 | 115 | 135 |
| ecn_c4_lg |  101 | 101 | 97 | 101 | |
| ecn_cubic_lg |  100 | 101 | 101 | 100 | |
| ecn_bbr_lg |  102 | 99 | 98 | 103 | |

###  average packet loss rate for ecn tests

|  average packet loss rate for ecn tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| ecn |  0.05% | 1.25% | 2.25% | 0.06% |  |
| ecn_c4 |  0.92% | 0.77% | 0.63% | 0.97% |  |
| ecn_cubic |  1.52% | 1.08% | 0.03% | 1.42% |  |
| ecn_bbr |  1.37% | 0.91% | 0.68% | 1.32% |  |
| ecn_c4_lg |  0.95% | 0.68% | 1.06% | 0.99% | |
| ecn_cubic_lg |  0.34% | 0.27% | 0.52% | 0.37% | |
| ecn_bbr_lg |  0.85% | 0.82% | 1.52% | 0.82% | |


## Media

Here the statistics for the media test cases.

###  average av_latency (ms) for media tests

|  average av_latency (ms) for media tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| media |  31 | 30 | 30 | 31 | 30 |
| media10 |  45 | 46 | 46 | 45 | 45 |
| media_600fr |  30 | 30 | 30 | 31 | 31 |
| media_short_long |  101 | 101 | 101 | 101 | 101 |
| media_wb |  83 | 88 | 82 | 88 | 85 |
| media_wf |  84 | 81 | 84 | 83 | 83 |
| media_ws |  22 | 22 | 23 | 24 | 22 |
| media_ecn |  32 | 32 | 32 | 32 | 32 |
| media_backload |  34 | 34 | 34 | 34 | 33 |
| audio_loss |  104 | 104 | 104 | 104 | |
| media_loss |  50 | 49 | 47 | 58 | |
| media_pause_drop |  72 | 70 | 70 | 72 | |
| media_down |  79 | 298 | 337 | 79 | |
| media_back |  57 | 111 | 88 | 57 | |
| layer_up |  51 | 57 | 51 | 61 | |
| audio_squeeze |  85 | 81 | 108 | 95 | |
| audio_video_wb |  93 | 86 | 85 | 94 | |
| audio_video_cubic |  113 | 118 | 567 | 263 | |
| four_calls |  57 | 66 | 69 | 53 | |
| media_blackhole |  241 | 242 | 254 | 245 | |
| bench_clean |  41 | 42 | 41 | 44 | |
| bench_3g |  176 | 190 | 265 | 176 | |
| bench_lossy_wifi |  156 | 164 | 160 | 157 | |
| bench_low_bw |  135 | 197 | 311 | 135 | |
| bench_bw_drop |  109 | 140 | 191 | 109 | |

###  top 90% max_latency (ms) for media tests

|  top 90% max_latency (ms) for media tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| media |  40 | 40 | 33 | 41 | 41 |
| media10 |  71 | 92 | 92 | 71 | 88 |
| media_600fr |  40 | 40 | 33 | 42 | 43 |
| media_short_long |  112 | 106 | 115 | 112 | 112 |
| media_wb |  321 | 307 | 266 | 320 | 312 |
| media_wf |  303 | 295 | 296 | 294 | 291 |
| media_ws |  198 | 197 | 198 | 198 | 198 |
| media_ecn |  46 | 51 | 51 | 46 | 51 |
| media_backload |  75 | 87 | 83 | 75 | 83 |
| audio_loss |  106 | 104 | 104 | 110 | |
| media_loss |  295 | 132 | 115 | 353 | |
| media_pause_drop |  202 | 240 | 247 | 202 | |
| media_down |  348 | 694 | 1205 | 348 | |
| media_back |  391 | 666 | 572 | 391 | |
| layer_up |  100 | 305 | 113 | 380 | |
| audio_squeeze |  833 | 531 | 1027 | 902 | |
| audio_video_wb |  494 | 331 | 360 | 494 | |
| audio_video_cubic |  402 | 717 | 1595 | 3472 | |
| four_calls |  320 | 269 | 266 | 276 | |
| media_blackhole |  1257 | 1194 | 1411 | 1269 | |
| bench_clean |  83 | 125 | 82 | 95 | |
| bench_3g |  531 | 736 | 813 | 531 | |
| bench_lossy_wifi |  564 | 695 | 570 | 672 | |
| bench_low_bw |  566 | 671 | 1085 | 566 | |
| bench_bw_drop |  1065 | 1077 | 1519 | 1068 | |

###  average packet loss rate for media tests

|  average packet loss rate for media tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| media_wb |  0.31% | 0.35% | 0.24% | 0.33% |  |
| media_wf |  0.07% | 0.06% | 0.05% | 0.07% |  |
| media_ws |  0.38% | 0.27% | 0.39% | 0.39% |  |
| audio_loss |  0.93% | 0.93% | 0.93% | 0.93% | |
| media_loss |  0.87% | 0.88% | 0.91% | 0.76% | |
| media_pause_drop |  0.0% | 0.19% | 0.08% | 0.0% | |
| media_down |  0.0% | 0.0% | 10.75% | 0.0% | |
| audio_squeeze |  15.96% | 12.91% | 12.31% | 12.69% | |
| audio_video_wb |  2.77% | 2.42% | 2.78% | 3.05% | |
| audio_video_cubic |  0.34% | 0.16% | 0.29% | 0.26% | |
| four_calls |  0.3% | 0.26% | 0.21% | 0.16% | |
| media_blackhole |  3.54% | 3.55% | 3.71% | 3.58% | |
| bench_3g |  0.59% | 1.4% | 4.03% | 0.59% | |
| bench_lossy_wifi |  4.75% | 4.75% | 4.75% | 4.75% | |
| bench_low_bw |  0.33% | 3.72% | 10.99% | 0.33% | |
| bench_bw_drop |  1.01% | 1.83% | 2.77% | 0.94% | |

The following tables are estimates of the media quality, from 1 (bad) to 5 (excellent). They imitate the
[Media Transports Index](https://labs.livetok.io/media-transports-index), but cannot be compared with its
results: the simulations do not encode, buffer or play the media, and part of the formula is not published.
The best possible score is about 4.6.

###  average estimated score for media tests

|  average estimated score for media tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| media |  4.62 | 4.62 | 4.62 | 4.62 | |
| media10 |  4.62 | 4.62 | 4.62 | 4.62 | |
| media_600fr |  4.62 | 4.62 | 4.62 | 4.62 | |
| media_short_long |  4.55 | 4.55 | 4.55 | 4.55 | |
| media_wb |  4.45 | 4.45 | 4.52 | 4.43 | |
| media_wf |  4.57 | 4.59 | 4.54 | 4.56 | |
| media_ws |  4.54 | 4.54 | 4.54 | 4.54 | |
| media_ecn |  4.62 | 4.62 | 4.62 | 4.62 | |
| media_backload |  4.62 | 4.62 | 4.61 | 4.61 | |
| audio_loss |  4.51 | 4.51 | 4.51 | 4.51 | |
| media_loss |  4.60 | 4.61 | 4.61 | 4.57 | |
| media_pause_drop |  4.61 | 4.59 | 4.61 | 4.61 | |
| media_down |  4.22 | 3.96 | 3.91 | 4.22 | |
| media_back |  4.40 | 4.42 | 4.43 | 4.40 | |
| layer_up |  4.62 | 4.61 | 4.62 | 4.60 | |
| audio_squeeze |  3.68 | 3.54 | 3.49 | 3.44 | |
| audio_video_wb |  4.38 | 4.45 | 4.38 | 4.35 | |
| audio_video_cubic |  4.48 | 4.46 | 4.27 | 4.13 | |
| four_calls |  4.50 | 4.58 | 4.56 | 4.53 | |
| media_blackhole |  3.24 | 3.25 | 3.16 | 3.23 | |
| bench_clean |  4.62 | 4.62 | 4.62 | 4.62 | |
| bench_3g |  3.96 | 3.91 | 3.74 | 3.96 | |
| bench_lossy_wifi |  3.80 | 3.77 | 3.81 | 3.77 | |
| bench_low_bw |  3.99 | 3.76 | 3.49 | 3.99 | |
| bench_bw_drop |  4.07 | 4.00 | 3.89 | 4.08 | |

###  worst 10% estimated score for media tests

|  worst 10% estimated score for media tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| media |  4.62 | 4.62 | 4.62 | 4.62 | |
| media10 |  4.62 | 4.62 | 4.62 | 4.62 | |
| media_600fr |  4.62 | 4.62 | 4.62 | 4.62 | |
| media_short_long |  4.55 | 4.55 | 4.55 | 4.55 | |
| media_wb |  4.33 | 4.28 | 4.42 | 4.28 | |
| media_wf |  4.48 | 4.50 | 4.46 | 4.47 | |
| media_ws |  4.54 | 4.54 | 4.54 | 4.54 | |
| media_ecn |  4.62 | 4.62 | 4.62 | 4.62 | |
| media_backload |  4.61 | 4.61 | 4.59 | 4.61 | |
| audio_loss |  4.50 | 4.51 | 4.50 | 4.50 | |
| media_loss |  4.59 | 4.60 | 4.61 | 4.56 | |
| media_pause_drop |  4.61 | 4.60 | 4.61 | 4.61 | |
| media_down |  4.22 | 3.96 | 3.91 | 4.22 | |
| media_back |  4.40 | 4.42 | 4.43 | 4.40 | |
| layer_up |  4.62 | 4.61 | 4.62 | 4.60 | |
| audio_squeeze |  3.58 | 3.51 | 3.47 | 3.42 | |
| audio_video_wb |  4.26 | 4.35 | 4.28 | 4.24 | |
| audio_video_cubic |  4.45 | 4.40 | 4.24 | 3.72 | |
| four_calls |  4.41 | 4.48 | 4.45 | 4.44 | |
| media_blackhole |  3.23 | 3.25 | 3.16 | 3.22 | |
| bench_clean |  4.62 | 4.62 | 4.62 | 4.62 | |
| bench_3g |  3.95 | 3.88 | 3.72 | 3.95 | |
| bench_lossy_wifi |  3.76 | 3.73 | 3.78 | 3.74 | |
| bench_low_bw |  3.99 | 3.75 | 3.46 | 3.99 | |
| bench_bw_drop |  4.06 | 3.98 | 3.86 | 4.06 | |

###  average estimated audio MOS for media tests

|  average estimated audio MOS for media tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| media |  4.41 | 4.41 | 4.41 | 4.41 | |
| media10 |  4.41 | 4.41 | 4.41 | 4.41 | |
| media_600fr |  4.41 | 4.41 | 4.41 | 4.41 | |
| media_wb |  4.41 | 4.41 | 4.41 | 4.41 | |
| media_wf |  4.41 | 4.41 | 4.41 | 4.41 | |
| media_ws |  4.41 | 4.41 | 4.41 | 4.41 | |
| media_ecn |  4.41 | 4.41 | 4.41 | 4.41 | |
| media_backload |  4.41 | 4.41 | 4.41 | 4.41 | |
| audio_loss |  4.34 | 4.34 | 4.34 | 4.34 | |
| media_loss |  4.36 | 4.36 | 4.38 | 4.36 | |
| media_pause_drop |  4.41 | 4.40 | 4.41 | 4.41 | |
| media_down |  4.41 | 4.41 | 4.41 | 4.41 | |
| media_back |  4.41 | 4.41 | 4.41 | 4.41 | |
| layer_up |  4.41 | 4.41 | 4.41 | 4.41 | |
| audio_squeeze |  3.23 | 3.03 | 2.97 | 2.91 | |
| audio_video_wb |  4.41 | 4.41 | 4.41 | 4.41 | |
| audio_video_cubic |  4.41 | 4.41 | 4.41 | 4.40 | |
| four_calls |  4.40 | 4.40 | 4.41 | 4.40 | |
| media_blackhole |  2.84 | 2.84 | 2.84 | 2.84 | |
| bench_clean |  4.41 | 4.41 | 4.41 | 4.41 | |
| bench_3g |  4.36 | 4.35 | 4.37 | 4.36 | |
| bench_lossy_wifi |  3.95 | 4.00 | 4.00 | 3.95 | |
| bench_low_bw |  4.40 | 4.14 | 4.39 | 4.40 | |
| bench_bw_drop |  4.36 | 4.28 | 4.34 | 4.36 | |

###  average estimated video MOS for media tests

|  average estimated video MOS for media tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| media |  4.41 | 4.41 | 4.41 | 4.41 | |
| media10 |  4.41 | 4.41 | 4.41 | 4.41 | |
| media_600fr |  4.41 | 4.41 | 4.41 | 4.41 | |
| media_short_long |  4.41 | 4.41 | 4.41 | 4.41 | |
| media_wb |  3.96 | 3.95 | 4.16 | 3.93 | |
| media_wf |  4.29 | 4.33 | 4.20 | 4.27 | |
| media_ws |  4.15 | 4.15 | 4.15 | 4.15 | |
| media_ecn |  4.41 | 4.41 | 4.41 | 4.41 | |
| media_backload |  4.41 | 4.41 | 4.40 | 4.40 | |
| media_loss |  4.41 | 4.41 | 4.41 | 4.36 | |
| media_pause_drop |  4.41 | 4.35 | 4.41 | 4.41 | |
| media_down |  3.16 | 3.17 | 3.16 | 3.16 | |
| media_back |  3.75 | 3.82 | 3.80 | 3.75 | |
| layer_up |  4.41 | 4.37 | 4.41 | 4.36 | |
| audio_video_wb |  3.96 | 4.13 | 3.91 | 3.84 | |
| audio_video_cubic |  4.15 | 4.13 | 3.60 | 3.59 | |
| four_calls |  4.07 | 4.30 | 4.22 | 4.17 | |
| media_blackhole |  3.64 | 3.65 | 3.42 | 3.59 | |
| bench_clean |  4.41 | 4.41 | 4.41 | 4.41 | |
| bench_3g |  2.46 | 2.42 | 2.37 | 2.46 | |
| bench_lossy_wifi |  2.51 | 2.45 | 2.56 | 2.39 | |
| bench_low_bw |  2.44 | 2.28 | 1.96 | 2.44 | |
| bench_bw_drop |  2.73 | 2.65 | 2.53 | 2.74 | |

###  average estimated lip sync score for media tests

|  average estimated lip sync score for media tests| c4 | bbr | cubic | Dec-30 | Draft05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| media |  5.00 | 5.00 | 5.00 | 5.00 | |
| media10 |  4.99 | 5.00 | 4.99 | 4.99 | |
| media_600fr |  5.00 | 5.00 | 5.00 | 5.00 | |
| media_wb |  4.75 | 4.78 | 4.83 | 4.69 | |
| media_wf |  4.87 | 4.91 | 4.87 | 4.88 | |
| media_ws |  5.00 | 5.00 | 4.99 | 4.97 | |
| media_ecn |  5.00 | 5.00 | 5.00 | 5.00 | |
| media_backload |  4.96 | 4.97 | 4.93 | 4.96 | |
| media_loss |  5.00 | 5.00 | 5.00 | 4.92 | |
| media_pause_drop |  4.90 | 4.94 | 4.95 | 4.90 | |
| media_down |  4.88 | 4.90 | 4.93 | 4.88 | |
| media_back |  4.88 | 4.88 | 4.96 | 4.88 | |
| layer_up |  5.00 | 5.00 | 5.00 | 4.99 | |
| audio_video_wb |  4.33 | 4.42 | 4.37 | 4.32 | |
| audio_video_cubic |  4.56 | 4.50 | 4.32 | 3.70 | |
| four_calls |  4.90 | 4.98 | 4.97 | 4.92 | |
| media_blackhole |  1.84 | 1.85 | 1.77 | 1.83 | |
| bench_clean |  5.00 | 5.00 | 5.00 | 5.00 | |
| bench_3g |  4.99 | 4.94 | 4.83 | 4.99 | |
| bench_lossy_wifi |  4.51 | 4.42 | 4.46 | 4.58 | |
| bench_low_bw |  4.85 | 4.54 | 3.72 | 4.85 | |
| bench_bw_drop |  4.87 | 4.72 | 4.39 | 4.87 | |

# Live Tests {#live-tests}

We need real life tests as well.

## Loopback tests

Loopback tests were performed on Windows, downloading 10GB of data over
a loopback connection. They showed picoquic using C4 achieving a data rate
of 3Gbps, slightly more than the 2.9Gbps achieved when using Cubic or the
2.6 Gbps achieved when using BBR.

## Webex prototype deployments

To do. Write down.

# Security Considerations

This documentation of protocol testing does not have any
particular security considerations.

We did not include specific security oriented tests in this document.

# IANA Considerations

This document has no IANA actions.

--- back

# Acknowledgments
{:numbered="false"}

TODO acknowledge.