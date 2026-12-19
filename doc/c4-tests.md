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

For each simulation scenario, we measure up to 4 different metrics:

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

The 4 different metrics and their variants do not make sense for
all scenarios:

  - we monitor the execution time for all scenarios except the media
    scenarios, for which the execution time is fixed by the scenario.
  
  - we monitor the RTT for all scenarios except the media
    scenarios, for which the frame latency provides better information.
  
  - for the media transmission tests, we only monitor the frame latency;
    we do not monitor the frame latency for the other test scenarios.
  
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

Here is a collection of statistics on all test cases.# Statistics
Here is a collection of statistics on all test cases.

## Reaction to network events

Here the statistics for the network events test cases.

###  average time (s) for network events tests

|  average time (s) for network events tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| alone |  4.60 | 4.69 | 4.49 | 4.64 |
| alone_200 |  1.10 | 1.22 | 1.11 | 1.15 |
| alone_1_5M |  21.75 | 21.51 | 21.51 | 21.68 |
| alone_512k |  16.28 | 16.18 | 16.20 | 16.28 |
| low_and_up |  7.55 | 7.51 | 8.06 | 8.03 |
| staircase |  14.83 | 14.90 | 14.93 | |
| up_long_rtt |  16.38 | 16.01 | 16.88 | |
| false_up |  8.33 | 8.24 | 7.65 | |
| drop_and_back |  7.51 | 7.64 | 7.59 | 7.91 |
| blackhole |  5.66 | 5.80 | 5.77 | 5.67 |
| short_long |  17.44 | 22.86 | 22.30 | 17.80 |
| satellite |  6.85 | 7.05 | 6.64 | 7.15 |
| satellite_loss |  9.74 | 9.38 | 9.25 | |

###  top 90% time (s) for network events tests

|  top 90% time (s) for network events tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| alone |  4.90 | 4.72 | 4.55 | 4.91 |
| alone_200 |  1.10 | 1.22 | 1.11 | 1.19 |
| alone_1_5M |  21.75 | 21.51 | 21.51 | 21.68 |
| alone_512k |  16.28 | 16.19 | 16.26 | 16.29 |
| low_and_up |  7.56 | 7.52 | 8.08 | 8.04 |
| staircase |  14.84 | 14.90 | 14.93 | |
| up_long_rtt |  16.39 | 16.01 | 16.88 | |
| false_up |  8.33 | 8.33 | 7.66 | |
| drop_and_back |  7.51 | 7.65 | 7.60 | 7.92 |
| blackhole |  5.66 | 5.81 | 5.77 | 5.67 |
| short_long |  17.50 | 22.89 | 22.32 | 17.80 |
| satellite |  6.85 | 7.05 | 6.64 | 7.16 |
| satellite_loss |  10.64 | 9.38 | 10.06 | |

###  average RTT (ms) for network events tests

|  average RTT (ms) for network events tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| alone |  93 | 95 | 142 | 94 |
| alone_200 |  43 | 46 | 56 | 57 |
| alone_1_5M |  49 | 64 | 86 | 51 |
| alone_512k |  66 | 96 | 95 | 63 |
| low_and_up |  107 | 117 | 119 | 110 |
| staircase |  85 | 90 | 91 | |
| up_long_rtt |  320 | 348 | 366 | |
| false_up |  102 | 124 | 125 | |
| drop_and_back |  116 | 119 | 130 | 115 |
| blackhole |  119 | 148 | 128 | 135 |
| short_long |  193 | 218 | 302 | 195 |
| satellite |  630 | 727 | 612 | 601 |
| satellite_loss |  631 | 647 | 607 | |

###  top 90% of RTT + standard deviation (ms) for network events tests

|  top 90% of RTT + standard deviation (ms) for network events tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| alone |  111 | 107 | 171 | 112 |
| alone_200 |  52 | 57 | 74 | 84 |
| alone_1_5M |  54 | 76 | 91 | 60 |
| alone_512k |  80 | 104 | 106 | 74 |
| low_and_up |  124 | 135 | 146 | 128 |
| staircase |  97 | 107 | 110 | |
| up_long_rtt |  367 | 404 | 447 | |
| false_up |  128 | 158 | 156 | |
| drop_and_back |  142 | 148 | 161 | 140 |
| blackhole |  420 | 503 | 303 | 460 |
| short_long |  233 | 272 | 407 | 235 |
| satellite |  690 | 903 | 626 | 603 |
| satellite_loss |  700 | 713 | 617 | |

