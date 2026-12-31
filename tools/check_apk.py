#!/usr/bin/env python3
"""Sanity checks for a built APK before it is published.

Verifies the file is a readable zip with a manifest, that native libraries sit
on 16 KB boundaries (required by Android 15+ devices with 16 KB pages, which
includes Android 16 handsets), and that resources.arsc is stored uncompressed
and 4-byte aligned. Prints size and sha256 for the release notes.
"""
import hashlib
import struct
import sys
import zipfile


def main(path: str) -> int:
    with open(path, "rb") as handle:
        data = handle.read()
    print(f"file: {path}")
    print(f"size: {len(data)} bytes")
    print(f"sha256: {hashlib.sha256(data).hexdigest()}")

    if not data.startswith(b"PK\x03\x04"):
        print("FAIL: not a zip archive")
        return 1

    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        bad = archive.testzip()
        if bad is not None:
            print(f"FAIL: corrupt zip entry {bad}")
            return 1
        print(f"entries: {len(names)}")
        if "AndroidManifest.xml" not in names:
            print("FAIL: AndroidManifest.xml missing")
            return 1

        problems = []
        for info in archive.infolist():
            if not info.filename.endswith(".so"):
                continue
            offset = info.header_offset
            fields = struct.unpack("<IHHHHHIIIHH", data[offset : offset + 30])
            name_len, extra_len = fields[9], fields[10]
            data_offset = offset + 30 + name_len + extra_len
            if data_offset % 16384:
                problems.append(f"{info.filename} at {data_offset} is not 16 KB aligned")

        try:
            arsc = archive.getinfo("resources.arsc")
            if arsc.compress_type != zipfile.ZIP_STORED:
                problems.append("resources.arsc is compressed")
            offset = arsc.header_offset
            fields = struct.unpack("<IHHHHHIIIHH", data[offset : offset + 30])
            name_len, extra_len = fields[9], fields[10]
            if (offset + 30 + name_len + extra_len) % 4:
                problems.append("resources.arsc is not 4-byte aligned")
        except KeyError:
            problems.append("resources.arsc missing")

    if problems:
        for problem in problems:
            print(f"FAIL: {problem}")
        return 1
    print("OK: 16 KB aligned, resources.arsc stored, manifest present")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
