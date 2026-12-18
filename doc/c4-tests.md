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

###  average time for network events tests

|  average time for network events tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| alone |  4588771 | 4685125 | 4470706 | 4566914 | 4637997 |
| alone_200 |  1094803 | 1218978 | 1112747 | 1100517 | 1145841 |
| alone_1_5M |  21747006 | 21509515 | 21504833 | 21739674 | 21681915 |
| alone_512k |  16281645 | 16184192 | 16197378 | 16285277 | 16283457 |
| low_and_up |  7554750 | 7512288 | 8027239 | 7614557 | 8034286 |
| staircase |  14800513 | 14886857 | 14927663 | | |
| up_long_rtt |  16332533 | 15905040 | 19178661 | | |
| false_up |  8327352 | 8250208 | 7883659 | | |
| drop_and_back |  7507319 | 7632787 | 7581767 | 7600876 | 7913757 |
| blackhole |  5655793 | 5803783 | 5803374 | 5633094 | 5672040 |
| short_long |  17465632 | 22877208 | 22305470 | 17349401 | 17796792 |
| satellite |  6923889 | 7116585 | 6704246 | 6899754 | 7154694 |
| satellite_loss |  9899495 | 10237910 | 10307966 | 10132144 | |

###  top 90% time for network events tests

|  top 90% time for network events tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| alone |  4974512 | 4694486 | 4508682 | 4650344 | 4906091 |
| alone_200 |  1104444 | 1220513 | 1113039 | 1104125 | 1193595 |
| alone_1_5M |  21747840 | 21513388 | 21523492 | 21740601 | 21682246 |
| alone_512k |  16282215 | 16211336 | 16221420 | 16286440 | 16285709 |
| low_and_up |  7608482 | 7517345 | 8082173 | 7611500 | 8040922 |
| staircase |  14809739 | 14901149 | 14928258 | | |
| up_long_rtt |  16511933 | 15906888 | 19180506 | | |
| false_up |  8379075 | 8339685 | 7884488 | | |
| drop_and_back |  7510033 | 7643248 | 7596376 | 7611930 | 7924271 |
| blackhole |  5656766 | 5805065 | 5804317 | 5640899 | 5672078 |
| short_long |  17618072 | 22886023 | 22316677 | 17359404 | 17798900 |
| satellite |  6923919 | 7118266 | 6704246 | 6899778 | 7157099 |
| satellite_loss |  10381862 | 10725704 | 10861988 | 10881334 | |

###  average RTT for network events tests

|  average RTT for network events tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| alone |  93272 | 95065 | 128103 | 94508 | 94052 |
| alone_200 |  43052 | 45802 | 56422 | 43005 | 56947 |
| alone_1_5M |  49236 | 64512 | 86494 | 49462 | 50668 |
| alone_512k |  66006 | 96151 | 94942 | 64775 | 62632 |
| low_and_up |  107470 | 117010 | 118972 | 109432 | 109615 |
| staircase |  85370 | 90112 | 91471 | | |
| up_long_rtt |  319203 | 334273 | 353210 | | |
| false_up |  102555 | 123181 | 112692 | | |
| drop_and_back |  116394 | 119646 | 130103 | 117604 | 115077 |
| blackhole |  118591 | 148217 | 103461 | 139598 | 135412 |
| short_long |  192598 | 217631 | 301877 | 192441 | 195044 |
| satellite |  615902 | 726814 | 610161 | 615642 | 601388 |
| satellite_loss |  602946 | 639529 | 603517 | 602698 | |

###  top 90% of RTT + standard deviation for network events tests