###  average packet loss rate for network events tests

|  average packet loss rate for network events tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| alone |  0.57% | 2.02% | 5.64% |  |
| alone_200 |  0.0% | 0.0% | 3.08% |  |
| alone_1_5M |  0.52% | 0.54% | 10.21% |  |
| alone_512k |  2.65% | 21.24% | 20.52% |  |
| low_and_up |  0.32% | 0.96% | 2.78% | |
| staircase |  0.07% | 0.53% | 0.77% | |
| up_long_rtt |  0.01% | 2.37% | 0.51% | |
| false_up |  1.0% | 6.75% | 1.93% | |
| drop_and_back |  2.88% | 5.86% | 7.76% |  |
| blackhole |  0.07% | 1.24% | 4.85% | |
| short_long |  0.01% | 0.13% | 1.92% | |
| satellite |  0.0% | 7.24% | 0.0% | |
| satellite_loss |  0.99% | 0.99% | 0.99% | |


## Competition

Here the statistics for the compete test cases.

###  average time (s) for compete tests

|  average time (s) for compete tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| vs_bbr |  3.13 | 4.64 | 2.76 | 2.77 |
| vs_c4 |  4.38 | 6.33 | 5.27 | 4.96 |
| vs_cubic |  4.05 | 6.73 | 4.60 | 4.07 |
| after_c4 |  6.17 | 6.73 | 8.15 | 6.22 |
| before_c4 |  2.70 | 3.10 | 3.18 | 2.70 |
| vs_c4_lg |  20.95 | 21.11 | 23.43 | 21.41 |
| vs_c4_lg2 |  20.82 | 20.64 | 21.96 | 21.18 |
| vs_bbr_lg |  19.97 | 21.43 | 24.16 | 17.05 |
| vs_bbr_lg2 |  19.49 | 18.71 | 22.21 | 17.55 |
| vs_cubic_lg |  18.15 | 20.94 | 21.06 | 18.67 |
| vs_cubic_lg2 |  15.85 | 15.84 | 20.89 | 16.23 |
| cubic_leaves |  15.96 | 16.35 | 16.38 | |

###  top 90% time (s) for compete tests

|  top 90% time (s) for compete tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| vs_bbr |  3.41 | 5.45 | 2.89 | 2.78 |
| vs_c4 |  4.85 | 6.71 | 7.18 | 5.64 |
| vs_cubic |  4.74 | 6.97 | 6.01 | 4.49 |
| after_c4 |  6.93 | 6.93 | 9.21 | 6.37 |
| before_c4 |  3.08 | 3.39 | 4.16 | 2.84 |
| vs_c4_lg |  21.04 | 21.24 | 24.78 | 21.58 |
| vs_c4_lg2 |  21.07 | 21.52 | 22.39 | 21.24 |
| vs_bbr_lg |  21.08 | 21.56 | 25.37 | 20.84 |
| vs_bbr_lg2 |  21.02 | 21.23 | 22.66 | 18.24 |
| vs_cubic_lg |  19.86 | 21.05 | 21.65 | 19.64 |
| vs_cubic_lg2 |  16.44 | 16.16 | 21.09 | 17.72 |
| cubic_leaves |  16.07 | 16.46 | 17.14 | |

###  average RTT (ms) for compete tests

|  average RTT (ms) for compete tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| vs_bbr |  107 | 128 | 133 | 124 |
| vs_c4 |  113 | 123 | 132 | 113 |
| vs_cubic |  131 | 120 | 132 | 130 |
| after_c4 |  125 | 126 | 114 | 117 |
| before_c4 |  73 | 73 | 77 | 68 |
| vs_c4_lg |  115 | 107 | 117 | 107 |
| vs_c4_lg2 |  118 | 126 | 111 | 118 |
| vs_bbr_lg |  129 | 123 | 124 | 135 |
| vs_bbr_lg2 |  125 | 129 | 112 | 121 |
| vs_cubic_lg |  131 | 113 | 129 | 131 |
| vs_cubic_lg2 |  126 | 129 | 132 | 125 |
| cubic_leaves |  108 | 89 | 117 | |

