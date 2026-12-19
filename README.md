<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/logo/kiri-horizontal-dark.svg">
    <img src="brand/logo/kiri-horizontal-light.svg" alt="Kiri" width="240">
  </picture>
</p>

# Kiri runtime test suite

A portable correctness and performance suite for Kiri and other Docker-compatible
runtimes. It measures lifecycle, direct API, storage, network, and container
density, and writes raw JSON plus a Markdown report for every run.

No Python packages, Kubernetes, root setup, or global cleanup are required.

## Clone and run

Requirements: Python 3.10+, a running Docker-compatible engine and its CLI.
For Kiri, run `kiri setup` once to create the `kiri` Docker context used by the
suite. `iperf3` is optional; install it for throughput tests. Kiri's build
measurement requires the `buildx` plugin and is skipped when it is unavailable.

```sh
git clone https://github.com/libracoder/kiri-bench.git
cd kiri-bench

./kiri-bench doctor --engine kiri
./kiri-bench run --engine kiri --quick
./kiri-bench run --engine kiri --label laptop-a
```

On Windows, use `kiri-bench.cmd` instead of `./kiri-bench`. Direct module
invocation also works: `python3 kiri_bench.py run --engine kiri --quick`.

The quick run caps each category at a few samples, 16 MiB transfers, 32 MiB
storage writes, two-second network streams, and three containers. A full run
uses three warmups per measurement, 30 latency samples, five I/O samples,
200 MiB transfers, 1 GiB storage writes, five-second streams, and 20
containers. Quick runs use one warmup.

## Other engines

```sh
./kiri-bench run --engine docker --quick
./kiri-bench run --engine docker-desktop --quick
./kiri-bench run --engine orbstack --quick
./kiri-bench run --engine podman --quick
./kiri-bench run --engine nerdctl --quick
./kiri-bench run --engine colima --quick
./kiri-bench run --engine docker --command "docker --context my-context" --quick
```

Run one engine at a time. Do not compare results from different machines or
from runs with different options without saying so in the report label.

To benchmark every available engine sequentially and produce a combined report:

```sh
./kiri-bench matrix --quick
./kiri-bench matrix --quick --engines docker-desktop,kiri
```

Matrix runs use identical options, skip missing or stopped engines, and write
per-engine raw results plus `summary.json` and `report.md` in a new matrix
results directory.

One run is one sample of a noisy machine. To compare engines properly, repeat
the comparison over many rounds:

```sh
./kiri-bench series --engines kiri,docker-desktop,orbstack,colima --rounds 30 --settle-load 3
```

Each round runs every engine once, in a new random order (`--seed` repeats an
order). `--settle-load 3` waits before each engine until the one-minute load
average is below 3. `--before` and `--after` run a shell command around each
engine, with `{engine}` replaced by its name, for example to start that
engine and stop the others so only one runs at a time. `--context
engine=name` measures an engine through another Docker context. The series
writes `round-NN/<engine>/` for every run, then `series.md` and `series.json`:
for each test and engine, the median of the round medians with its 25th to
75th percentile, and how many rounds each engine led. A test counts in a
round only when every engine measured it in that round.

## Suites

| Suite | What it checks and measures |
|---|---|
| `lifecycle` | `run`, `exec`, stdin/stdout, uncached three-layer build, warm pull, and parallel starts |
| `api` | Direct create/start/wait/delete and exec over a Unix Docker API socket, without the CLI |
| `storage` | Bind-mount and named-volume writes with `fsync`, then reads |
| `network` | Published-port iperf3 throughput (single and parallel streams) and sequential new HTTP connections |
| `resources` | Container-density timing and a `docker stats` sample |

Use `--suite lifecycle,storage` to select categories. `--warmup`, `--runs`, `--io-runs`,
`--parallel`, `--transfer-mb`, `--storage-mb`, `--net-seconds`,
`--http-requests`, and `--density` change the workload. `--socket` selects the
API socket. Bind-mount tests use a folder in `~/.cache/kiri-bench`, because
some engines (Colima, Lima, Podman machine) share only the home folder with
their VM; `--bind-dir` picks another, and the test fails if the file it
writes does not reach the host. The API suite currently supports Unix sockets, not Windows named
pipes.

Every run creates a new directory such as `results/20261031T120000Z-kiri/`:

- `summary.json`: options, normalized engine/host metadata, measurements, skips;
- `report.md`: the human-readable summary;
- `raw/*.json`: every sample, including failures and density stats;
- `manifest.json`: resources owned by the run, emptied after normal cleanup.

Failed tests are marked `fail` or `partial`; unavailable capabilities are
`skipped`. The command exits nonzero if any measurement fails. Warm-image
semantics are deliberate: the suite never removes an existing image to force a
cold pull. Do not treat a warm pull as registry download performance.

## Reports and comparison

```sh
./kiri-bench report results/20261031T120000Z-kiri
./kiri-bench compare results/run-a/summary.json results/run-b/summary.json
./kiri-bench compare results/run-a/summary.json results/run-b/summary.json --out comparison.md
```