|  top 90% of RTT + standard deviation for network events tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| alone |  110920 | 107429 | 168021 | 111967 | 112001 |
| alone_200 |  51797 | 57380 | 74469 | 51439 | 83970 |
| alone_1_5M |  54041 | 75588 | 90865 | 54506 | 59744 |
| alone_512k |  79512 | 103832 | 105800 | 78918 | 73775 |
| low_and_up |  126242 | 134680 | 147281 | 127937 | 128064 |
| staircase |  97258 | 107200 | 109965 | | |
| up_long_rtt |  366399 | 392727 | 429712 | | |
| false_up |  127452 | 157085 | 137620 | | |
| drop_and_back |  142252 | 148780 | 161216 | 143536 | 139505 |
| blackhole |  419953 | 502007 | 256356 | 475526 | 460294 |
| short_long |  233230 | 272227 | 406634 | 232511 | 234671 |
| satellite |  652455 | 896697 | 621271 | 650082 | 602614 |
| satellite_loss |  616646 | 703990 | 609380 | 616074 | |

###  average packet loss rate for network events tests

|  average packet loss rate for network events tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| alone |  0.57% | 1.99% | 2.72% | 0.54% | |
| alone_200 |  0.0% | 0.0% | 2.98% | 0.0% |  |
| alone_1_5M |  0.52% | 0.55% | 10.22% | 0.52% |  |
| alone_512k |  2.62% | 21.14% | 20.52% | 2.85% |  |
| low_and_up |  0.32% | 0.97% | 2.73% | 1.25% |  |
| staircase |  0.1% | 0.57% | 0.77% | | |
| up_long_rtt |  0.01% | 1.63% | 0.24% | | |
| false_up |  2.29% | 6.21% | 1.59% | | |
| drop_and_back |  2.89% | 5.83% | 7.77% | 4.19% |  |
| blackhole |  0.07% | 1.27% | 1.24% | 0.07% |  |
| short_long |  0.01% | 0.13% | 1.88% | 0.01% |  |
| satellite |  0.0% | 6.42% | 0.0% | 0.0% | |
| satellite_loss |  0.99% | 0.99% | 0.99% | 0.99% | |


## Competition

Here the statistics for the compete test cases.

###  average time for compete tests

|  average time for compete tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  3129938 | 4645169 | 2763263 | 2955329 | 2768730 |
| vs_c4 |  4381734 | 6351619 | 5213009 | 4378540 | 4961834 |
| vs_cubic |  4079161 | 6719451 | 4630641 | 3611703 | 4067022 |
| after_c4 |  6162387 | 6706323 | 8222275 | 5320080 | 6216225 |
| before_c4 |  2675805 | 3111032 | 3066982 | 2689670 | 2699634 |
| vs_c4_lg |  20955604 | 21081363 | 23387311 | 21076011 | 21411570 |
| vs_c4_lg2 |  20786930 | 20636237 | 21895843 | 20952145 | 21184515 |
| vs_bbr_lg |  19879191 | 21439672 | 23995723 | 19160944 | 17050469 |
| vs_bbr_lg2 |  19576664 | 18678836 | 22203387 | 20831542 | 17548233 |
| vs_cubic_lg |  18172513 | 20924293 | 21043685 | 17095530 | 18665679 |
| vs_cubic_lg2 |  15848630 | 15831814 | 20907192 | 15748889 | 16228274 |
| cubic_leaves |  15973832 | 16304886 | 16363252 | | |

###  top 90% time for compete tests

|  top 90% time for compete tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  3392915 | 5480879 | 2952190 | 3018668 | 2777054 |
| vs_c4 |  4867823 | 6747874 | 6899101 | 4671162 | 5636359 |
| vs_cubic |  4769982 | 6985815 | 6201707 | 3671581 | 4494984 |
| after_c4 |  7056523 | 6934010 | 9564371 | 5730580 | 6366914 |
| before_c4 |  2965624 | 3405638 | 3433829 | 2748745 | 2844430 |
| vs_c4_lg |  21065474 | 21226424 | 24527538 | 21158172 | 21584135 |
| vs_c4_lg2 |  21056665 | 21375815 | 22366106 | 21149786 | 21244879 |
| vs_bbr_lg |  21112004 | 21592133 | 25170349 | 21122207 | 20844030 |
| vs_bbr_lg2 |  21091162 | 21251813 | 22619375 | 21194332 | 18244846 |
| vs_cubic_lg |  20229175 | 21109222 | 21553098 | 17613993 | 19640302 |
| vs_cubic_lg2 |  16461093 | 16112999 | 21107026 | 15889239 | 17724897 |
| cubic_leaves |  16075342 | 16444721 | 17098080 | | |

