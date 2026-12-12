# Demo Workload

A small robot arm controller for QNX 8.0. I wrote it to cause an Inversion and a Blocked Cycle on purpose, so `ipcmap` has something to find.

Built with `qcc` 12.2.0 and run on QNX 8.0.0 in an ARM QEMU Target. See [docs/target-setup.md](../docs/target-setup.md) for how.

What it prints on that Target:

| Mode | Result |
|---|---|
| `inversion` (Inheritance off) | `control_loop: 70 cycles, 34 missed the 5000 us deadline, worst 33774 us` |
| `inherit` (Inheritance on) | `control_loop: 134 cycles, 0 missed the 5000 us deadline, worst 2408 us` |
| `cycle` | `safety_srv: asking gripper_srv for its position`, after which the two Servers never answer each other |

These numbers come from an emulated Target and describe these programs, not QNX.

| Program | Priority | Role |
|---|---|---|
| `control_loop` | sampler thread 40, main thread 10 | Sends a reading to the logger every 10 ms and must get the reply within 5 ms. The main thread asks the gripper to move. |
| `logger` | 8 | Server that records readings. `--no-inherit` turns Inheritance off on its channel. |
| `planner` | 20 | Uses the CPU in 30 ms bursts. |
| `gripper_srv` | 15 | Server that asks `safety_srv` before each move. |
| `safety_srv` | 15 | Server that, on one chosen request, asks `gripper_srv` for its position, closing the ring. |

## QNX interfaces used

- `ChannelCreate`, `ConnectAttach`, `MsgSend`, `MsgReceive`, `MsgReply`: QNX synchronous message passing.
- `_NTO_CHF_FIXED_PRIORITY`: the channel flag that turns Inheritance off.
- `ThreadCtl(_NTO_TCTL_RUNMASK, ...)`: keeps every thread on one CPU, so priorities alone decide who runs.

## Build

```bash
tools/qnx make -C demo ARCH=aarch64le
```

## Run on the Target, as root

```bash
./run_demo.sh inversion
./run_demo.sh inherit
./run_demo.sh cycle
```
