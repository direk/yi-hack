# Manual installation on another camera

This guide assumes a **compatible camera already running fritz-smh/yi-hack**. It does not install the base hack, configure the camera's initial Wi-Fi connection, or flash firmware. Do not clone the first camera's complete card: it includes device-specific network settings and credentials.

## 1. Check hardware and the original stream

Set up the new camera using its own fritz-smh configuration and a unique IP address. First open its original stream in VLC:

```text
rtsp://NEW_CAMERA_IP:554/ch0_0.h264
```

The add-on requires this source. If it does not work, fix the base installation before proceeding.

Connect to the new camera over Telnet using its root credentials. Use this camera's own root credentials; another installation may use a different `ROOT_PASSWORD`.

**Run on the camera:**

```sh
uname -a
cat /proc/cpuinfo
cat /proc/meminfo
cat /proc/mounts
```

The tested platform reports `Hardware: hi3518`, ARM926EJ-S / ARMv5TE, and Linux 3.0.8. The SD card must be mounted at `/tmp/hd1`. A 22CN prefix is only a clue; it is not a substitute for checking the processor. These binaries are not a universal firmware for other SoCs.

Back up the **new camera's own card**, especially `test/equip_test.sh` and its network configuration. A backup of a different camera is not a generic installer.

## 2. Copy the package to SD

Download and extract the installation ZIP from [GitHub Releases](https://github.com/direk/yi-hack/releases/tag/onvif-test5). Power off the camera before removing its card. Copy the extracted **`yi-onvif` folder** into the SD root, retaining the existing fritz-smh files.

Expected card layout:

```text
SD/
├── test/
│   └── equip_test.sh       # existing fritz-smh script
├── ...                     # other existing files
└── yi-onvif/
    ├── bin/
    ├── etc/
    ├── www/
    ├── setup.sh
    ├── start.sh
    ├── stop.sh
    ├── boot.sh
    └── diag.sh
```

Do not copy the entire development project or source archive. Avoid an extra directory level such as `yi22cn-onvif-test5/yi-onvif/`.

Reinsert the card, power up, and reconnect over Telnet. If using an already enabled fritz-smh FTP server instead, upload to `/tmp/hd1/yi-onvif/`. FTP credentials depend on your base setup.

## 3. Check file placement and binary compatibility

**Run on the camera:**

```sh
ls -l /tmp/hd1/yi-onvif/start.sh
chmod 755 /tmp/hd1/yi-onvif/bin/*
chmod 755 /tmp/hd1/yi-onvif/*.sh
chmod 755 /tmp/hd1/yi-onvif/www/onvif/*_service
/tmp/hd1/yi-onvif/bin/lighttpd -v
/tmp/hd1/yi-onvif/bin/yi_normalize
/tmp/hd1/yi-onvif/bin/yi_h264_server
```

The last two commands intentionally have no arguments: they should print `usage:` and exit with status 2. That is expected. Do not enable automatic startup after an `Illegal instruction`, `Segmentation fault`, or executable-format error.

## 4. Set this camera's identity and password

Use the clean configuration supplied in the package, not the first camera's `etc/onvif.conf`.

Set a distinct ONVIF serial identifier. The example below uses `Yi22CN-CAMERA-02`; choose a different value for every camera. This is a software identifier, not a change to the factory serial number.

**Run on the camera:**

```sh
BASE=/tmp/hd1/yi-onvif
awk '/^serial_num=/ {$0="serial_num=Yi22CN-CAMERA-02"} {print}' \
    "$BASE/etc/onvif.conf" > "$BASE/etc/onvif.conf.new"
mv "$BASE/etc/onvif.conf.new" "$BASE/etc/onvif.conf"
sh "$BASE/setup.sh"
```

`setup.sh` prompts for the ONVIF password for **admin**. Use at least eight characters. Supported characters are ASCII letters, digits, and `@_.!-`. Input is hidden. This password is separate from root and RTSP credentials.

Discovery UUIDs are derived from the camera interface's MAC address. Do not copy the first camera's MAC or UUID. `start.sh` selects the default-route interface, with `ra0` as a fallback.

The `%s` placeholder in the configured RTSP URL is replaced with the camera address. Leave it as `%s`; do not hard-code the first camera's IP.

## 5. Start manually and test video

**Run on the camera:**

```sh
sh /tmp/hd1/yi-onvif/start.sh
```

Allow a few seconds for the next keyframe and the Protect playback buffer. `Started` confirms the processes were launched; verify video separately.

Open the corrected endpoint in VLC:

```text
rtsp://NEW_CAMERA_IP:28554/ch0_0.h264
```

VLC is only a test player. It is not a relay and can be closed after testing.

## 6. Adopt in UniFi Protect

Test5 video was confirmed with Protect **7.3.74** on two cameras. The adoption workflow was originally tested with Protect **7.3.70**:

1. Enable **Discover Third-Party Cameras**.
2. Select the new camera. Start with direct communication between the camera and recorder on the same network.
3. Enter user `admin` and the password set in step 4.
4. If entering the address manually, use the new camera's IP and ONVIF port **8080**. The complete endpoint is `http://NEW_CAMERA_IP:8080/onvif/device_service`.
5. Open the live view and verify the image. Successful adoption alone is not a video test.

Protect needs access to camera TCP ports **8080** and **28554**. Automatic discovery uses multicast UDP **3702**, which may not cross VLANs. Keep the base hack's time synchronization working: ONVIF WSSE authentication requires a correct UTC clock.

## 7. Enable automatic startup after the manual test succeeds

This fork already includes the optional hook in its `sd/test/equip_test.sh`. When adding the package to an older fritz-smh installation, use the block below. The hook is for the **existing fritz-smh `test/equip_test.sh`**. Do not replace the entire script or apply it blindly to another hack's startup mechanism.

**Run on the camera:**

```sh
BOOT=/tmp/hd1/test/equip_test.sh
BACKUP=/tmp/hd1/test/equip_test.sh.before-yi-onvif-test5
if [ -f "$BOOT" ]; then
    if ! grep -q '^# BEGIN yi-onvif native startup$' "$BOOT"; then
        if [ ! -e "$BACKUP" ]; then
            cp "$BOOT" "$BACKUP"
        fi
        cat >> "$BOOT" <<'EOF'

# BEGIN yi-onvif native startup
[ ! -f /tmp/hd1/yi-onvif/boot.sh ] || sh /tmp/hd1/yi-onvif/boot.sh &
# END yi-onvif native startup
EOF
    fi
    sh -n "$BOOT"
else
    echo 'Existing fritz-smh startup script not found; no hook was installed.'
fi
```

The hook belongs at the end, after the original RTSP startup. Repeating this block does not add another copy. `boot.sh` starts the add-on in the background and writes `/tmp/yi-onvif-boot.log`.

**Do not execute the complete `equip_test.sh` manually on an already running camera.** It would repeat the base hack's initialization. Restart only the add-on using `stop.sh` and `start.sh`.

## 8. Verify this installation

Check adoption and video, then perform one service restart as described in [operations](OPERATIONS.md). When you can test a power cycle, power off and restart the camera, allow Wi-Fi and RTSP startup to complete, and check the Protect view again.

A software reboot and automatic startup were verified on the first test5 camera. The second camera was updated and its video checked without a reboot. Physical power removal remains untested. Record the hardware, base firmware, Protect version, and results for each additional camera rather than assuming all 22CN units are identical.
