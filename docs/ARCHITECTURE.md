# Architecture, dependencies, and verification

## Video path

1. Existing fritz-smh `rtspsvrM` supplies `rtsp://127.0.0.1:554/ch0_0.h264`.
2. `yi_normalize` opens RTSP/TCP, collects stream parameters, and runs FFmpeg library filters `h264_metadata=aud=insert,dump_extra`.
3. It writes initial H.264 configuration and Annex B data to `/tmp/yi-normalized.h264`.
4. `yi_h264_server` serves that FIFO as shared H.264 RTSP on **IPv4 port 28554**, path `/ch0_0.h264`.
5. ONVIF returns that endpoint to Protect, which connects directly to the camera.

No decoder or encoder is used in this path. The project does not intentionally change image resolution, codec profile, or bitrate. It changes headers and transport. Individual normalization components were not isolated sufficiently to prove which single change is necessary; the complete final path was verified.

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

Native server changes include unsupported `SO_REUSEPORT` handling, `SO_REUSEADDR` for rapid restart, mandatory IPv4, `trackID=0`, disabled automatic session reclamation timeout, and a shared source (`reuseFirstSource=True`).

`arm_sync.c` supplies ARMv5 atomic operations required by the C++ runtime through Linux kuser helpers. This is not an ARMv7 hard-float build.

## Verification and limitations

Original runtime evidence: [verification-runtime.json](verification-runtime.json).

| Check | Result |
| --- | --- |
| Static ARM926EJ-S, soft-float ELF | Verified for five binaries |
| ONVIF accepts correct credentials and rejects wrong credentials | Verified |
| Adoption and image in Protect 7.3.70 | Confirmed by the user |
| Two simultaneous decoders and reconnect | Passed |
| Image after final rapid service restart | Confirmed by the user |
| No computer relay | Verified; local go2rtc/FFmpeg stopped |
| SD automatic startup hook | Installed on development camera |
| Full power-cycle startup | **Not yet tested** |
| Other cameras/SoCs/Protect versions | Not tested |
| Long-duration stability | No documented endurance test |

## Licensing

License texts accompany the package as `LICENSE-*`. The ONVIF component is GPLv3, live555 is LGPLv3, and this FFmpeg library configuration is LGPLv2.1 or later. Other dependencies retain their own included terms. The three custom native source files carry MIT SPDX identifiers; that does not relicense the complete distribution or Fritz's repository.

The accompanying source archive contains modified dependencies and build scripts for rebuilding/relinking. It excludes device credentials, private camera backups, and the separately obtained Zig compiler.
