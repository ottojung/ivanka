"""Bounded-memory JSON scanning shared by the snapshot transport.

The benchmark snapshot is one large canonical JSON document (hundreds of
megabytes) whose transport form may replace repeated sample rows with string
references.  Materializing the whole document costs several times its byte
size in Python objects, so the transport walks it as text instead: containers
are copied verbatim, while only the small values that need a decision (keys,
aliases, one sample row) are ever decoded.

Inputs here are frames this project produced, so text is canonical and can be
copied exactly.  Every walk still fails closed on malformed structure; callers
additionally verify the logical length and SHA-256 of the reconstructed bytes.
All scanning is over ``bytes`` in a single bounded buffer: fills compact the
consumed prefix first, copies stream buffer-sized segments to the sink, and
the only accumulations are one decoded string or one decoded value, each
against an explicit limit.
"""
import json
import re

_STRING_SPECIAL = re.compile(rb'["\\]')
_CONTAINER_SPECIAL = re.compile(rb'["{}\[\]]')
_WHITESPACE = b" \t\r\n"
_DELIMITERS = b" \t\r\n,]}:"

# Per-value bounds, never document bounds: the scanner retains at most one
# decoded string or one decoded value.  Callers decoding a larger row pass
# their own limit (branch_data.MAX_SAMPLE for one transported sample row).
MAX_STRING = 1 << 25
MAX_VALUE = 1 << 24


class StreamError(ValueError):
    """Malformed or unsupported JSON while scanning a snapshot."""


