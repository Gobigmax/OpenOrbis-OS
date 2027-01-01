#!/usr/bin/env python3
"""Type a string into the guest via QEMU sendkey (for the tty2 console).

Usage: guest_type.py "text to type" [--enter] [--gap 0.25]
Handles: a-z A-Z 0-9 space - / . = , _ : ; ! $ % & * ( ) | > < @ ' " + ?
"""
import sys
import time

sys.path.insert(0, "/home/z/projects/draft-6ba6930a-514d-4102-8ecb-6db7eb9c8fdb/scripts")
from qemu_ctl import hmp  # noqa: E402

SPECIAL = {
    " ": "spc",
    "-": "minus",
    "/": "slash",
    ".": "dot",
    "=": "equal",
    ",": "comma",
    "_": "shift-minus",
    ":": "shift-semicolon",
    ";": "semicolon",
    "!": "shift-1",
    "$": "shift-4",
    "%": "shift-5",
    "&": "shift-7",
    "*": "shift-8",
    "(": "shift-9",
    ")": "shift-0",
    "|": "shift-backslash",
    ">": "shift-dot",
    "<": "shift-comma",
    "@": "shift-2",
    "'": "apostrophe",
    '"': "shift-apostrophe",
    "+": "shift-equal",
    "?": "shift-slash",
    "#": "shift-3",
    "~": "shift-backtick",
    "^": "shift-6",
    "[": "bracket_left",
    "]": "bracket_right",
    "{": "shift-bracket_left",
    "}": "shift-bracket_right",
    "`": "backtick",
    "\\": "backslash",
    "\t": "tab",
}


def keyname(ch):
    if ch.isalpha():
        return ch.lower() if ch.islower() else f"shift-{ch.lower()}"
    if ch.isdigit():
        return ch
    return SPECIAL.get(ch)


def type_text(text, gap=0.22, enter=False):
    for ch in text:
        kn = keyname(ch)
        if kn is None:
            print(f"SKIP unmapped char: {ch!r}")
            continue
        hmp(f"sendkey {kn}", wait=0.12)
        time.sleep(gap)
    if enter:
        hmp("sendkey ret", wait=0.3)
        time.sleep(0.3)


if __name__ == "__main__":
    args = sys.argv[1:]
    enter = "--enter" in args
    gap = 0.22
    if "--gap" in args:
        i = args.index("--gap")
        gap = float(args[i + 1])
        del args[i : i + 2]
    enter_flag = [a for a in args if a == "--enter"]
    text = " ".join(a for a in args if a != "--enter")
    type_text(text, gap=gap, enter=enter)
    print(f"typed {len(text)} chars" + (" + Enter" if enter else ""))