###  average RTT for compete tests

|  average RTT for compete tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  106529 | 128831 | 125124 | 105397 | 124492 |
| vs_c4 |  112225 | 122457 | 131259 | 113473 | 113430 |
| vs_cubic |  130987 | 120559 | 132515 | 133483 | 129619 |
| after_c4 |  126344 | 126534 | 114208 | 123031 | 116592 |
| before_c4 |  73717 | 73099 | 76994 | 69807 | 67717 |
| vs_c4_lg |  115196 | 107254 | 116690 | 115312 | 106806 |
| vs_c4_lg2 |  118622 | 126039 | 110939 | 115385 | 118146 |
| vs_bbr_lg |  129702 | 122838 | 123163 | 132254 | 135313 |
| vs_bbr_lg2 |  125308 | 128923 | 112360 | 120331 | 121214 |
| vs_cubic_lg |  131378 | 115731 | 129154 | 132225 | 130672 |
| vs_cubic_lg2 |  126334 | 129151 | 131819 | 127220 | 124708 |
| cubic_leaves |  106644 | 88433 | 117888 | | |

###  top 90% of RTT + standard deviation for compete tests

|  top 90% of RTT + standard deviation for compete tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  141812 | 162599 | 158854 | 133658 | 154005 |
| vs_c4 |  148731 | 158359 | 158627 | 144842 | 152185 |
| vs_cubic |  157542 | 154273 | 162852 | 159405 | 152658 |
| after_c4 |  159723 | 161185 | 153695 | 157426 | 148189 |
| before_c4 |  109696 | 105524 | 109662 | 104193 | 107023 |
| vs_c4_lg |  152511 | 144693 | 150500 | 148898 | 142532 |
| vs_c4_lg2 |  150415 | 153673 | 141049 | 147158 | 151239 |
| vs_bbr_lg |  160649 | 160037 | 154656 | 161562 | 161934 |
| vs_bbr_lg2 |  153919 | 155683 | 143394 | 151059 | 150952 |
| vs_cubic_lg |  152575 | 153000 | 165600 | 152045 | 152277 |
| vs_cubic_lg2 |  150462 | 151559 | 159135 | 151332 | 150050 |
| cubic_leaves |  146913 | 109574 | 156823 | | |

###  average load for compete tests

|  average load for compete tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  69% | 47% | 81% | 71% | 81% |
| vs_c4 |  49% | 31% | 47% | 48% | 46% |
| vs_cubic |  54% | 21% | 50% | 59% | 52% |
| after_c4 |  37% | 29% | 26% | 46% | 38% |
| before_c4 |  61% | 52% | 50% | 62% | 60% |
| vs_c4_lg |  51% | 38% | 36% | 50% | 48% |
| vs_c4_lg2 |  58% | 60% | 40% | 58% | 52% |
| vs_bbr_lg |  62% | 49% | 53% | 65% | 75% |
| vs_bbr_lg2 |  63% | 67% | 25% | 57% | 71% |
| vs_cubic_lg |  69% | 42% | 50% | 72% | 66% |
| vs_cubic_lg2 |  78% | 79% | 54% | 79% | 77% |
| cubic_leaves |  62% | 19% | 50% | | |

###  top 90% load for compete tests

