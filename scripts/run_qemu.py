#!/usr/bin/env python3
"""Run one bounded QEMU command and preserve its combined output."""

import argparse
import subprocess
import sys


def stop_process(process: subprocess.Popen) -> None:
    try:
        process.kill()
    except ProcessLookupError:
        pass


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeout", type=float, required=True)
    parser.add_argument("--log", required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("a QEMU command is required after --")

    try:
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        )
    except OSError as error:
        raise SystemExit(f"unable to start QEMU: {error}") from error
    timed_out = False
    try:
        output, _ = process.communicate(timeout=args.timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        stop_process(process)
        output, _ = process.communicate()
    except OSError as error:
        stop_process(process)
        raise SystemExit(f"unable to read QEMU output: {error}") from error

    if timed_out:
        output += f"\nQEMU timeout after {args.timeout} seconds\n".encode()
    try:
        with open(args.log, "wb") as log:
            log.write(output)
    except OSError as error:
        stop_process(process)
        raise SystemExit(f"unable to write QEMU log {args.log}: {error}") from error
    sys.stdout.buffer.write(output)
    if timed_out:
        raise SystemExit(124)
    raise SystemExit(process.returncode)


if __name__ == "__main__":
    main()
