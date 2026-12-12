# Demo Workload

A small robot arm controller for QNX 8.0 that deliberately produces an Inversion and a Blocked Cycle, so `ipcmap` has something to find.

> **Not yet built.** This source was written before a QNX toolchain was available. It has not been compiled or run on a Target.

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
source ~/qnx800/qnxsdp-env.sh
make
```

## Run on the Target, as root

```bash
./run_demo.sh inversion
./run_demo.sh inherit
./run_demo.sh cycle
```
