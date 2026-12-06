# Operation, upgrades, and removal

Run the commands below **in a Telnet shell on the camera**. Persistent files live at `/tmp/hd1/yi-onvif`; runtime files and logs are in RAM under `/tmp`.

## Start, stop, and restart

```sh
sh /tmp/hd1/yi-onvif/start.sh
```

Do not start a second instance. The script refuses to continue if its recorded processes are already running.

To restart:

```sh
sh /tmp/hd1/yi-onvif/stop.sh
sh /tmp/hd1/yi-onvif/start.sh
```

Allow a few seconds for the next keyframe and the Protect playback buffer. `stop.sh` waits for managed processes to exit before returning. Rapid restart was tested after the IPv4 address-reuse fix. There is no need to rerun the base hack or restart Wi-Fi.

To stop only this add-on:

```sh
sh /tmp/hd1/yi-onvif/stop.sh
```

The original fritz-smh stream remains on port 554. Logs in `/tmp` do not survive a full camera restart reliably.

## Change the ONVIF password

```sh
sh /tmp/hd1/yi-onvif/setup.sh
```

The script updates the SD configuration and the active `/tmp/yi-onvif.conf`, when present. Update Protect to use the new `admin` password. This does not change root, FTP, or RTSP authentication.

## Configuration

| File | Purpose |
| --- | --- |
| `etc/onvif.conf` | Persistent ONVIF settings, serial identifier, and password |
| `/tmp/yi-onvif.conf` | Runtime copy created by `start.sh`, including the selected interface |
| `etc/lighttpd.conf` | HTTP/CGI on 8080 and installation-specific paths |
| `start.sh` | Input `rtsp://127.0.0.1:554/ch0_0.h264`; corrected output on 28554 |
| `boot.sh` | Background startup through fritz-smh; log `/tmp/yi-onvif-boot.log` |

Restart services after manual configuration edits. `setup.sh` is the exception because it updates the active password itself. Changing ports or the installation directory requires coordinated edits and is outside the standard installation procedure.

## Upgrade over FTP

Test5 changes the local video transport. Upgrade both native binaries and the startup scripts together using the complete package. Retain the camera's own credentials and identity.

Do not overwrite an executing binary. Upload the complete replacement folder to **`/tmp/hd1/yi-onvif.new`**, alongside the existing installation. Check that `.new` directly contains `start.sh`, `bin/`, and `etc/`.

The example preserves this camera's ONVIF configuration and keeps the previous package:

```sh
BASE=/tmp/hd1/yi-onvif
NEW=/tmp/hd1/yi-onvif.new
OLD=/tmp/hd1/yi-onvif.old-test4
if [ -f "$NEW/start.sh" ] && [ -f "$NEW/etc/onvif.conf" ] && [ ! -e "$OLD" ]; then
    cp "$BASE/etc/onvif.conf" "$NEW/etc/onvif.conf"
    sh "$BASE/stop.sh"
    sleep 2
    mv "$BASE" "$OLD"
    mv "$NEW" "$BASE"
    chmod 755 "$BASE"/bin/* "$BASE"/*.sh "$BASE"/www/onvif/*_service
    sh "$BASE/start.sh"
else
    echo 'Check the staging directory and backup name; no upgrade was performed.'
fi
```

If the backup directory already exists, choose another name rather than overwriting it. Preserving `onvif.conf` retains credentials and identity. Compare any custom edits to other files separately.

For card-reader upgrades, stop the add-on, power off, back up the card, and preserve this camera's `etc/onvif.conf` while replacing the folder. A clean package still contains `CHANGE_ME` and cannot authenticate automatically.

## Roll back an upgrade

Using the names above, and an unused `.failed-test5` directory:

```sh
BASE=/tmp/hd1/yi-onvif
OLD=/tmp/hd1/yi-onvif.old-test4
FAILED=/tmp/hd1/yi-onvif.failed-test5
if [ -f "$OLD/start.sh" ] && [ ! -e "$FAILED" ]; then
    sh "$BASE/stop.sh"
    sleep 2
    mv "$BASE" "$FAILED"
    mv "$OLD" "$BASE"
    sh "$BASE/start.sh"
else
    echo 'Backup not found or failed-package directory already exists.'
fi
```

## Disable automatic startup and remove the add-on

1. Stop the add-on using `stop.sh`.
2. Remove only this block from `/tmp/hd1/test/equip_test.sh`, retaining the rest of Fritz's script:

```sh
# BEGIN yi-onvif native startup
[ ! -f /tmp/hd1/yi-onvif/boot.sh ] || sh /tmp/hd1/yi-onvif/boot.sh &
# END yi-onvif native startup
```

3. Check the edited script:

```sh
sh -n /tmp/hd1/test/equip_test.sh
```

4. You may keep the folder under an unused name such as `yi-onvif.disabled`. The base hack and its original RTSP endpoint remain available.

Restore a complete startup-script backup only if it will not discard later edits you want to retain. The current manual installation instructions create `.before-yi-onvif-test5`; older installations may have `.before-yi-onvif-test4` or `.before-yi-native`.

## Development installation

The development camera's address was specific to that device; it is not a package default. Its credentials and SD backup are not distributed. Video was confirmed after the final rapid restart, and the computer relay was stopped. The temporary recovery job used during development was removed and is not part of installation.