The A/B column is the first engine's median time divided by the second's.
Above 1 means the first is slower; below 1 means it is faster. Compare medians
and p95s, not just means, and repeat runs when the machine is under similar
load.

## Safety and cleanup

The suite uses unique resource names and removes only resources in its own run
manifest. It never prunes, removes user images, kills daemon processes, or
changes host networking. A failed run still attempts cleanup.

```sh
./kiri-bench clean results/20261031T120000Z-kiri/manifest.json
```

`--keep` deliberately leaves test containers, volumes, networks, and the build
image for debugging; use the same manifest to remove them later. Host paths,
usernames, IP addresses, and environment variables are not collected in the
report metadata.

See [the framework and result schema](docs/RESULTS.md) and
[the research basis](docs/RESEARCH.md).

## Published results

### macOS, latest: 2026-12-19

Kiri 0.3.3, Docker Desktop 4.101.0, OrbStack 2.2.4 and Colima 0.10.3 on one
Apple M2 Max Mac, **every engine limited to 2 CPUs and 8 GB**, one engine
running at a time. 30 rounds of the full suite with the engine order shuffled
every round; each figure is the median of the 30 round medians. Lower is
better for times, higher for rates.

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

**Verdict:** Kiri leads 13 of 17 tests, including every container lifecycle
test in every round. Docker Desktop leads build, OrbStack leads bind mount
writes, 4-stream throughput and new HTTP connections, each by 8 to 9 percent.
Kiri's read figures mostly measure cache, not disk.

- [Full comparison, with how steady each figure was](docs/benchmarks/2026-12-19/comparison.md)
- [**How we tested**](docs/benchmarks/2026-12-19/HOW-WE-TESTED.md): machine, versions, settings, the series, and what went wrong

### macOS, 2026-11-03

One run on an M3 Max Mac with Kiri 0.1.13:
[comparison](docs/benchmarks/2026-11-03/comparison.md),
[how we tested](docs/benchmarks/2026-11-03/HOW-WE-TESTED.md),
[PDF](docs/benchmarks/2026-11-03/kiri-bench-macos-2026-11-03.pdf).
Its Colima bind mount figures, and those of 2026-11-02, measured Colima's VM
disk instead of a folder shared with the Mac (suite versions before 1.2.0 put
the folder where Colima does not share it); see the
[correction](docs/benchmarks/2026-12-19/comparison.md#compared-with-earlier-results).

### macOS, 2026-11-02

The first equal-compute run, where Kiri won 11 of 16 tests and failed build
and iperf3 because of the bug fixed above:
[comparison](docs/benchmarks/2026-11-02/comparison.md),
[how we tested](docs/benchmarks/2026-11-02/HOW-WE-TESTED.md),
[PDF](docs/benchmarks/2026-11-02/kiri-bench-macos-2026-11-02.pdf).

### Windows — 2026-11-01

Times are median seconds; rates are per-sample medians.

| Test | Docker Desktop | Kiri | Leader |
|---|---:|---:|---|
| `run` | 0.575s | **0.105s** | **Kiri** |
| `exec` | 0.108s | **0.089s** | **Kiri** |
| Build | 1.675s | 31.592s | Docker Desktop |
| Warm pull | 1.651s | **0.396s** | **Kiri** |
| Volume read | 46.34 MB/s | **290.35 MB/s** | **Kiri** |
| HTTP connections | **201.3 req/s** | 146.3 req/s | Docker Desktop |
| Density | 0.80 containers/s | **3.01 containers/s** | **Kiri** |

### WSL — 2026-11-01

| Test | Docker Engine | Kiri | Leader |
|---|---:|---:|---|
| `run` | 0.845s | **0.176s** | **Kiri** |
| `exec` | 0.181s | **0.158s** | **Kiri** |
| Build | 1.914s | **1.373s** | **Kiri** |
| Warm pull | 2.007s | 2.543s | Docker Engine |
| Volume read | 49.62 MB/s | **188.59 MB/s** | **Kiri** |
| HTTP connections | 2523.3 req/s | **2733.4 req/s** | **Kiri** |
| Parallel iperf3 | 180.14 Gbit/s | **193.81 Gbit/s** | **Kiri** |
| Density | 0.71 containers/s | **2.03 containers/s** | **Kiri** |

**Verdict:** native Windows Kiri is the fastest overall on this machine,
winning most lifecycle, storage, pull, and parallel-start tests. Docker
Desktop leads build and new HTTP connections; WSL Kiri leads direct API and
network measurements. The pause/resume work reduced Kiri's build from 31.59s
to 1.37s, so the original 30-second mirror delay is no longer the bottleneck.
These are local measurements, not universal claims; rerun the suite on your
own hardware before making a decision.

See the [Windows and WSL comparison](docs/benchmarks/2026-11-01/comparison.md) for p95s and skipped capabilities, plus the [build-delay investigation](docs/benchmarks/2026-11-01/build-rerun.md). Follow the [reproduction guide](docs/REPRODUCE.md) to rerun the suite and compare your own results.

## License

Apache License 2.0. See [LICENSE](LICENSE).