###  top 90% of RTT + standard deviation (ms) for compete tests

|  top 90% of RTT + standard deviation (ms) for compete tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| vs_bbr |  143 | 162 | 165 | 154 |
| vs_c4 |  150 | 159 | 159 | 152 |
| vs_cubic |  158 | 153 | 163 | 153 |
| after_c4 |  160 | 161 | 153 | 148 |
| before_c4 |  110 | 106 | 109 | 107 |
| vs_c4_lg |  153 | 145 | 151 | 143 |
| vs_c4_lg2 |  149 | 154 | 141 | 151 |
| vs_bbr_lg |  161 | 160 | 159 | 162 |
| vs_bbr_lg2 |  154 | 156 | 143 | 151 |
| vs_cubic_lg |  152 | 152 | 165 | 152 |
| vs_cubic_lg2 |  150 | 152 | 160 | 150 |
| cubic_leaves |  150 | 110 | 156 | |

###  average load for compete tests

|  average load for compete tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| vs_bbr |  69% | 47% | 83% | 81% |
| vs_c4 |  49% | 32% | 46% | 46% |
| vs_cubic |  54% | 20% | 50% | 52% |
| after_c4 |  37% | 28% | 26% | 38% |
| before_c4 |  61% | 52% | 48% | 60% |
| vs_c4_lg |  51% | 37% | 35% | 48% |
| vs_c4_lg2 |  57% | 60% | 40% | 52% |
| vs_bbr_lg |  62% | 49% | 53% | 75% |
| vs_bbr_lg2 |  64% | 67% | 26% | 71% |
| vs_cubic_lg |  69% | 39% | 50% | 66% |
| vs_cubic_lg2 |  78% | 79% | 55% | 77% |
| cubic_leaves |  63% | 18% | 50% | |

###  top 90% load for compete tests

|  top 90% load for compete tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| vs_bbr |  74% | 55% | 88% | 82% |
| vs_c4 |  55% | 37% | 61% | 49% |
| vs_cubic |  65% | 28% | 67% | 53% |
| after_c4 |  46% | 34% | 33% | 40% |
| before_c4 |  71% | 58% | 56% | 62% |
| vs_c4_lg |  55% | 45% | 44% | 55% |
| vs_c4_lg2 |  62% | 66% | 46% | 53% |
| vs_bbr_lg |  71% | 55% | 58% | 83% |
| vs_bbr_lg2 |  72% | 75% | 28% | 74% |
| vs_cubic_lg |  77% | 56% | 57% | 69% |
| vs_cubic_lg2 |  82% | 81% | 58% | 81% |
| cubic_leaves |  77% | 24% | 65% | |

###  average packet loss rate for compete tests

|  average packet loss rate for compete tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| vs_bbr |  0.86% | 2.09% | 7.33% |  |
| vs_c4 |  2.18% | 2.04% | 9.28% |  |
| vs_cubic |  2.71% | 1.15% | 3.18% |  |
| after_c4 |  4.87% | 3.6% | 5.03% |  |
| before_c4 |  4.66% | 1.51% | 4.61% |  |
| vs_c4_lg |  1.5% | 1.14% | 2.39% |  |
| vs_c4_lg2 |  2.66% | 3.41% | 2.74% |  |
| vs_bbr_lg |  1.84% | 1.71% | 2.06% |  |
| vs_bbr_lg2 |  2.35% | 2.24% | 3.44% |  |
| vs_cubic_lg |  0.57% | 0.44% | 0.83% |  |
| vs_cubic_lg2 |  0.92% | 1.14% | 2.4% |  |
| cubic_leaves |  0.53% | 0.22% | 0.93% | |


## Buffer bloat

Here the statistics for the buffer bloat test cases.

###  average time (s) for buffer bloat tests

