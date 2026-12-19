# macOS runtime comparison, 2026-12-19

Kiri, Docker Desktop, OrbStack and Colima on one Apple silicon Mac (M2 Max,
12 cores, 32 GB, macOS 26.6.2, on mains power), **each engine limited to
2 CPUs and 8 GB**, one engine running at a time.

This is the first comparison made from **30 rounds** instead of one run. In
every round each engine ran the full suite once (30 latency samples after 3
warmups, 5 I/O samples, 1 GiB storage writes, 200 MiB stdio transfers,
5-second network streams, 20 containers for density), and the engine order
was shuffled every round so no engine always ran first or last. Every figure
below is the **median of the 30 round medians**.

How the numbers were produced, including every setting changed on the
machine: [How we tested](HOW-WE-TESTED.md).

## Results

Lower is better for times, higher for rates. The leader column compares the
best engine with the runner-up.

| Test | Kiri | Docker Desktop | OrbStack | Colima | Leader |
|---|---:|---:|---:|---:|---|
| `docker run --rm alpine true` | **51.8 ms** | 139 ms | 205 ms | 165 ms | Kiri, 2.69x |
| `docker exec` | **18.2 ms** | 39.9 ms | 32.4 ms | 36.4 ms | Kiri, 1.78x |
| stdout, 200 MB out | **277 MB/s** | 128 MB/s | 96.2 MB/s | 69.9 MB/s | Kiri, 2.16x |
| stdin, 200 MB in | **119 MB/s** | 102 MB/s | 113 MB/s | 102 MB/s | Kiri, 1.05x |
| Build (3 steps, no cache) | 596 ms | **391 ms** | 762 ms | 474 ms | Docker Desktop, 1.21x |
| Pull an image already present | **347 ms** | 1,504 ms | 2,064 ms | 3,431 ms | Kiri, 4.34x |
| Parallel starts | **35.8 /s** | 14.7 /s | 9.60 /s | 11.9 /s | Kiri, 2.43x |
| API: create, start, wait, delete | **2.73 ms** | 76.3 ms | 147 ms | 88.8 ms | Kiri, 27.97x |
| API: exec | **0.60 ms** | 15.1 ms | 13.8 ms | 16.1 ms | Kiri, 23.03x |
| Bind mount write, 1 GB | 1,625 MB/s | 1,481 MB/s | **1,768 MB/s** | 1,349 MB/s | OrbStack, 1.09x |
| Bind mount read, 1 GB | **17,876 MB/s** | 2,560 MB/s | 3,829 MB/s | 2,172 MB/s | Kiri, 4.67x |
| Volume write, 1 GB | **2,250 MB/s** | 1,873 MB/s | 1,971 MB/s | 1,358 MB/s | Kiri, 1.14x |
| Volume read, 1 GB | **19,752 MB/s** | 5,841 MB/s | 4,065 MB/s | 4,622 MB/s | Kiri, 3.38x |
| iperf3, 1 stream | **34.0 Gbit/s** | 1.62 Gbit/s | 33.5 Gbit/s | 2.36 Gbit/s | Kiri, 1.02x |
| iperf3, 4 streams | 43.7 Gbit/s | 1.88 Gbit/s | **47.3 Gbit/s** | 2.39 Gbit/s | OrbStack, 1.08x |
| New HTTP connections | 2,607 req/s | 1,574 req/s | **2,852 req/s** | 1,840 req/s | OrbStack, 1.09x |
| Density, 20 containers | **19.1 /s** | 3.92 /s | 3.51 /s | 4.13 /s | Kiri, 4.63x |

**Kiri leads 13 of 17 tests**, OrbStack 3, Docker Desktop 1, Colima none.
Kiri led every container lifecycle test (`run`, `exec`, parallel starts,
density and both Docker API tests) in every round.

Where Kiri does not lead:

- **Build:** Docker Desktop is fastest, 391 ms against Kiri's 596 ms, in all
  30 rounds. Colima (474 ms) is also ahead of Kiri.
- **Bind mount write, 4-stream iperf3 and new HTTP connections:** OrbStack
  leads by 8 to 9 percent.
- **1-stream iperf3** is a tie between Kiri (34.0 Gbit/s) and OrbStack
  (33.5 Gbit/s); Kiri led 23 of the 29 rounds where both measured it.

Read speeds for Kiri's bind mounts and volumes (17,876 and 19,752 MB/s) read
back a file that was just written, so they mostly measure cache, not disk.
Treat them as an upper bound, as with every read figure here.

## How steady the numbers are

