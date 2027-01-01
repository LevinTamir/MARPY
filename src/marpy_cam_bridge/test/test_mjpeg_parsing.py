"""Unit tests for the MJPEG stream parsing helpers (no camera needed)."""

import pytest

from marpy_cam_bridge.mjpeg_bridge import (
    MjpegBridge,
    StreamError,
    _parse_boundary,
    _read_exact,
    _read_until,
)


def test_parse_boundary_plain():
    assert _parse_boundary("multipart/x-mixed-replace;boundary=frame") == "frame"


def test_parse_boundary_with_spaces_and_quotes():
    assert _parse_boundary('multipart/x-mixed-replace; boundary="abc123"') == "abc123"


def test_parse_boundary_missing():
    with pytest.raises(StreamError):
        _parse_boundary("multipart/x-mixed-replace")


def test_read_exact_collects_across_chunks():
    buf = bytearray()
    _read_exact(iter([b"ab", b"", b"cd", b"ef"]), buf, 4)
    assert bytes(buf) == b"abcd"


def test_read_exact_raises_when_stream_ends_early():
    with pytest.raises(StreamError):
        _read_exact(iter([b"ab"]), bytearray(), 4)


def test_read_until_finds_separator_split_across_chunks():
    buf = bytearray()
    idx = _read_until(iter([b"junk--fr", b"ame\r\nrest"]), buf, b"--frame")
    assert idx == 4
    assert buf[idx:idx + 7] == b"--frame"


def test_read_until_raises_when_stream_ends():
    with pytest.raises(StreamError):
        _read_until(iter([b"no separator here"]), bytearray(), b"--frame")


def test_parse_content_length():
    headers = "Content-Type: image/jpeg\r\ncontent-length: 1234\r\nX-Timestamp: 1.0"
    assert MjpegBridge._parse_content_length(headers) == 1234
    assert MjpegBridge._parse_content_length("Content-Type: image/jpeg") is None
    assert MjpegBridge._parse_content_length("Content-Length: oops") is None
