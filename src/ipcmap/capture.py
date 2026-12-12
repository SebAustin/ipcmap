"""Records a Trace on a running Target over SSH and brings it to the Host.

The steps, each one remote command:

1. Check the Target has tracelogger and find traceprinter.
2. Record with tracelogger in wide mode for the requested time.
3. Convert to text with traceprinter, on the Target, streaming it back.
4. Remove the files left on the Target.
"""

from __future__ import annotations

import shlex
import subprocess
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO

DEFAULT_SECONDS = 5
MAX_SECONDS = 600
CONNECT_TIMEOUT_SECONDS = 10
EXTRA_WAIT_SECONDS = 60
SSH_UNREACHABLE = 255
TARGET_SCRATCH = "/dev/shmem"
# Programs cannot be run from the memory filesystem, so a pushed traceprinter
# goes here instead.
TARGET_PROGRAMS = "/tmp"
TRACE_FIRST_LINE = b"TRACEPRINTER"
# How long tracelogger gets to start before the command to trace is run.
SETTLE_SECONDS = 1

Runner = Callable[..., subprocess.CompletedProcess]


class CaptureError(Exception):
    """The Trace could not be captured."""


@dataclass(frozen=True)
class CaptureOptions:
    host: str
    output: Path
    seconds: int = DEFAULT_SECONDS
    port: int | None = None
    user: str | None = None
    identity: Path | None = None
    check_host_key: bool = True
    push_traceprinter: Path | None = None
    """A traceprinter binary for the Target, copied over for this capture."""
    run_command: str | None = None
    """A command to run on the Target while recording."""


def capture(options: CaptureOptions, run: Runner = subprocess.run) -> Path:
    """Capture a Trace and return the path of the saved text."""
    if not 1 <= options.seconds <= MAX_SECONDS:
        raise CaptureError(f"seconds must be between 1 and {MAX_SECONDS}")
    session = _Session(options, run)
    tag = uuid.uuid4().hex[:8]
    kev = f"{TARGET_SCRATCH}/ipcmap-{tag}.kev"
    pushed = f"{TARGET_PROGRAMS}/ipcmap-traceprinter-{tag}"
    leftovers = [kev]
    try:
        traceprinter = session.find_tools()
        if options.push_traceprinter is not None:
            session.push(options.push_traceprinter, pushed)
            leftovers.append(pushed)
            traceprinter = pushed
        if traceprinter is None:
            raise CaptureError(
                "the target has no traceprinter. It ships in the QNX SDP under "
                "target/qnx/<arch>/usr/bin/traceprinter; pass that file with "
                "--push-traceprinter to copy it over for this capture"
            )
        session.record(kev)
        session.fetch_text(traceprinter, kev)
    finally:
        session.remove(leftovers)
    return options.output


class _Session:
    def __init__(self, options: CaptureOptions, run: Runner) -> None:
        self._options = options
        self._run = run

    def find_tools(self) -> str | None:
        """Check for tracelogger. Return traceprinter's path, if it has one."""
        result = self._remote(
            "for tool in tracelogger traceprinter; do "
            'path=$(command -v "$tool") && echo "$tool=$path"; done; true'
        )
        found = dict(
            line.split("=", 1) for line in result.stdout.splitlines() if "=" in line
        )
        if "tracelogger" not in found:
            raise CaptureError(
                "the target has no tracelogger, so it cannot record a trace. "
                "It needs the instrumented kernel and the tracelogger utility"
            )
        return found.get("traceprinter")

    def push(self, local: Path, remote: str) -> None:
        try:
            with local.open("rb") as source:
                self._remote(
                    f"cat > {shlex.quote(remote)} && chmod +x {shlex.quote(remote)}",
                    stdin=source,
                )
        except OSError as error:
            raise CaptureError(f"cannot read {local}: {error.strerror}") from error

    def record(self, kev: str) -> None:
        seconds = self._options.seconds
        command = f"tracelogger -w -s {seconds} -f {shlex.quote(kev)}"
        if self._options.run_command:
            command = (
                f"{command} & recorder=$!; sleep {SETTLE_SECONDS}; "
                f"( {self._options.run_command} ); wait $recorder"
            )
        self._remote(command, timeout=seconds + EXTRA_WAIT_SECONDS, show_output=True)

    def fetch_text(self, traceprinter: str, kev: str) -> None:
        output = self._options.output
        partial = output.with_name(output.name + ".part")
        try:
            with partial.open("wb") as sink:
                self._remote(
                    f"{shlex.quote(traceprinter)} -f {shlex.quote(kev)}", stdout=sink
                )
            with partial.open("rb") as written:
                if not written.read(len(TRACE_FIRST_LINE)) == TRACE_FIRST_LINE:
                    raise CaptureError(
                        "traceprinter did not produce a trace. Check that the "
                        "traceprinter matches the target's architecture"
                    )
            partial.replace(output)
        except OSError as error:
            raise CaptureError(f"cannot write {output}: {error.strerror}") from error
        finally:
            partial.unlink(missing_ok=True)

    def remove(self, paths: Sequence[str]) -> None:
        try:
            self._remote("rm -f " + " ".join(shlex.quote(path) for path in paths))
        except CaptureError:
            pass  # the capture's own error, if any, is the one to report

    def _ssh(self) -> list[str]:
        options = self._options
        args = [
            "ssh",
            "-o", "BatchMode=yes",
            "-o", f"ConnectTimeout={CONNECT_TIMEOUT_SECONDS}",
        ]  # fmt: skip
        if not options.check_host_key:
            args += [
                "-o", "StrictHostKeyChecking=no",
                "-o", "UserKnownHostsFile=/dev/null",
                "-o", "LogLevel=ERROR",
            ]  # fmt: skip
        if options.port is not None:
            args += ["-p", str(options.port)]
        if options.identity is not None:
            args += ["-i", str(options.identity)]
        args.append(f"{options.user}@{options.host}" if options.user else options.host)
        return args

    def _remote(
        self,
        command: str,
        stdin: IO[bytes] | None = None,
        stdout: IO[bytes] | None = None,
        timeout: int | None = None,
        show_output: bool = False,
    ) -> subprocess.CompletedProcess:
        keep_stdout = subprocess.PIPE if stdout is None and not show_output else stdout
        try:
            result = self._run(
                [*self._ssh(), command],
                stdin=stdin if stdin is not None else subprocess.DEVNULL,
                stdout=keep_stdout,
                stderr=subprocess.PIPE,
                text=stdout is None and stdin is None,
                timeout=timeout,
            )
        except FileNotFoundError as error:
            raise CaptureError("ssh is not installed on this machine") from error
        except subprocess.TimeoutExpired as error:
            raise CaptureError("the target stopped responding") from error

        if result.returncode == 0:
            return result
        detail = _last_line(result.stderr)
        if result.returncode == SSH_UNREACHABLE:
            raise CaptureError(f"cannot reach {self._options.host} over ssh: {detail}")
        raise CaptureError(f"a command failed on the target: {detail}")


def _last_line(stderr: str | bytes | None) -> str:
    if not stderr:
        return "no details given"
    text = stderr.decode(errors="replace") if isinstance(stderr, bytes) else stderr
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else "no details given"
