# Parse traceprinter text, not the binary trace file

`ipcmap` reads the text that QNX's `traceprinter` produces from a Trace, rather than decoding the binary `.kev` file that `tracelogger` writes. The text format is documented and the binary one is not, and QNX's own parsing library exists only for QNX, Linux and Windows hosts, which would rule out macOS and force a compiled dependency into a tool that is otherwise standard-library Python. The cost is that Capture must run `traceprinter` on the Target, and that `ipcmap` is exposed to any change in the text layout between QNX releases.