|  top 90% load for compete tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  75% | 55% | 86% | 73% | 82% |
| vs_c4 |  55% | 38% | 62% | 50% | 49% |
| vs_cubic |  64% | 28% | 67% | 60% | 53% |
| after_c4 |  46% | 34% | 35% | 49% | 40% |
| before_c4 |  71% | 58% | 58% | 66% | 62% |
| vs_c4_lg |  55% | 46% | 42% | 52% | 55% |
| vs_c4_lg2 |  61% | 67% | 46% | 61% | 53% |
| vs_bbr_lg |  70% | 55% | 58% | 71% | 83% |
| vs_bbr_lg2 |  72% | 75% | 27% | 61% | 74% |
| vs_cubic_lg |  78% | 57% | 56% | 75% | 69% |
| vs_cubic_lg2 |  82% | 81% | 57% | 81% | 81% |
| cubic_leaves |  76% | 25% | 64% | | |

###  average packet loss rate for compete tests

|  average packet loss rate for compete tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| vs_bbr |  0.9% | 2.11% | 4.58% | 0.19% |  |
| vs_c4 |  2.22% | 2.05% | 9.14% | 1.41% |  |
| vs_cubic |  2.63% | 1.1% | 3.22% | 1.12% | |
| after_c4 |  4.84% | 3.56% | 5.15% | 5.46% |  |
| before_c4 |  4.91% | 1.42% | 4.43% | 6.19% |  |
| vs_c4_lg |  1.59% | 1.18% | 2.35% | 1.23% |  |
| vs_c4_lg2 |  2.82% | 3.34% | 2.75% | 2.79% |  |
| vs_bbr_lg |  1.87% | 1.72% | 1.45% | 1.51% |  |
| vs_bbr_lg2 |  2.34% | 2.2% | 3.4% | 2.2% |  |
| vs_cubic_lg |  0.6% | 0.39% | 0.8% | 0.22% |  |
| vs_cubic_lg2 |  0.95% | 1.15% | 2.39% | 1.02% |  |
| cubic_leaves |  0.51% | 0.19% | 0.93% | | |


## Buffer bloat

Here the statistics for the buffer bloat test cases.

###  average time for buffer bloat tests

|  average time for buffer bloat tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  12856816 | 12995204 | 12618451 | 12781855 | 12794681 |
| bbloat_c4 |  20878182 | 21143975 | 20370051 | 20925065 | 20994353 |
| bbloat_bbr |  19510607 | 21243315 | 15875572 | 17838825 | 14881484 |
| bbloat_cubic |  20921751 | 21136464 | 20705738 | 20985400 | 20660588 |

###  top 90% time for buffer bloat tests

|  top 90% time for buffer bloat tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  12864407 | 12995599 | 12619003 | 12782413 | 12794853 |
| bbloat_c4 |  21007806 | 21437147 | 20735280 | 21013989 | 21067518 |
| bbloat_bbr |  20760843 | 21363500 | 16602799 | 18324203 | 14946487 |
| bbloat_cubic |  21103021 | 21240504 | 20735234 | 21034810 | 20718563 |

###  average RTT for buffer bloat tests

|  average RTT for buffer bloat tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  82095 | 84839 | 183751 | 82053 | 91531 |
| bbloat_c4 |  249865 | 144439 | 628644 | 177777 | 183026 |
| bbloat_bbr |  284627 | 142561 | 298493 | 269501 | 168268 |
| bbloat_cubic |  313725 | 110264 | 665062 | 287392 | 712963 |

###  top 90% of RTT + standard deviation for buffer bloat tests

|  top 90% of RTT + standard deviation for buffer bloat tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  88499 | 96517 | 267323 | 88156 | 137063 |
| bbloat_c4 |  529179 | 289302 | 1070025 | 301165 | 292289 |
| bbloat_bbr |  524019 | 205254 | 535765 | 472311 | 220249 |
| bbloat_cubic |  831679 | 196460 | 1336372 | 521176 | 1068247 |

###  average load for buffer bloat tests