|  average time (s) for buffer bloat tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| bbloat |  12.86 | 12.99 | 12.58 | 12.79 |
| bbloat_c4 |  20.87 | 21.17 | 20.31 | 20.99 |
| bbloat_bbr |  19.61 | 21.25 | 15.02 | 14.88 |
| bbloat_cubic |  20.91 | 21.22 | 20.71 | 20.66 |

###  top 90% time (s) for buffer bloat tests

|  top 90% time (s) for buffer bloat tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| bbloat |  12.86 | 12.99 | 12.58 | 12.79 |
| bbloat_c4 |  20.98 | 21.48 | 20.74 | 21.07 |
| bbloat_bbr |  20.69 | 21.42 | 15.73 | 14.95 |
| bbloat_cubic |  21.10 | 21.39 | 20.74 | 20.72 |

###  average RTT (ms) for buffer bloat tests

|  average RTT (ms) for buffer bloat tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| bbloat |  82 | 85 | 219 | 92 |
| bbloat_c4 |  246 | 145 | 624 | 183 |
| bbloat_bbr |  277 | 143 | 305 | 168 |
| bbloat_cubic |  323 | 106 | 665 | 713 |

###  top 90% of RTT + standard deviation (ms) for buffer bloat tests

|  top 90% of RTT + standard deviation (ms) for buffer bloat tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| bbloat |  88 | 96 | 310 | 137 |
| bbloat_c4 |  556 | 288 | 1053 | 292 |
| bbloat_bbr |  499 | 207 | 513 | 220 |
| bbloat_cubic |  836 | 188 | 1344 | 1068 |

###  average load for buffer bloat tests

|  average load for buffer bloat tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| bbloat |  96% | 95% | 98% | 97% |
| bbloat_c4 |  51% | 34% | 56% | 50% |
| bbloat_bbr |  64% | 49% | 83% | 83% |
| bbloat_cubic |  49% | 16% | 55% | 61% |

###  top 90% load for buffer bloat tests

|  top 90% load for buffer bloat tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| bbloat |  96% | 95% | 98% | 97% |
| bbloat_c4 |  56% | 38% | 64% | 52% |
| bbloat_bbr |  67% | 54% | 86% | 84% |
| bbloat_cubic |  56% | 21% | 64% | 61% |

###  average packet loss rate for buffer bloat tests

No loss, given buffer size.


## Wi-Fi

Here the statistics for the wifi test cases.

###  average time (s) for wifi tests

|  average time (s) for wifi tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| wifi_bad |  3.70 | 4.80 | 4.08 | 3.57 |
| wifi_fade |  5.07 | 5.13 | 5.27 | 5.06 |
| wifi_suspension |  4.57 | 4.61 | 4.59 | 4.58 |
| wifi_bad_bbr |  8.21 | 9.00 | 8.53 | 7.14 |
| wifi_bad_c4 |  11.09 | 11.47 | 11.45 | 10.81 |
| wifi_bad_cubic |  10.18 | 9.83 | 10.53 | 9.00 |

###  top 90% time (s) for wifi tests

|  top 90% time (s) for wifi tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| wifi_bad |  4.12 | 6.59 | 4.35 | 3.79 |
| wifi_fade |  5.37 | 5.30 | 5.43 | 5.29 |
| wifi_suspension |  4.58 | 4.61 | 4.60 | 4.58 |
| wifi_bad_bbr |  12.13 | 12.54 | 14.05 | 11.13 |
| wifi_bad_c4 |  12.25 | 13.01 | 14.31 | 11.99 |
| wifi_bad_cubic |  12.29 | 12.26 | 13.74 | 11.97 |

###  average RTT (ms) for wifi tests

|  average RTT (ms) for wifi tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| wifi_bad |  138 | 78 | 93 | 147 |
| wifi_fade |  146 | 150 | 140 | 140 |
| wifi_suspension |  14 | 14 | 27 | 14 |
| wifi_bad_bbr |  199 | 207 | 219 | 198 |
| wifi_bad_c4 |  217 | 227 | 217 | 229 |
| wifi_bad_cubic |  218 | 238 | 205 | 238 |

