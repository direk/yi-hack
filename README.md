# Yi Ants 22CN: ONVIF and RTSP for UniFi Protect

A fork of **[fritz-smh/yi-hack](https://github.com/fritz-smh/yi-hack)** with an SD-card add-on, providing ONVIF and a corrected H.264 RTSP stream. All processing runs **on the camera**. No computer, go2rtc service, or external FFmpeg relay is required.

Release: **test5**. Documentation updated December 6, 2026. This is an extension to an existing hack, not a replacement firmware image to flash.

The original base-hack instructions are preserved in [README.upstream.md](README.upstream.md). Install and configure the base hack first if it is not already working. The fork adds an optional startup hook: it runs the add-on only when `sd/yi-onvif/boot.sh` is present. Set your ONVIF password before expecting it to start successfully.

## Getting started

- [Install manually on another camera](docs/INSTALLATION.md): hardware checks, SD preparation, unique identity, credentials, adoption, and automatic startup.
- [Operate, update, and uninstall](docs/OPERATIONS.md).
- [Troubleshoot](docs/TROUBLESHOOTING.md).
- [Architecture, dependencies, and test results](docs/ARCHITECTURE.md).
- [Build from source](docs/BUILDING.md).

Use the [test5 installation ZIP](https://github.com/direk/yi-hack/releases/download/onvif-test5/yi22cn-onvif-test5.zip), or copy [sd/yi-onvif](sd/yi-onvif) to the SD root. The [complete corresponding sources](https://github.com/direk/yi-hack/releases/download/onvif-test5/yi22cn-onvif-test5-sources.tar.gz) are for building and relinking. Keep this camera's own ONVIF configuration when upgrading, and install the binaries and startup scripts together.

## Tested configuration

| Component | Tested setup |
| --- | --- |
| Camera | Xiaomi Yi Ants, serial prefix 22CN; two physical cameras tested |
| Platform | Hi3518, ARM926EJ-S / ARMv5TE, little endian, software floating point |
| System | Linux 3.0.8; original uClibc 0.9.32.1 |
| Linux-visible RAM | Approximately 35 MB |
| Prerequisite | Working fritz-smh/yi-hack with `rtspsvrM` |
| Video | H.264, 1280×720, variable frame rate |
| Recorder | UniFi Protect 7.3.74; test4 previously tested on 7.3.70 |

Test5 replaces the blocking byte FIFO with complete access units and source timestamps. It keeps reading the original camera stream even when no viewer is connected. A slow viewer can be disconnected; a recovering viewer starts at an IDR rather than receiving incomplete reference pictures. Video is copied, never re-encoded. Video was confirmed in Protect 7.3.74 on two compatible cameras. Strict decoder tests covered about 12 minutes and 8209 frames without decoding errors. Software reboot and automatic startup were verified on the first camera; the second camera was updated and tested without rebooting. The reported playback delay was about three seconds. See [runtime verification](docs/verification-runtime.json) for the recorded checks and their limits.

The binaries are statically linked and do not require replacing the camera's original libraries.

## Video path

```text
fritz-smh rtspsvrM:554
        | RTSP/H.264 inside the camera
        v
yi_normalize: SPS/PPS, AUD, and original presentation timestamps
        | atomic local access units: /tmp/yi-normalized.sock
        v
yi_h264_server:28554 ------> UniFi Protect

ONVIF: lighttpd:8080 + onvif_simple_server
Discovery: wsd_simple_server, UDP 3702
```

The normalizer uses FFmpeg libraries to copy video and correct headers. Local Unix datagrams carry whole access units and their timing; this is not network UDP. It does not run x264 or re-encode the image. Header normalization together with RTP repacketization fixed a stream that played in VLC but produced no image in Protect. Plain go2rtc forwarding did not resolve it.

## Endpoints

Replace `CAMERA_IP` with the address of each camera. Every camera needs its own network address.

| Service | Endpoint |
| --- | --- |
| ONVIF | `http://CAMERA_IP:8080/onvif/device_service` |
| Corrected RTSP | `rtsp://CAMERA_IP:28554/ch0_0.h264` |
| Original fritz-smh RTSP | `rtsp://CAMERA_IP:554/ch0_0.h264` |
| ONVIF credentials | User `admin`; password set using `setup.sh` |
| Discovery | UDP 3702 |

ONVIF credentials are separate from root credentials and do not protect RTSP. The distributable configuration contains `password=CHANGE_ME`, never the tested camera's password.

## Scope

This release exposes a video-only H.264 profile. Audio, snapshots, PTZ, and motion events are not implemented. It does not add Protect AI features. Other camera models and unlisted Protect versions have not been tested, and no formal ONVIF certification is claimed.

## Repository layout

| Directory | Contents |
| --- | --- |
| `sd/` | Original Fritz SD layout plus `yi-onvif/`; use the base-hack instructions for initial setup |
| `sd/yi-onvif/` | Tested camera-only add-on and clean configuration template |
| `onvif/src/` | Custom video normalizer, RTSP server, and ARMv5 helpers |
| `onvif/build/` | Build/assembly scripts, overlaid onto the complete release source bundle |
| `onvif/patches/` | Reviewable changes to ONVIF, lighttpd, and live555 |
| `docs/` | English installation, operation, troubleshooting, and build guides |
| `tools/` | Runtime diagnostics, offline verification, release packaging, and source preparation |

Download the installation package, corresponding sources, documentation, and checksums from [the test5 release](https://github.com/direk/yi-hack/releases/tag/onvif-test5). Camera credentials, device backups, experiment logs, and computer relays are excluded from this repository.

## Attribution and licenses

Base hack: [fritz-smh/yi-hack](https://github.com/fritz-smh/yi-hack). ONVIF implementation: [roleoroleo/onvif_simple_server](https://github.com/roleoroleo/onvif_simple_server). The video path uses live555 2024-10-24 and FFmpeg 7.1.1 libraries. See [architecture and licensing](docs/ARCHITECTURE.md); dependency license texts accompany the package.