The 25th to 75th percentile of the 30 round medians, and how many rounds each
of the first three engines led. A test counts in a round only when all three
engines measured it in that round. Colima ran its 30 rounds separately (see
[How we tested](HOW-WE-TESTED.md#colima-ran-its-rounds-separately)), so it is
not counted in the rounds led.

| Test | Kiri | Docker Desktop | OrbStack | Colima | Rounds | Rounds led (Kiri / Docker Desktop / OrbStack) |
|---|---:|---:|---:|---:|---:|---|
| `docker run --rm alpine true` (ms) | 48.1 to 54.1 | 138 to 141 | 200 to 209 | 160 to 169 | 30 | 30 / 0 / 0 |
| `docker exec` (ms) | 18.1 to 18.3 | 39.7 to 40.3 | 32.2 to 32.8 | 36.0 to 36.9 | 30 | 30 / 0 / 0 |
| stdout, 200 MB out (MB/s) | 276 to 278 | 126 to 132 | 95.9 to 97.1 | 69.4 to 70.4 | 30 | 30 / 0 / 0 |
| stdin, 200 MB in (MB/s) | 118 to 119 | 102 to 103 | 112 to 113 | 101 to 102 | 30 | 30 / 0 / 0 |
| Build (3 steps, no cache) (ms) | 586 to 604 | 387 to 392 | 739 to 800 | 462 to 483 | 30 | 0 / 30 / 0 |
| Pull an image already present (ms) | 343 to 350 | 1,488 to 1,531 | 2,037 to 2,179 | 3,391 to 3,514 | 30 | 30 / 0 / 0 |
| Parallel starts (/s) | 34.4 to 38.5 | 13.9 to 15.0 | 9.07 to 9.87 | 11.6 to 12.4 | 30 | 30 / 0 / 0 |
| API: create, start, wait, delete (ms) | 2.58 to 2.84 | 75.2 to 77.8 | 142 to 149 | 84.1 to 95.0 | 30 | 30 / 0 / 0 |
| API: exec (ms) | 0.59 to 0.61 | 15.0 to 15.2 | 13.4 to 14.2 | 15.7 to 16.6 | 30 | 30 / 0 / 0 |
| Bind mount write, 1 GB (MB/s) | 1,586 to 1,682 | 1,461 to 1,547 | 1,712 to 1,892 | 1,259 to 1,390 | 29 | 0 / 0 / 29 |
| Bind mount read, 1 GB (MB/s) | 17,797 to 17,947 | 2,544 to 2,577 | 3,796 to 3,942 | 2,105 to 2,199 | 29 | 29 / 0 / 0 |
| Volume write, 1 GB (MB/s) | 1,936 to 2,378 | 1,825 to 1,919 | 1,880 to 2,063 | 1,329 to 1,393 | 29 | 19 / 3 / 7 |
| Volume read, 1 GB (MB/s) | 19,648 to 19,897 | 5,799 to 5,934 | 4,002 to 4,273 | 4,463 to 4,846 | 29 | 29 / 0 / 0 |
| iperf3, 1 stream (Gbit/s) | 33.8 to 34.5 | 1.61 to 1.63 | 33.3 to 33.7 | 2.35 to 2.37 | 29 | 23 / 0 / 6 |
| iperf3, 4 streams (Gbit/s) | 43.5 to 43.9 | 1.87 to 1.90 | 46.6 to 48.2 | 2.38 to 2.41 | 29 | 0 / 0 / 29 |
| New HTTP connections (req/s) | 2,567 to 2,652 | 1,557 to 1,594 | 2,792 to 2,971 | 1,822 to 1,858 | 29 | 5 / 0 / 24 |
| Density, 20 containers (/s) | 19.0 to 19.2 | 3.90 to 3.93 | 3.44 to 3.57 | 4.11 to 4.17 | 29 | 29 / 0 / 0 |



## Compared with earlier results

The [2026-11-03 results](../2026-11-03/comparison.md) came from one run on a
different Mac (M3 Max) with Kiri 0.1.13. Numbers from different machines are
separate measurements, so compare the order of the engines, not the values.
Kiri led most tests then and still does. Two Kiri figures fell further than
the other engines' did between the two machines: parallel starts (176 a
second then, 35.8 now) and build (242 ms then, 596 ms now). They are being
looked into.

**Correction to the earlier Colima bind mount figures.** Colima shares only
the home folder with its VM by default, and suite versions before 1.2.0 put
the bind mount folder in the system temporary folder. Colima then created an
empty folder of the same name inside its VM, so its earlier bind mount
figures (for example 5,235 MB/s read on 2026-11-02) measured the VM's own
disk, not a folder shared with the Mac. Version 1.2.0 puts the folder in the
home folder and fails the test if the file does not reach the Mac. Measured
this way, Colima's bind mount read is 2,172 MB/s.
