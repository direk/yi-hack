# Building and packaging

## Installation does not require compilation

Use the ready-made installation ZIP for compatible hardware. Build tools run on a development computer only; no computer service is needed for normal video operation.

## Complete sources

Extract `yi22cn-onvif-test4-sources.tar.gz` into a **fresh writable directory**. It contains modified ONVIF, lighttpd, live555, FFmpeg, json-c, and mbedTLS sources with build scripts. Do not reuse historical CMake caches containing paths from another machine or directory.

The three custom source files in the repository are convenient for review. They are not a standalone replacement for the dependency source bundle.

## Tested build environment

macOS on Apple Silicon, Python 3, CMake, GNU make, LLVM, and Zig 0.14.1. Place the extracted compiler at `zig-aarch64-macos-0.14.1/` beside the build scripts, or adjust the scripts for your host.

The scripts use Homebrew paths `/opt/homebrew/opt/llvm/bin/llvm-nm` and `llvm-strip`. Adjust them on another system. A clean rebuild on a different host has not been verified.

## Prepare a build tree from this fork

Download the [complete corresponding-source archive](https://github.com/direk/yi-hack/releases/download/onvif-test4/yi22cn-onvif-test4-sources.tar.gz) and keep it outside `dist/`. From the cloned fork, run:

```sh
python3 tools/prepare_build.py /path/to/yi22cn-onvif-test4-sources.tar.gz
cd .build/yi-onvif
```

The preparation tool overlays the fork's tracked native sources and build scripts onto the complete, already patched dependency tree. It refuses to replace an existing output directory. Python 3.12 or later is required.

## Build order

**On the development computer, inside the extracted source directory:**

```sh
python3 build.py
python3 build-normalizer.py
python3 build-live.py
python3 link-live.py
python3 assemble.py
python3 assemble-native.py
```

`build.py` builds ONVIF/lighttpd and a historical relay required by baseline packaging. `assemble-native.py` produces the final camera-only package and removes the unused relay. Install **`package-native/yi-onvif`**, not the intermediate baseline package produced by `assemble.py`.

Important details:

- FFmpeg programs, threading, and unnecessary codec components are disabled.
- Selected filters include `h264_metadata`, `extract_extradata`, and runtime `dump_extra`.
- The configure-time name of the last filter is **`dump_extradata`**.
- `link-normalizer.py` explicitly links `aom_film_grain.o` for this minimal FFmpeg 7.1.1 selection.
- SPS/PPS parameters must be collected before filter initialization.
- Use the supplied patched live555 sources. Replacing them with the latest fork revision would discard the tested fixes and behavior.

The original `assemble*.py` scripts generate short English package notes. Include the current English installation and operation guides when redistributing your rebuild. Changes to binaries or runtime scripts require fresh hardware testing; the existing report describes only the tested build.

## Documentation release packaging

The release tool checks runtime file hashes, shell syntax, documented shell blocks, relative links, a clean `CHANGE_ME` configuration, and the automatic-startup edit on a simulated SD directory. It does not contact the camera or run network services.

From the cloned fork, verify or package using:

```sh
python3 tools/package_release.py --check
python3 tools/package_release.py --source-bundle /path/to/yi22cn-onvif-test4-sources.tar.gz
```

The input bundle must be outside `dist/`, which is the output directory. Full dependency sources are supplied through the release asset; they are not duplicated as a vendor tree in Git. The package tool refreshes documentation without changing the 183 tested runtime files. Installation requires only the ZIP's `yi-onvif` folder.
