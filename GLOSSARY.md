# ipcmap

A host tool that turns a kernel trace recorded on a QNX 8.0 target into a map of message passing between processes, with findings about where threads were blocked.

## Language

### The system under observation

**Target**:
The QNX 8.0 system being observed. In this project it is always a QEMU virtual machine.
_Avoid_: Device, board, guest

**Host**:
The developer's machine, where traces are analysed and reports are produced.
_Avoid_: Workstation, dev box

**Client**:
A thread that sends a message and waits for the reply.
_Avoid_: Sender, caller

**Server**:
A process that owns a channel and replies to messages received on it.
_Avoid_: Receiver, service

**Demo Workload**:
The set of programs shipped with the project that deliberately produce an Inversion and a Blocked Cycle on the Target.
_Avoid_: Sample app, example, fixture programs

### Capture and analysis

**Trace**:
A recording of kernel events taken on the Target over a fixed period.
_Avoid_: Log, dump, capture file

**Capture**:
The act of recording a Trace on the Target and copying it to the Host.
_Avoid_: Record, collect

**Report**:
The single self-contained document produced from one Trace, containing the Map and all Findings.
_Avoid_: Dashboard, output, page

### What the report shows

**Map**:
The graph of message passing seen in one Trace. Nodes are processes, each expandable into its threads.
_Avoid_: Graph, diagram, topology

**Edge**:
A Client thread having sent at least one message to a channel owned by a Server process.
_Avoid_: Link, connection, arrow

**Blocked Time**:
How long a Client waited on a Server, split into Send Wait and Reply Wait.
_Avoid_: Latency, delay, wait time

**Send Wait**:
The part of Blocked Time between the Client sending and the Server receiving the message.

**Reply Wait**:
The part of Blocked Time between the Server receiving the message and replying to it.

**Finding**:
A problem detected in a Trace. There are exactly two kinds: Inversion and Blocked Cycle.
_Avoid_: Issue, warning, alert, violation

**Inversion**:
A period in which a higher-priority thread was blocked on a lower-priority thread while a thread of priority between the two ran.
_Avoid_: Priority bug, starvation

**Inheritance**:
The kernel raising a Server thread's priority to match the Client it is serving. An Inversion through message passing can only occur where Inheritance is off.
_Avoid_: Priority boost, donation

**Blocked Cycle**:
A ring of threads in which each is blocked waiting on the next.
_Avoid_: Deadlock, circular wait
