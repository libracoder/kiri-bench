# How we tested: macOS, 2026-12-19

Everything done to produce the [2026-12-19 macOS comparison](comparison.md),
in order, so anyone can repeat it or check it.

## 1. One machine

- Apple M2 Max, 12 cores, 32 GB, macOS 26.6.2, on mains power, kept awake
  for the whole series.
- Versions: Kiri 0.3.3 (the release build), Docker Desktop 4.101.0 (Engine
  29.10.1), OrbStack 2.2.4 (Engine 29.8.2), Colima 0.10.3 with the `vz` VM and
  `virtiofs` mounts (Engine 29.5.2). The same `docker` CLI, 29.8.2, drove
  every engine.
- kiri-bench 1.1.0 for the four-engine series, 1.2.0 for Colima's own series
  (see section 6). The two differ only in where the bind mount folder lives.

## 2. Same compute for every engine: 2 CPUs, 8 GB

Every engine's VM was set to **2 CPUs and 8 GB** and checked with
`docker --context <engine> info` before each run:

| Engine | How it was set | `docker info` |
|---|---|---|
| Kiri | `KIRI_CPUS=2`, `KIRI_MEMORY_MIB=8192` for the daemon | 2 CPUs, 8.0 GiB |
| Docker Desktop | Resources: 2 CPUs, 8 GB, then a restart | 2 CPUs, 7.7 GiB |
| OrbStack | `orb config set cpu 2`, `orb config set memory_mib 8192`, `orb stop`, `orb start` | 2 CPUs, 7.8 GiB |
| Colima | `colima start --cpu 2 --memory 8 --vm-type vz --mount-type virtiofs` | 2 CPUs, 7.7 GiB |

Kiri ran as a separate copy of the 0.3.3 release with its own data folder,
reached through its own `docker` context, so the Kiri already installed on
the machine was not touched.

## 3. One engine at a time, nothing running inside it

- Only the engine under test was running. Before each engine's run the
  other three were stopped, and after its run it was stopped again.
- OrbStack had 21 containers of other work. They were stopped for the
  series and started again afterwards. The other engines had no containers.
- Before each run the script waited for the machine to settle: 30 seconds,
  then until the one-minute load average was below 3 (at most 2.5 minutes
  more). Colima's own series used the suite's `--settle-load 3`.

## 4. Same images, already present

`alpine`, `nginx:alpine` and `networkstatic/iperf3` were pulled into every
engine once before the series, from a registry mirror, and tagged with their
usual names. No test removes them, so every run used warm images. The warm
pull test still asks Docker Hub whether `alpine` changed, so it depends on
that connection.

## 5. The series

30 rounds. In each round the four engines ran in a new random order, each
running the full suite once with the defaults:

| Option | Value |
|---|---|
| Latency samples (`--runs`) | 30, after 3 warmups |
| I/O samples (`--io-runs`) | 5 |
| stdio transfers (`--transfer-mb`) | 200 MiB |
| Storage writes (`--storage-mb`) | 1 GiB, with `fsync` |
| Network streams (`--net-seconds`) | 5 seconds; 4 streams for the parallel test |
| HTTP connections (`--http-requests`) | 200 |
| Density (`--density`) | 20 containers |

A round took 19 to 27 minutes; the series ran overnight from 18 to
19 December. Each figure in the comparison is the median of the round
medians, with the 25th to 75th percentile beside it.

The same series can now be run with the suite itself:

```sh
./kiri-bench series --engines kiri,docker-desktop,orbstack,colima \
  --rounds 30 --settle-load 3 --label macos-2cpu-8gb
```

`--before` and `--after` take a shell command run around each engine
(`{engine}` is replaced by its name), for example a script that starts that
engine and stops the others.

## 6. Colima ran its rounds separately

In the four-engine series Colima ran 17 rounds, the last two with failures,
and then its VM would not start: its disk was full. Suite 1.1.0 put the bind mount test folder in
the system temporary folder, which Colima does not share with its VM by
default. Colima created an empty folder of that name inside the VM instead,
so each run left a 1 GiB file on the VM's disk and the bind mount figures
measured the VM's own disk.

We checked all four engines by writing a file through a bind mount of the
temporary folder and looking for it on the Mac. Kiri, Docker Desktop and
OrbStack all wrote through to the Mac; Colima did not. So only Colima's
figures were affected.

Suite 1.2.0 puts the folder in `~/.cache/kiri-bench` (change it with
`--bind-dir`) and fails the bind mount test if the file does not reach the
Mac. The leftover files were removed from Colima's VM, and on 19 December
Colima ran 30 more rounds on its own with suite 1.2.0, the other three
engines stopped. Colima's figures in the comparison all come from those 30
rounds, and it is not counted in the rounds led.

## 7. What went wrong during the series

- OrbStack, round 3: one of the five warm pull samples timed out waiting
  for Docker Hub. The other four count.
- OrbStack, round 21: the pull before the storage tests timed out waiting
  for Docker Hub, so that run stopped after the Docker API tests. Its
  storage, network and density tests have 29 rounds, and in round 21 those
  tests are left out for every engine.
- No other samples failed.

## 8. What was published

The two pages in this folder. Raw per-sample results are kept, not
published.
