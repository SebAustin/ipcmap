# Building and running the QNX 8.0 Target

How the Target used for every Trace in this repository was built, on an Apple Silicon Mac. QNX SDP 8.0 does not support macOS or ARM hosts, so the toolchain runs in a Linux container and the Target runs in QEMU.

This repository contains no QNX software. You need your own QNX SDP 8.0 licence, which is free for non-commercial use through QNX Everywhere.

## What was used

| | |
|---|---|
| QNX version | QNX SDP 8.0 (Target reports `QNX 8.0.0`, kernel 2.8.0) |
| Target | QEMU `virt-7.2` machine, `cortex-a57`, 2 CPUs, 1 GB, architecture `aarch64le` |
| Toolchain | `qcc` 12.2.0 from the QNX SDP Host Tools (Linux 64-bit), run in an `ubuntu:22.04` `linux/amd64` container |
| Host | macOS on Apple Silicon, Docker Desktop, QEMU 11.1 from Homebrew |

## 1. Install the SDP

1. Request the free licence at qnx.com/getqnx, then accept it and deploy it to yourself in the myQNX License Manager.
2. Install QNX Software Center, sign in, and install **QNX Software Development Platform 8.0** to `~/qnx800`.
3. Add these packages to that installation. In Software Center they are on the Available tab; from a shell, use `qnxsoftwarecenter_clt -destination ~/qnx800 -installPackage <ids>`.

| Package | Why |
|---|---|
| `com.qnx.qnx800.host.linux.x86_64` | The compiler and host tools. Without it there is no `qnxsdp-env.sh`. |
| `com.qnx.qnx800.host.mkqnximage` | Builds the Target image. |
| `com.qnx.qnx800.target.qemuvirt` | Provides `startup-qemu-virt`, needed to boot an ARM Target in QEMU. |
| `com.qnx.qnx800.target.driver.virtio`, `com.qnx.qnx800.target.net.devsvirtio` | Disk and network drivers for the QEMU machine. |

## 2. Build the Demo Workload

```bash
tools/qnx make -C demo ARCH=aarch64le
```

`tools/qnx` runs any command inside the build container with the SDP mounted. The first run builds the container image. The licence folder `~/.qnx/license` is mounted too, and must be writable because the toolchain takes a lock file in it.

## 3. Build the Target image

```bash
mkdir -p target-vm
ssh-keygen -q -t ed25519 -N '' -f target-vm/id_target
docker run --rm --platform linux/amd64 \
    -v ~/qnx800:/qnx800 -v ~/.qnx/license:/root/.qnx/license \
    -v "$PWD":/work -w /work/target-vm ipcmap-qnx-build \
    mkqnximage --type=qemu --arch=aarch64le --noprompt \
    --ssh-ident=/work/target-vm/id_target.pub
```

`target-vm/` holds QNX software and a private key. It is ignored by git.

## 4. Boot it

```bash
brew install qemu
tools/run-target
```

The console goes to `target-vm/output/qemu.out`; wait for `Startup complete`. SSH is forwarded to `127.0.0.1:2222`, and root signs in with the key from step 3. `mkqnximage` cannot start the Target itself here, because its runner expects Linux KVM and a network bridge.

## 5. Run the Demo Workload and record a Trace

Copy the programs to the Target once:

```bash
ssh -p 2222 -i target-vm/id_target root@127.0.0.1 'mkdir -p /data/demo'
scp -P 2222 -i target-vm/id_target demo/build/aarch64le/* demo/run_demo.sh root@127.0.0.1:/data/demo/
```

Then record a Trace while the Demo Workload runs, and analyse it:

```bash
ipcmap capture root@127.0.0.1 -p 2222 -i target-vm/id_target --no-host-key-check \
    --seconds 4 --run 'cd /data/demo && ./run_demo.sh inversion 2' \
    --push-traceprinter ~/qnx800/target/qnx/aarch64le/usr/bin/traceprinter \
    -o inversion.txt
ipcmap analyze inversion.txt --only control_loop,logger,planner
```

`ipcmap capture` does this on the Target, which you can also do by hand:

```sh
tracelogger -w -s 4 -f /dev/shmem/t.kev &
sleep 1
cd /data/demo && ./run_demo.sh inversion 2
wait
traceprinter -f /dev/shmem/t.kev > /dev/shmem/t.txt
```

## What we learned

- **`tracelogger` is in the default image; `traceprinter` is not.** It ships in the SDP for the Target and for Linux hosts, so it has to be copied to the Target or run on the host. `ipcmap capture --push-traceprinter` copies it for one capture.
- **Do not read QNX Software Center's log** (`~/.qnx/swupdate/*.log`) to follow an install: it contains the myQNX session cookie in plain text. Watch the size of `~/qnx800` instead.
- **Programs cannot be run from `/dev/shmem`**, so the copied `traceprinter` goes in `/tmp`.
- **The kernel in the image is the instrumented one** (`procnto-smp-instr`), so tracing works with no rebuild.
- **Wide mode (`-w`) is needed.** With it, every thread state event carries the thread's priority and scheduling policy.
- **Who a thread is blocked on comes from the communication events**, which name the Server's process, matched to the Client by the thread running on that CPU.
- **Process names arrive in `PROCCREATE_NAME` events**, once at the start of a Trace for every existing process, and again when a process is created or replaces its program.
- **A Trace is large.** Four seconds of the Demo Workload is about 290,000 lines and 12 MB of text. The fixtures in `tests/traces/` are stored compressed.
- **Timings come from an emulated Target.** QEMU here runs in pure emulation, so durations are not what real hardware would give. The order of events, and who waited on whom, are unaffected.