|  average load for buffer bloat tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  96% | 95% | 98% | 97% | 97% |
| bbloat_c4 |  51% | 34% | 56% | 49% | 50% |
| bbloat_bbr |  64% | 49% | 79% | 70% | 83% |
| bbloat_cubic |  49% | 20% | 55% | 48% | 61% |

###  top 90% load for buffer bloat tests

|  top 90% load for buffer bloat tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| bbloat |  96% | 95% | 98% | 97% | 97% |
| bbloat_c4 |  55% | 38% | 64% | 51% | 52% |
| bbloat_bbr |  68% | 54% | 82% | 72% | 84% |
| bbloat_cubic |  56% | 25% | 64% | 48% | 61% |

###  average packet loss rate for buffer bloat tests

No packet loss observed, given the large size of network buffers.


## Wi-Fi

Here the statistics for the wifi test cases.

###  average time for wifi tests

|  average time for wifi tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  3688117 | 4772507 | 4000952 | 3558787 | 3572565 |
| wifi_fade |  5089667 | 5123717 | 5344353 | 5010387 | 5064452 |
| wifi_suspension |  4577139 | 4610053 | 4588754 | 4573573 | 4581278 |
| wifi_bad_bbr |  8064588 | 8475185 | 8726209 | 8515901 | 7136154 |
| wifi_bad_c4 |  10914496 | 11541222 | 11849943 | 11858922 | 10813913 |
| wifi_bad_cubic |  10820862 | 10291237 | 10936228 | 10029481 | 9000711 |

###  top 90% time for wifi tests

|  top 90% time for wifi tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  3977793 | 6207199 | 4229399 | 3785432 | 3793102 |
| wifi_fade |  5388563 | 5305417 | 5515397 | 5329565 | 5291851 |
| wifi_suspension |  4578300 | 4610009 | 4588844 | 4577108 | 4580858 |
| wifi_bad_bbr |  12025080 | 12513022 | 13763974 | 12048889 | 11125580 |
| wifi_bad_c4 |  12321545 | 12844402 | 14150596 | 12534618 | 11991545 |
| wifi_bad_cubic |  12438438 | 12243723 | 14593119 | 12184554 | 11966921 |

###  average RTT for wifi tests

|  average RTT for wifi tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  137599 | 76735 | 94344 | 165853 | 146549 |
| wifi_fade |  146804 | 149257 | 136212 | 151791 | 140240 |
| wifi_suspension |  12623 | 13754 | 27021 | 13027 | 13680 |
| wifi_bad_bbr |  201617 | 206383 | 225828 | 217004 | 197531 |
| wifi_bad_c4 |  219718 | 224899 | 216108 | 214323 | 229368 |
| wifi_bad_cubic |  206199 | 236421 | 196999 | 225640 | 238466 |

###  top 90% of RTT + standard deviation for wifi tests

|  top 90% of RTT + standard deviation for wifi tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  288704 | 156962 | 148688 | 298304 | 260239 |
| wifi_fade |  214752 | 212233 | 181068 | 220627 | 206474 |
| wifi_suspension |  30304 | 34877 | 44644 | 31057 | 31952 |
| wifi_bad_bbr |  323185 | 331751 | 343438 | 327660 | 324265 |
| wifi_bad_c4 |  327285 | 336803 | 340888 | 332473 | 323158 |
| wifi_bad_cubic |  312179 | 323684 | 320817 | 325073 | 321710 |

###  average load for wifi tests

|  average load for wifi tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  95% | 76% | 89% | 99% | 100% |
| wifi_fade |  84% | 83% | 80% | 86% | 87% |
| wifi_suspension |  90% | 89% | 91% | 90% | 90% |
| wifi_bad_bbr |  57% | 53% | 64% | 54% | 64% |
| wifi_bad_c4 |  32% | 31% | 34% | 27% | 39% |
| wifi_bad_cubic |  28% | 35% | 35% | 35% | 46% |

