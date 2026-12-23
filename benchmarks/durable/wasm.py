"""Build the smallest WASI module that prints one fixed valuation for Janise.

Janise runs a registered valuation as a WebAssembly (WASI preview 1) module
and reads one JSON object from its stdout.  The module built here imports
``fd_write`` and writes a constant string, so no Rust wasm toolchain is
needed on the host.
"""

import json

PAGE = 65536
DATA_OFFSET = 16


def _uleb(n):
    out = bytearray()
    while True:
        byte = n & 0x7F
        n >>= 7
        if n:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def _sleb(n):
    out = bytearray()
    while True:
        byte = n & 0x7F
        n >>= 7
        done = (n == 0 and not byte & 0x40) or (n == -1 and byte & 0x40)
        out.append(byte if done else byte | 0x80)
        if done:
            return bytes(out)


def _vec(items):
    return _uleb(len(items)) + b"".join(items)


def _name(text):
    raw = text.encode()
    return _uleb(len(raw)) + raw


def _section(sid, payload):
    return bytes([sid]) + _uleb(len(payload)) + payload


def _i32(n):
    return b"\x41" + _sleb(n)


def printing_module(text):
    """Return wasm bytes for a ``_start`` that writes ``text`` to stdout."""
    data = text.encode()
    pages = (DATA_OFFSET + len(data)) // PAGE + 1
    i32 = b"\x7f"
    types = _vec([
        b"\x60" + _vec([i32] * 4) + _vec([i32]),
        b"\x60" + _vec([]) + _vec([]),
    ])
    imports = _vec([_name("wasi_snapshot_preview1") + _name("fd_write") + b"\x00" + _uleb(0)])
    functions = _vec([_uleb(1)])
    memory = _vec([b"\x00" + _uleb(pages)])
    exports = _vec([_name("memory") + b"\x02" + _uleb(0), _name("_start") + b"\x00" + _uleb(1)])
    store = b"\x36\x02\x00"  # i32.store align=4 offset=0
    body = (
        _i32(0) + _i32(DATA_OFFSET) + store
        + _i32(4) + _i32(len(data)) + store
        + _i32(1) + _i32(0) + _i32(1) + _i32(8)
        + b"\x10" + _uleb(0)  # call fd_write
        + b"\x1a"  # drop
        + b"\x0b"
    )
    code = _vec([_uleb(len(body) + 1) + b"\x00" + body])
    segment = b"\x00" + _i32(DATA_OFFSET) + b"\x0b" + _uleb(len(data)) + data
    return (
        b"\x00asm\x01\x00\x00\x00"
        + _section(1, types) + _section(2, imports) + _section(3, functions)
        + _section(5, memory) + _section(7, exports) + _section(10, code)
        + _section(11, _vec([segment]))
    )


def valuation_module(permanent_loss, recovery_seconds, text):
    """Return wasm bytes printing a Janise valuation object."""
    value = {"permanent_loss": permanent_loss, "recovery_seconds": recovery_seconds, "text": text}
    return printing_module(json.dumps(value, sort_keys=True))
