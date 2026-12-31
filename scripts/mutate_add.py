#!/usr/bin/env python3
"""Change one AArch64 add instruction byte to sub in an ELF image."""

import os
import shutil
import struct
import subprocess
import sys


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit("usage: mutate_add.py INPUT.elf OUTPUT.elf SYMBOL")
    source, destination, symbol = sys.argv[1:]
    default_llvm_nm = shutil.which("llvm-nm") or "/opt/homebrew/opt/llvm/bin/llvm-nm"
    llvm_nm = os.environ.get("LLVM_NM", default_llvm_nm)
    try:
        listing = subprocess.check_output(
            [llvm_nm, source], text=True, stderr=subprocess.STDOUT
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"unable to read symbols from {source}: {error}") from error
    addresses = [
        int(parts[0], 16)
        for line in listing.splitlines()
        if len(parts := line.split()) >= 3 and parts[-1] == symbol
    ]
    if len(addresses) != 1:
        raise SystemExit(f"expected one {symbol} symbol, found {len(addresses)}")
    address = addresses[0]

    try:
        with open(source, "rb") as input_file:
            data = bytearray(input_file.read())
    except OSError as error:
        raise SystemExit(f"unable to read ELF image {source}: {error}") from error
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise SystemExit("expected a little-endian ELF64 image")
    phoff = struct.unpack_from("<Q", data, 32)[0]
    phentsize = struct.unpack_from("<H", data, 54)[0]
    phnum = struct.unpack_from("<H", data, 56)[0]
    offsets = []
    for index in range(phnum):
        header = struct.unpack_from("<IIQQQQQQ", data, phoff + index * phentsize)
        p_type, _, p_offset, p_vaddr, _, p_filesz, _, _ = header
        if p_type == 1 and p_vaddr <= address < p_vaddr + p_filesz:
            offsets.append(p_offset + address - p_vaddr)
    if len(offsets) != 1:
        raise SystemExit(f"expected one loadable {symbol} address, found {len(offsets)}")
    offset = offsets[0]
    if data[offset : offset + 4] != b"\x00\x00\x01\x8b":
        raise SystemExit(f"unexpected instruction bytes at {offset:#x}: {data[offset:offset+4].hex()}")
    data[offset + 3] = 0xCB  # add x0, x0, x1 -> sub x0, x0, x1; exactly one byte.
    try:
        with open(destination, "wb") as output:
            output.write(data)
    except OSError as error:
        raise SystemExit(f"unable to write ELF image {destination}: {error}") from error
    print(f"mutated {source} at file offset {offset + 3:#x}: 8b -> cb")


if __name__ == "__main__":
    main()
