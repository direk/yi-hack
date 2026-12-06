#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check RTP/TCP framing, optionally after deliberately pausing reads.

Example: python3 tools/probe_rtsp_backpressure.py rtsp://CAMERA:554/ch0_0.h264 --pause 8
This opens a separate video-only session. It does not change camera settings or
save video. Exit 2 means invalid interleaved framing, not a decoder failure.
Only unauthenticated RTSP/TCP endpoints are supported.
"""

import argparse
import re
import socket
import time
from urllib.parse import urljoin, urlsplit


class FramingError(Exception):
    pass


class Reader:
    def __init__(self, sock):
        self.sock = sock
        self.buffer = b""
        self.packets = 0
        self.payload_bytes = 0

    def fill(self, size):
        while len(self.buffer) < size:
            data = self.sock.recv(65536)
            if not data:
                raise EOFError("RTSP server closed the connection")
            self.buffer += data

    def message(self):
        self.fill(1)
        if self.buffer[0] == 36:
            self.fill(4)
            channel = self.buffer[1]
            size = int.from_bytes(self.buffer[2:4], "big")
            self.fill(4 + size)
            payload = self.buffer[4:4 + size]
            self.buffer = self.buffer[4 + size:]
            if channel == 0:
                if size < 12 or payload[0] >> 6 != 2:
                    raise FramingError("Invalid RTP header inside interleaved video packet")
                self.packets += 1
                self.payload_bytes += size
            return None
        self.fill(5)
        if not self.buffer.startswith(b"RTSP/"):
            raise FramingError("Expected '$' framing or an RTSP response at packet boundary")
        while b"\r\n\r\n" not in self.buffer:
            if len(self.buffer) > 65536:
                raise FramingError("Oversized RTSP response header")
            self.fill(len(self.buffer) + 1)
        raw, self.buffer = self.buffer.split(b"\r\n\r\n", 1)
        lines = raw.decode("ascii").split("\r\n")
        headers = dict(line.split(":", 1) for line in lines[1:] if ":" in line)
        headers = {key.lower(): value.strip() for key, value in headers.items()}
        size = int(headers.get("content-length", "0"))
        if size < 0 or size > 1048576:
            raise FramingError("Invalid RTSP response body length")
        self.fill(size)
        body, self.buffer = self.buffer[:size], self.buffer[size:]
        return lines[0], headers, body


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--pause", type=float, default=0, help="Seconds to stop reading after PLAY")
    parser.add_argument("--duration", type=float, default=12, help="Seconds to read after the pause")
    parser.add_argument("--receive-buffer", type=int, default=4096, help="Small TCP window to expose backpressure")
    args = parser.parse_args()
    endpoint = urlsplit(args.url)
    if endpoint.scheme != "rtsp" or not endpoint.hostname or endpoint.username:
        parser.error("Use an unauthenticated rtsp://host[:port]/path URL")
    if args.pause < 0 or args.duration <= 0 or args.receive_buffer <= 0:
        parser.error("Pause must be nonnegative; duration and receive buffer must be positive")

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, args.receive_buffer)
        sock.settimeout(8)
        sock.connect((endpoint.hostname, endpoint.port or 554))
        reader = Reader(sock)
        sequence = 0

        def request(method, url, headers=""):
            nonlocal sequence
            sequence += 1
            sock.sendall(f"{method} {url} RTSP/1.0\r\nCSeq: {sequence}\r\n{headers}\r\n".encode("ascii"))
            while True:
                response = reader.message()
                if response is not None:
                    status, fields, body = response
                    if status.split()[1] != "200":
                        raise RuntimeError(status)
                    return fields, body

        try:
            fields, sdp = request("DESCRIBE", args.url, "Accept: application/sdp\r\n")
            video = re.search(r"(?ms)^m=video[^\n]*\n(.*?)(?=^m=|\Z)", sdp.decode("ascii"))
            control = re.search(r"(?m)^a=control:([^\r\n]+)", video.group(1) if video else "")
            if not control:
                raise RuntimeError("No video control URI in SDP")
            base = fields.get("content-base", args.url.rstrip("/") + "/")
            track = urljoin(base, control.group(1))
            fields, _ = request("SETUP", track, "Transport: RTP/AVP/TCP;unicast;interleaved=0-1\r\n")
            session = fields["session"].split(";", 1)[0]
            request("PLAY", args.url, f"Session: {session}\r\nRange: npt=0-\r\n")
            print(f"PLAY accepted; pausing reads for {args.pause:g}s", flush=True)
            time.sleep(args.pause)
            deadline = time.monotonic() + args.duration
            while time.monotonic() < deadline:
                sock.settimeout(min(2, max(0.01, deadline - time.monotonic())))
                try:
                    reader.message()
                except socket.timeout:
                    pass
            print(f"Valid framing: {reader.packets} video RTP packets, {reader.payload_bytes} payload bytes")
            if not reader.packets:
                raise RuntimeError("No video RTP packets received")
        except FramingError as error:
            print(f"INVALID FRAMING after {reader.packets} video packets: {error}")
            return 2
        except (OSError, EOFError, RuntimeError, ValueError, KeyError) as error:
            print(f"Probe failed: {error}")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
