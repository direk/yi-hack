# Architecture, dependencies, and verification

## Video path

1. Existing fritz-smh `rtspsvrM` supplies `rtsp://127.0.0.1:554/ch0_0.h264` over TCP.
2. `yi_normalize` continuously drains it and applies `h264_metadata=aud=insert,dump_extra`. SDP supplies SPS/PPS without a long initial probe.
3. A local Unix datagram contains one complete Annex B access unit, its source-derived presentation time, keyframe flag, and sequence number. The protocol is defined in `onvif/src/yi_au.h`. Partial records cannot enter the stream.
4. `yi_h264_server` always drains `/tmp/yi-normalized.sock` into a bounded queue (at most 64 access units and 256 KiB of payload). A source holds a reference until its whole current access unit is delivered. A lagging source resumes at an IDR after missing queued frames.
5. The custom live555 source emits NAL units with one timestamp per access unit and a marker only at its end. There is no synthetic 30 fps file playback clock. New viewers wait for a live IDR rather than replaying a cached GOP.
6. Protect connects directly to IPv4 RTSP port **28554**, path `/ch0_0.h264`.

The producer never waits for a viewer. A full local socket causes whole access units to be skipped until the next keyframe. Input errors or a read deadline trigger reconnection, with errors detected before publishing affected packets. The TCP receive buffer tolerates short scheduling delays on the old kernel.

The live555 TCP patch requires complete interleaving headers and payloads, and shuts down a connection when a write cannot complete within its timeout. It prevents silent RTP packet omission on a congested TCP connection. A stalled viewer must reconnect instead of leaving a corrupt H.264 stream alive.

No decoder or encoder runs on the camera. Resolution and codec are retained. Frame cadence may fall under load or during recovery; lower frame rate is preferred to damaged reference pictures. Unix datagrams are local IPC, not UDP over Wi-Fi.

## Why test4 could stop in Protect 7.3.74

The original RTSP server was reproduced emitting invalid TCP interleaving after an eight-second read pause. Test4's blocking FIFO propagated viewer pauses back to this source. Its file-based RTSP source also generated a fixed playback clock despite variable input cadence. Test5 removes both mechanisms. Without recorder logs, the precise internal change between Protect 7.3.70 and 7.3.74 has not been identified.

## ONVIF and persistence

lighttpd includes static CGI support. Scripts under `www/onvif/*_service` invoke the ONVIF implementation with `/tmp/yi-onvif.conf`. Discovery uses `wsd_simple_server` and a MAC-derived UUID. The default-route interface is selected, falling back to `ra0`.

Persistent files are on SD. Runtime configuration and logs are in RAM. No flash partition or original shared library is replaced. Automatic startup is an optional append-only hook in the existing fritz-smh initialization script.

## Components

| Component | Version / provenance | Purpose |
| --- | --- | --- |
| onvif_simple_server | roleoroleo commit `d0ca1a78fefeb47aeb0207b68ac0f56adf92bc13` | ONVIF CGI and discovery |
| lighttpd | 1.4.79 | Static HTTP/CGI; tolerate `EINVAL` for unsupported ambient-capabilities operation |
| FFmpeg | 7.1.1 | Minimal single-threaded RTSP/H.264 libraries |
| live555 | 2024-10-24, mirror commit `a0eb8f918e83914c10c6c6a358eb2bb4d778f577` | H.264 RTSP serving |
| json-c | 0.18 | ONVIF dependency |
| mbedTLS | 2.28.10, selected primitives | Authentication SHA1/base64 |
| Zig | 0.14.1 | Cross-compilation, static musl, C++ runtime |

Target: `arm-linux.3.0.8-musleabi`, `arm926ej_s`, EABI5, soft float. All five binaries are static. Binary size is not a measurement of runtime RAM use.

Native server changes include unsupported `SO_REUSEPORT` handling, `SO_REUSEADDR` for rapid restart, mandatory IPv4, `trackID=0`, disabled automatic session reclamation timeout, and a shared live source (`reuseFirstSource=True`), complete TCP writes, and prompt closure of stalled clients.

`arm_sync.c` supplies ARMv5 atomic operations required by the C++ runtime through Linux kuser helpers. This is not an ARMv7 hard-float build.

## Verification and limitations

See [runtime verification](verification-runtime.json) for checks on two compatible physical cameras and the user's Protect 7.3.74. Both existing Protect adoptions were retained. The primary camera passed extended decoding, a slow-reader test, reconnect checks, a service restart, and a software reboot. The secondary camera passed a one-minute decoding check; its reboot remains untested. Decoder checks run on the test computer and are not required for normal operation. No recorder credentials, device configuration, or video recordings are included in the repository.

The original test4 report covered adoption and video in Protect 7.3.70. Test5 needs its own binary hashes and hardware evidence; a fresh rebuild is not automatically validated by inheriting these results. Long-term reliability beyond the recorded test duration remains unverified.

## Licensing

License texts accompany the package as `LICENSE-*`. The ONVIF component is GPLv3, live555 is LGPLv3, and this FFmpeg library configuration is LGPLv2.1 or later. Other dependencies retain their own included terms. The custom native source files and shared protocol header carry MIT SPDX identifiers; that does not relicense the complete distribution or Fritz's repository.

The accompanying source archive contains modified dependencies and build scripts for rebuilding/relinking. It excludes device credentials, private camera backups, and the separately obtained Zig compiler.
