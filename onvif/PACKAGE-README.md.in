# Yi Ants 22CN: ONVIF and RTSP for UniFi Protect

Release test4. Add-on for an existing fritz-smh installation on Hi3518/ARMv5TE.
Copy this `yi-onvif` folder to the SD root: `/tmp/hd1/yi-onvif` on the camera.
See [manual installation](docs/INSTALLATION.md) before enabling automatic startup.
Each camera needs its own identity and password. The template uses `CHANGE_ME`.

On the camera:

```sh
sh /tmp/hd1/yi-onvif/setup.sh
sh /tmp/hd1/yi-onvif/start.sh
```

Allow 15–30 seconds. ONVIF: `http://CAMERA_IP:8080/onvif/device_service`.
User: `admin`; password chosen in setup. Video: `rtsp://CAMERA_IP:28554/ch0_0.h264`.
ONVIF authentication does not add RTSP authentication.

All video processing runs on the camera without re-encoding. No computer relay is required.

- [Operation, upgrade, rollback, removal](docs/OPERATIONS.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Architecture and licenses](docs/ARCHITECTURE.md)
- [Building](docs/BUILDING.md)

Adoption, video, concurrent clients, reconnect, and service restart were verified
on one 22CN camera with Protect 7.3.70. Full power-cycle startup remains untested.
Audio, snapshots, PTZ, and motion events are not implemented.

Dependency license texts are included as `LICENSE-*`. Complete corresponding sources
and build scripts are supplied separately as `yi22cn-onvif-test4-sources.tar.gz`.