class JSONStream:
    """A pull scanner over a binary JSON source with a bounded bytes buffer."""

    def __init__(self, source, chunk=1 << 20, strict=False):
        self._source = source
        self._chunk = chunk
        self._buffer = bytearray()
        self._pos = 0
        self._eof = False
        # Canonicality checking wants to reject insignificant whitespace,
        # while the transport readers keep accepting it for old frames.
        self._strict = strict

    def _fill(self):
        """Compact the consumed prefix, then read one chunk. False at EOF."""
        if self._eof:
            return False
        if self._pos:
            del self._buffer[:self._pos]
            self._pos = 0
        data = self._source.read(self._chunk)
        if data:
            self._buffer += data
            return True
        self._eof = True
        return False

    def _ensure(self):
        while self._pos >= len(self._buffer) and not self._eof:
            self._fill()
        return self._pos < len(self._buffer)

    def peek(self):
        """The next non-whitespace character, or '' at end of input.

        In strict mode any skipped whitespace is an error instead.
        """
        while self._ensure():
            char = self._buffer[self._pos]
            if char in b" \t\r\n":
                if self._strict:
                    raise StreamError("non-canonical whitespace in snapshot json")
                self._pos += 1
                continue
            return chr(char)
        return ""

    def expect(self, char):
        if self.peek() != char:
            raise StreamError("expected %r in snapshot json" % (char,))
        self._pos += 1

    def read_string(self, limit=MAX_STRING):
        """Decode one JSON string of at most ``limit`` encoded bytes."""
        if self.peek() != '"':
            raise StreamError("expected a json string")
        self._pos += 1
        token = bytearray(b'"')
        escaped = False
        while True:
            if not self._ensure():
                raise StreamError("unterminated json string")
            start = self._pos
            end = len(self._buffer)
            index = start
            if escaped:
                index += 1
                escaped = False
            while index < end:
                match = _STRING_SPECIAL.search(self._buffer, index)
                if match is None:
                    index = end
                    break
                at = match.start()
                if self._buffer[at] == 34:
                    token += self._buffer[start:at + 1]
                    self._pos = at + 1
                    if len(token) > limit:
                        raise StreamError("oversized json string")
                    try:
                        return json.loads(bytes(token))
                    except ValueError as exc:
                        raise StreamError("invalid json string") from exc
                if at + 1 >= end:
                    escaped = True
                    index = end
                    break
                index = at + 2
            token += self._buffer[start:index]
            if len(token) > limit:
                raise StreamError("oversized json string")
            self._pos = index
            self._fill()

    def read_value(self, limit=MAX_VALUE):
        """Decode one value of at most ``limit`` encoded bytes."""
        self.peek()
        decoder = json.JSONDecoder()
        accumulated = bytearray()
        while True:
            if not self._ensure():
                raise StreamError("unexpected end of snapshot json")
            accumulated += self._buffer[self._pos:]
            self._pos = len(self._buffer)
            try:
                text = accumulated.decode("utf-8")
            except UnicodeDecodeError:
                # A multi-byte character may be split across fills.
                if self._eof:
                    raise StreamError("invalid utf-8 snapshot json")
                text = None
            if text is not None:
                try:
                    value, end = decoder.raw_decode(text)
                except json.JSONDecodeError:
                    value = None
                else:
                    if (end == len(text) and not self._eof
                            and not isinstance(value, (dict, list, str))
                            and self._fill()):
                        # A bare literal may continue in the next chunk.
                        continue
                    consumed = len(text[:end].encode("utf-8"))
                    if consumed > limit:
                        raise StreamError("invalid or oversized json value")
                    del accumulated[:consumed]
                    self._buffer = bytearray(accumulated)
                    self._pos = 0
                    return value
            if self._eof:
                raise StreamError("invalid or oversized json value")
            if text is not None and len(accumulated) >= limit:
                raise StreamError("invalid or oversized json value")
            self._fill()

    def copy_value(self, sink):
        """Copy one value verbatim to ``sink`` while checking its structure."""
        char = self.peek()
        if not char:
            raise StreamError("unexpected end of snapshot json")
        if char == '"':
            self._copy_string(sink)
        elif char in "{[":
            self._copy_container(sink)
        else:
            self._copy_literal(sink)

    def _copy_string(self, sink):
        sink.write(b'"')
        self._pos += 1
        escaped = False
        while True:
            if not self._ensure():
                raise StreamError("unterminated json string")
            start = self._pos
            end = len(self._buffer)
            index = start
            if escaped:
                index += 1
                escaped = False
            while index < end:
                match = _STRING_SPECIAL.search(self._buffer, index)
                if match is None:
                    index = end
                    break
                at = match.start()
                if self._buffer[at] == 34:
                    sink.write(bytes(self._buffer[start:at + 1]))
                    self._pos = at + 1
                    return
                if at + 1 >= end:
                    escaped = True
                    index = end
                    break
                index = at + 2
            sink.write(bytes(self._buffer[start:index]))
            self._pos = index
            self._fill()

    def _copy_container(self, sink):
        stack = []
        while True:
            if not self._ensure():
                raise StreamError("unterminated snapshot json container")
            match = _CONTAINER_SPECIAL.search(self._buffer, self._pos)
            if match is None:
                sink.write(bytes(self._buffer[self._pos:]))
                self._pos = len(self._buffer)
                self._fill()
                continue
            index = match.start()
            char = chr(self._buffer[index])
            if char == '"':
                if index > self._pos:
                    sink.write(bytes(self._buffer[self._pos:index]))
                    self._pos = index
                self._copy_string(sink)
                continue
            # A run of structural characters up to the next string or buffer
            # end: check the nesting without leaving the buffer.
            end = index
            buffer = self._buffer
            while end < len(buffer) and chr(buffer[end]) in '{}[]':
                opening = chr(buffer[end])
                if opening in "{[":
                    stack.append(opening)
                else:
                    if not stack:
                        raise StreamError("unbalanced snapshot json")
                    popped = stack.pop()
                    if (popped == "{") != (opening == "}"):
                        raise StreamError("mismatched snapshot json")
                end += 1
                if not stack:
                    sink.write(bytes(buffer[self._pos:end]))
                    self._pos = end
                    return
            sink.write(bytes(buffer[self._pos:end]))
            self._pos = end

    def read_literal(self):
        token = bytearray()
        while self._ensure():
            char = self._buffer[self._pos]
            if char in _DELIMITERS:
                break
            token.append(char)
            self._pos += 1
            if len(token) > 64:
                raise StreamError("invalid json token")
        if not token:
            raise StreamError("invalid json token")
        try:
            return json.loads(bytes(token))
        except ValueError as exc:
            raise StreamError("invalid json token") from exc

    def _copy_literal(self, sink):
        token = bytearray()
        while self._ensure():
            char = self._buffer[self._pos]
            if char in _DELIMITERS:
                break
            token.append(char)
            self._pos += 1
            if len(token) > 64:
                raise StreamError("invalid json token")
        if not token:
            raise StreamError("invalid json token")
        try:
            json.loads(bytes(token))
        except ValueError as exc:
            raise StreamError("invalid json token") from exc
        sink.write(bytes(token))

    def finish(self):
        # Trailing whitespace is insignificant even when checking canonical
        # text, matching what json.loads accepts for a stored transport.
        strict, self._strict = self._strict, False
        try:
            if self.peek():
                raise StreamError("trailing snapshot json")
        finally:
            self._strict = strict


class NullSink:
    """Discard copied bytes; useful when only structural checking is needed."""

    def write(self, data):
        pass


def strict_value(stream):
    """Validate one JSON value against the full grammar without retaining it."""
    char = stream.peek()
    if char == '"':
        stream.read_string()
        return
    if char == "{":
        stream.expect("{")
        if stream.peek() == "}":
            stream.expect("}")
            return
        while True:
            stream.read_string()
            stream.expect(":")
            strict_value(stream)
            if stream.peek() == ",":
                stream.expect(",")
                continue
            stream.expect("}")
            return
    if char == "[":
        stream.expect("[")
        if stream.peek() == "]":
            stream.expect("]")
            return
        while True:
            strict_value(stream)
            if stream.peek() == ",":
                stream.expect(",")
                continue
            stream.expect("]")
            return
    stream.read_literal()


def validate(source):
    """Strictly validate one complete JSON document without retaining it."""
    stream = JSONStream(source)
    strict_value(stream)
    stream.finish()
