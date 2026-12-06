# Changes and release status

## test5 — December 6, 2026

- Complete access units over bounded local Unix datagrams replace the blocking byte FIFO.
- Source-derived timestamps replace the synthetic file playback clock; timestamps are bounded by arrival time.
- Continuous source draining, input-error detection, and read-deadline reconnection.
- Complete RTP/TCP writes or connection shutdown instead of silently omitting packets.
- New viewers and lagging readers recover from IDR pictures.
- Health counters, a strict decoder test, and a reproducible slow-reader probe.
- Managed service stop waits before restart. Credentials and camera identity are preserved on upgrade.
- Protect 7.3.74 image confirmed on two Hi3518 cameras; 8209 frames decoded without errors across about 12 minutes of tests.
- Service restart and software reboot/automatic startup checked on the primary camera. The second camera was updated without rebooting.
- Validation details and limits are recorded in `verification-runtime.json`.

## test4 — October 29, 2026

- Camera-native `yi_normalize` and `yi_h264_server`; no external relay.
- H.264 header normalization and RTP repacketization without video re-encoding.
- live555 2024-10-24 with concurrent/reconnecting client checks.
- Linux 3.0.8 `SO_REUSEPORT` compatibility and rapid IPv4 restart fixes.
- ONVIF password changes applied to persistent and active configuration.
- SD startup hook, with a backup of the prior startup script.
- Protect adoption and video confirmed after the final service restart.

## English documentation and publication

- Manual installation on another compatible camera, including distinct identity and password.
- Startup, upgrade, rollback, removal, troubleshooting, and build instructions.
- Tested runtime preserved while documentation and distribution layout were organized.
- Private SD backups, credentials, experimental relays, and logs excluded from publication.
- Original Fritz history retained in the GitHub fork.

## Historical experiments

Test1–3 were intermediate ONVIF/RTSP relay experiments, not the final Protect video solution. go2rtc with FFmpeg transcode or header filtering helped narrow the issue; plain go2rtc forwarding did not work. No computer relay is included in the final installation.

The original test4 publication did not include a full power-cycle or endurance test. Test5 validation is recorded separately.