###  top 90% of RTT + standard deviation (ms) for wifi tests

|  top 90% of RTT + standard deviation (ms) for wifi tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| wifi_bad |  279 | 153 | 148 | 260 |
| wifi_fade |  208 | 212 | 188 | 206 |
| wifi_suspension |  32 | 35 | 45 | 32 |
| wifi_bad_bbr |  324 | 330 | 332 | 324 |
| wifi_bad_c4 |  331 | 337 | 343 | 323 |
| wifi_bad_cubic |  316 | 327 | 319 | 322 |

###  average load for wifi tests

|  average load for wifi tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| wifi_bad |  95% | 76% | 87% | 100% |
| wifi_fade |  84% | 83% | 83% | 87% |
| wifi_suspension |  90% | 89% | 91% | 90% |
| wifi_bad_bbr |  55% | 49% | 67% | 64% |
| wifi_bad_c4 |  31% | 31% | 36% | 39% |
| wifi_bad_cubic |  35% | 39% | 36% | 46% |

###  top 90% load for wifi tests

|  top 90% load for wifi tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| wifi_bad |  105% | 97% | 97% | 106% |
| wifi_fade |  88% | 85% | 89% | 90% |
| wifi_suspension |  90% | 89% | 91% | 90% |
| wifi_bad_bbr |  81% | 80% | 104% | 83% |
| wifi_bad_c4 |  48% | 44% | 60% | 48% |
| wifi_bad_cubic |  63% | 57% | 64% | 64% |

###  average packet loss rate for wifi tests

|  average packet loss rate for wifi tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| wifi_bad |  5.44% | 4.08% | 6.57% |   |
| wifi_fade |  2.64% | 2.14% | 4.88% |   |
| wifi_suspension |  0.08% | 0.1% | 2.19% |  |
| wifi_bad_bbr |  6.98% | 6.04% | 14.65% |   |
| wifi_bad_c4 |  10.13% | 9.07% | 12.78% |   |
| wifi_bad_cubic |  5.38% | 5.02% | 5.36% |   |


## ECN

Here the statistics for the ecn test cases.

###  average time (s) for ecn tests

|  average time (s) for ecn tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| ecn |  4.67 | 4.66 | 7.89 | 4.65 |
| ecn_c4 |  10.17 | 7.41 | 14.25 | 11.28 |
| ecn_cubic |  7.79 | 6.32 | 10.79 | 8.53 |
| ecn_bbr |  13.24 | 9.67 | 16.59 | 13.25 |
| ecn_c4_lg |  21.64 | 20.39 | 24.95 | |
| ecn_cubic_lg |  19.37 | 17.06 | 23.19 | |
| ecn_bbr_lg |  21.52 | 21.48 | 25.31 | |

###  top 90% time (s) for ecn tests

|  top 90% time (s) for ecn tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| ecn |  4.73 | 4.66 | 8.03 | 4.65 |
| ecn_c4 |  11.55 | 7.75 | 15.67 | 12.80 |
| ecn_cubic |  8.44 | 6.45 | 12.39 | 9.32 |
| ecn_bbr |  14.25 | 10.55 | 17.72 | 13.53 |
| ecn_c4_lg |  21.95 | 22.27 | 26.11 | |
| ecn_cubic_lg |  20.91 | 17.78 | 24.63 | |
| ecn_bbr_lg |  21.88 | 22.41 | 26.68 | |

###  average RTT (ms) for ecn tests

|  average RTT (ms) for ecn tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| ecn |  84 | 90 | 88 | 84 |
| ecn_c4 |  92 | 95 | 91 | 108 |
| ecn_cubic |  93 | 94 | 90 | 115 |
| ecn_bbr |  93 | 95 | 89 | 111 |
| ecn_c4_lg |  88 | 93 | 88 | |
| ecn_cubic_lg |  90 | 91 | 91 | |
| ecn_bbr_lg |  87 | 92 | 88 | |

###  top 90% of RTT + standard deviation (ms) for ecn tests