###  top 90% load for wifi tests

|  top 90% load for wifi tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  108% | 98% | 98% | 107% | 106% |
| wifi_fade |  88% | 85% | 85% | 89% | 90% |
| wifi_suspension |  90% | 89% | 91% | 90% | 90% |
| wifi_bad_bbr |  82% | 78% | 106% | 81% | 83% |
| wifi_bad_c4 |  50% | 45% | 52% | 38% | 48% |
| wifi_bad_cubic |  54% | 55% | 70% | 63% | 64% |

###  average packet loss rate for wifi tests

|  average packet loss rate for wifi tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| wifi_bad |  5.42% | 3.66% | 6.78% | 6.02% |  |
| wifi_fade |  2.75% | 2.19% | 2.82% | 3.24% |  |
| wifi_suspension |  0.08% | 0.1% | 2.15% | 0.08% |  |
| wifi_bad_bbr |  7.11% | 5.35% | 14.47% | 8.0% |  |
| wifi_bad_c4 |  10.15% | 8.87% | 11.86% | 10.19% |  |
| wifi_bad_cubic |  5.6% | 5.01% | 5.99% | 5.85% |  |


## ECN

Here the statistics for the ecn test cases.

###  average time for ecn tests

|  average time for ecn tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| ecn |  4662827 | 4662391 | 7923548 | 4480304 | 4651037 |
| ecn_c4 |  10184996 | 7413378 | 14038518 | 11118975 | 11281528 |
| ecn_cubic |  7824691 | 6315326 | 10628842 | 7078152 | 8526561 |
| ecn_bbr |  12857537 | 9941038 | 16760636 | 10370019 | 13254633 |

###  top 90% time for ecn tests

|  top 90% time for ecn tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| ecn |  4705266 | 4663216 | 8094626 | 4480930 | 4652903 |
| ecn_c4 |  11882745 | 7824052 | 15645227 | 12699079 | 12795636 |
| ecn_cubic |  8381502 | 6492136 | 12075298 | 7753903 | 9324633 |
| ecn_bbr |  14034099 | 11192773 | 17790543 | 12402398 | 13532632 |

###  average RTT for ecn tests

|  average RTT for ecn tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| ecn |  83946 | 89661 | 88002 | 83344 | 84426 |
| ecn_c4 |  92139 | 94691 | 91093 | 93693 | 107818 |
| ecn_cubic |  91815 | 93410 | 90196 | 83079 | 114973 |
| ecn_bbr |  93311 | 94596 | 88656 | 81661 | 111076 |

###  top 90% of RTT + standard deviation for ecn tests

|  top 90% of RTT + standard deviation for ecn tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| ecn |  94143 | 102220 | 100690 | 93200 | 94982 |
| ecn_c4 |  108720 | 109797 | 102634 | 118560 | 132703 |
| ecn_cubic |  110524 | 105923 | 98701 | 100824 | 130867 |
| ecn_bbr |  111274 | 111644 | 102530 | 87391 | 135172 |

###  average packet loss rate for ecn tests

|  average packet loss rate for ecn tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| ecn |  0.05% | 1.0% | 2.25% | 0.06% |  |
| ecn_c4 |  0.95% | 0.77% | 0.66% | 2.35% | |
| ecn_cubic |  0.93% | 0.46% | 0.02% | 1.98% |  |
| ecn_bbr |  1.09% | 0.52% | 0.4% | 2.47% |  |


## Media

Here the statistics for the media test cases.

###  average av_latency for media tests

