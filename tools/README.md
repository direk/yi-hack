# Verification, diagnostics, and packaging

`package_release.py` and `prepare_build.py` work offline. `check_rtsp_decode.py` and `probe_rtsp_backpressure.py` explicitly connect to the RTSP URL supplied on their command line; they never change camera settings or save pictures.

Verify the tracked runtime, documentation, and startup hook:

```sh
python3 tools/package_release.py --check
```

Generate assets using a complete source bundle downloaded from an existing release:

```sh
python3 tools/package_release.py --source-bundle /path/to/yi22cn-onvif-test4-sources.tar.gz
```

Keep the input outside `dist/`, which is the output directory. Packaging preserves modified dependencies, replaces project documentation, and excludes generated host-specific makefiles. Runtime identity is checked against `onvif/runtime-manifest.json`. Changed binaries or operational scripts require fresh hardware testing and a new reference.

Prepare a clean compilation tree:

```sh
python3 tools/prepare_build.py /path/to/yi22cn-onvif-test4-sources.tar.gz
```

See [building](../docs/BUILDING.md). Python 3.12 or later is required for extraction through the tar `data` filter.
