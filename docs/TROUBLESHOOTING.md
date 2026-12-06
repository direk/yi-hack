# Troubleshooting

Check three stages separately: original fritz-smh video, corrected video, and ONVIF adoption. Use the address of the camera you are testing.

## Inspect the camera

```sh
sh /tmp/hd1/yi-onvif/diag.sh
netstat -ltnp
netstat -tn
ps
```

Expected processes: `yi_normalize`, `yi_h264_server`, `lighttpd`, and `wsd_simple_server`. The ONVIF server runs on demand through CGI and need not remain in `ps`.

RTSP must listen on **IPv4 `0.0.0.0:28554`**, and ONVIF HTTP on 8080. An established recorder connection indicates connectivity, not proof of decoded video.

## Logs

```sh
cat /tmp/yi-native-normalize.log
cat /tmp/yi-native-rtsp.log
tail -n 25 /tmp/yi-onvif-http-console.log
tail -n 25 /tmp/yi-onvif-http-error.log
tail -n 25 /tmp/yi-onvif-wsd-console.log
```

For automatic startup:

```sh
cat /tmp/yi-onvif-boot.log
```

Test5 reports `Timestamped H264 access units` and `RTSP ready on port 28554`. The two health JSON files shown by `diag.sh` update every ten seconds. Compare counters over time: `read_au`, `sent_au`, and `received_au` should advance; `source_errors`, `socket_errors`, `dropped_au`, and `rejected_au` should remain stable during normal viewing.

`diag.sh` also checks the historical `/tmp/yi-onvif-filter.log`. The old `rtsp_filter` is not part of the final video path.

## Common symptoms

| Symptom | What to check |
| --- | --- |
| Original RTSP on 554 also fails | Fix the base hack, camera video, Wi-Fi, and `rtspsvrM` first. |
| 554 works, 28554 fails | Wait 15–30 seconds; inspect both native logs, processes, and IPv4 listener. |
| Adoption succeeds but video is black | Test 28554 in VLC. Use test5 for Protect 7.3.74. Reopen the Protect view. |
| Corrected RTSP works but Protect has no image | Check recorder access to 28554. A changed URI/profile after adoption may require adding the device again. |
| `Invalid credentials` | Use `admin` and the ONVIF password, not root credentials. Run `setup.sh`; check `date -u` and time synchronization. |
| Discovery fails | Check HTTP 8080 and `wsd_simple_server`. Multicast UDP 3702 may not cross VLANs; try entering IP/8080 manually. |
| `Run setup.sh first` | The configuration still has an empty password or `CHANGE_ME`. Run setup on this camera. |
| `Wrong SD location` | Check the mount, exact folder name, and absence of an extra directory level. |
| `Illegal instruction` or executable-format failure | Check Hi3518/ARMv5TE compatibility and transfer integrity before enabling startup. |
| `RTSP server failed` or occupied port | Inspect `netstat -ltnp` and `ps`; stop the existing add-on instance before starting another. |
| `A PID ... is running` | Use `stop.sh` and inspect `ps`. Do not kill an unrelated process based on a stale PID file. |
| Manual startup works, automatic startup fails | Check the three-line hook, SD availability, and boot log. Do not rerun the entire base initialization script. |

## Issues addressed in test4 and test5

- lighttpd tolerates the missing ambient-capabilities API in kernel 3.0.8.
- Password setup updates both persistent and runtime configuration.
- H.264 header normalization and RTP repacketization replace the unsuccessful raw relay/plain-go2rtc approach.
- The final server uses live555 2024-10-24; a newer fork failed the reconnect/multiple-client tests.
- Unsupported `SO_REUSEPORT` no longer causes the stream setup to scan ports indefinitely.
- The server requires IPv4 and enables address reuse, fixing a rapid restart that otherwise left an IPv6-only listener.

## Include in a bug report

Camera model, serial prefix, `uname -a`, relevant CPU information, Protect version, results for both RTSP endpoints, and redacted logs. Do not share `etc/onvif.conf`, `/tmp/yi-onvif.conf`, Wi-Fi configuration, or a full SD backup. FAT32 cannot enforce Unix file-permission protection for saved passwords.

## Test5 stream checks

On the test computer, with FFmpeg installed:

```sh
python3 tools/check_rtsp_decode.py rtsp://CAMERA_IP:28554/ch0_0.h264 --duration 300
```

This decodes without saving pictures and fails on damaged frames, warnings, an incomplete test, or a long frame gap. The output reports the achieved frame count and timing. It does not impose a 30 fps target.

For an intentional slow-viewer test on a separate connection:

```sh
python3 tools/probe_rtsp_backpressure.py rtsp://CAMERA_IP:28554/ch0_0.h264 --pause 8
```

The slow connection may be closed. The meaningful checks are that other viewers remain decodable and new connections recover. Do not expect this test to keep an intentionally stalled connection alive indefinitely.