|  average av_latency for media tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| media |  30622 | 30480 | 30431 | 30621 | 30494 |
| media10 |  44528 | 45022 | 46031 | 44528 | 44871 |
| media_600fr |  30715 | 30491 | 30439 | 30714 | 30789 |
| media_short_long |  100811 | 129930 | 101396 | 100812 | 100827 |
| media_wb |  85082 | 84981 | 81857 | 83930 | 84656 |
| media_wf |  83499 | 86080 | 82959 | 82752 | 82615 |
| media_ws |  21861 | 21740 | 22518 | 21876 | 21790 |
| media_ecn |  32377 | 32365 | 32312 | 32219 | 32262 |
| media_backload |  34969 | 44863 | 35331 | 33111 | 32639 |
| audio_loss |  103553 | 103547 | 103547 | 103553 | |
| media_loss |  59124 | 48395 | 49106 | 59005 | |
| media_pause_drop |  69114 | 72312 | 70126 | 69089 | |
| layer_up |  61692 | 51307 | 50757 | 60295 | |
| audio_squeeze |  95212 | 80660 | 108437 | 99644 | |
| audio_video_wb |  90720 | 82869 | 84915 | 95903 | |
| audio_video_cubic |  253446 | 2156478 | 562941 | 145655 | |
| four_calls |  53955 | 57008 | 69120 | 61105 | |

###  top 90% max_latency for media tests

|  top 90% max_latency for media tests| c4 | bbr | cubic | C4-Dec-13 | draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| media |  40986 | 35417 | 33244 | 40926 | 40926 |
| media10 |  71128 | 71128 | 92165 | 71128 | 87527 |
| media_600fr |  41429 | 35417 | 33244 | 41428 | 42514 |
| media_short_long |  111799 | 322091 | 115437 | 111799 | 112263 |
| media_wb |  322584 | 268736 | 267699 | 291293 | 312122 |
| media_wf |  301979 | 297995 | 307084 | 295905 | 290827 |
| media_ws |  197821 | 195521 | 197934 | 197821 | 197834 |
| media_ecn |  45550 | 50996 | 50996 | 45550 | 50966 |
| media_backload |  75423 | 325060 | 84951 | 75815 | 82950 |
| audio_loss |  109906 | 103664 | 103664 | 109906 | |
| media_loss |  380782 | 122822 | 154584 | 397765 | |
| media_pause_drop |  187853 | 240120 | 246538 | 187853 | |
| layer_up |  381966 | 153974 | 112817 | 423910 | |
| audio_squeeze |  899407 | 302507 | 1027158 | 963678 | |
| audio_video_wb |  419270 | 282079 | 349601 | 544223 | |
| audio_video_cubic |  3536045 | 8276429 | 1544405 | 453139 | |
| four_calls |  275803 | 230079 | 262525 | 266237 | |

###  average packet loss rate for media tests

|  average packet loss rate for media tests| c4 | bbr | cubic | c4 Dec 13| draft-05 |
| --------- | ---:| ---:| ---:| ---:| ---:|
| media_wb |  0.32% | 0.26% | 0.22% | 0.28% |  |
| media_wf |  0.06% | 0.06% | 0.05% | 0.06% |  |
| media_ws |  0.38% | 0.39% | 0.39% | 0.38% |   |
| audio_loss |  0.93% | 0.93% | 0.93% | 0.93% | |
| media_loss |  0.75% | 0.89% | 0.94% | 0.76% | |
| media_pause_drop |  0.0% | 0.16% | 0.08% | 0.0% | |
| audio_squeeze |  12.6% | 14.28% | 12.28% | 12.14% | |
| audio_video_wb |  2.93% | 2.41% | 2.71% | 2.82% | |
| audio_video_cubic |  0.21% | 1.75% | 0.31% | 0.01% | |
| four_calls |  0.16% | 0.04% | 0.2% | 0.36% | |


## others

Here the statistics for the other test cases.

| average time | c4 | bbr | cubic |
|----| ---:| ---:| ---:|
| ecn_bbr_lg |  21559910 | 21565687 | 25183873 |
| ecn_c4_lg |  21637261 | 20414526 | 24754598 |
| ecn_cubic_lg |  19335246 | 17026153 | 23059164 |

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