|  top 90% of RTT + standard deviation (ms) for ecn tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| ecn |  94 | 102 | 101 | 95 |
| ecn_c4 |  108 | 110 | 103 | 133 |
| ecn_cubic |  112 | 106 | 99 | 131 |
| ecn_bbr |  112 | 112 | 103 | 135 |
| ecn_c4_lg |  101 | 105 | 97 | |
| ecn_cubic_lg |  100 | 102 | 100 | |
| ecn_bbr_lg |  99 | 105 | 97 | |

###  average packet loss rate for ecn tests

|  average packet loss rate for ecn tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| ecn |  0.06% | 1.0% | 2.24% | |
| ecn_c4 |  0.94% | 0.74% | 0.62% |  |
| ecn_cubic |  1.39% | 0.48% | 0.02% |   |
| ecn_bbr |  1.17% | 0.51% | 0.42% |   |
| ecn_c4_lg |  0.96% | 1.03% | 1.07% | |
| ecn_cubic_lg |  0.38% | 0.37% | 0.51% | |
| ecn_bbr_lg |  0.73% | 0.79% | 1.58% | |


## Media

Here the statistics for the media test cases.

###  average av_latency (ms) for media tests

|  average av_latency (ms) for media tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| media |  31 | 30 | 30 | 30 |
| media10 |  45 | 45 | 46 | 45 |
| media_600fr |  31 | 30 | 30 | 31 |
| media_short_long |  101 | 130 | 101 | 101 |
| media_wb |  84 | 86 | 79 | 85 |
| media_wf |  85 | 83 | 84 | 83 |
| media_ws |  22 | 22 | 23 | 22 |
| media_ecn |  32 | 32 | 32 | 32 |
| media_backload |  35 | 45 | 35 | 33 |
| audio_loss |  104 | 104 | 104 | |
| media_loss |  58 | 48 | 47 | |
| media_pause_drop |  69 | 72 | 70 | |
| layer_up |  60 | 51 | 51 | |
| audio_squeeze |  95 | 81 | 108 | |
| audio_video_wb |  90 | 83 | 85 | |
| audio_video_cubic |  249 | 2112 | 557 | |
| four_calls |  54 | 57 | 69 | |
| media_blackhole |  245 | | | |

###  top 90% max_latency (ms) for media tests

|  top 90% max_latency (ms) for media tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| media |  41 | 35 | 33 | 41 |
| media10 |  71 | 71 | 92 | 88 |
| media_600fr |  42 | 35 | 33 | 43 |
| media_short_long |  112 | 322 | 115 | 112 |
| media_wb |  286 | 270 | 256 | 312 |
| media_wf |  281 | 301 | 307 | 291 |
| media_ws |  198 | 196 | 198 | 198 |
| media_ecn |  46 | 51 | 51 | 51 |
| media_backload |  74 | 329 | 84 | 83 |
| audio_loss |  110 | 104 | 104 | |
| media_loss |  414 | 127 | 117 | |
| media_pause_drop |  188 | 240 | 247 | |
| layer_up |  380 | 154 | 113 | |
| audio_squeeze |  901 | 310 | 1027 | |
| audio_video_wb |  496 | 293 | 342 | |
| audio_video_cubic |  3096 | 8266 | 1660 | |
| four_calls |  276 | 235 | 267 | |
| media_blackhole |  1271 | | | |

###  average packet loss rate for media tests

|  average packet loss rate for media tests| c4 | bbr | cubic | draft05 |
| --------- | ---:| ---:| ---:| ---:|
| media_wb |  0.3% | 0.25% | 0.24% |   |
| media_wf |  0.07% | 0.05% | 0.06% |   |
| media_ws |  0.38% | 0.39% | 0.39% |   |
| audio_loss |  0.93% | 0.93% | 0.93% | |
| media_loss |  0.76% | 0.81% | 0.92% | |
| media_pause_drop |  0.0% | 0.16% | 0.08% | |
| audio_squeeze |  12.75% | 14.32% | 12.32% | |
| audio_video_wb |  2.9% | 2.46% | 2.82% | |
| audio_video_cubic |  0.22% | 1.72% | 0.28% | |
| four_calls |  0.16% | 0.04% | 0.19% | |
| media_blackhole |  3.58% | | | |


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