# Original cross-build scripts

These scripts belong at the root of the extracted corresponding-source bundle, next to its dependency directories. Use `tools/prepare_build.py` to create that build tree and overlay the tracked scripts and custom sources.

`legacy/rtsp_filter.c` is retained only because the intermediate assembly step builds it. The final native package removes that relay. It is not used by the camera-only stream.

See the repository's English build guide. The source bundle contains all modified dependencies and license files; the Zig compiler is obtained separately.
