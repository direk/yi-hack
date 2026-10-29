# Custom camera-native components

- `yi_normalize.c`: RTSP/TCP demux, H.264 header filters, and FIFO output.
- `yi_h264_server.cpp`: shared-source live555 RTSP server with mandatory IPv4 binding.
- `arm_sync.c`: Linux ARMv5 atomic operations needed by the C++ runtime.

These are the sources used in test4. See [building](../../docs/BUILDING.md) for the complete dependency bundle and build scripts. Component license terms are described in [architecture](../../docs/ARCHITECTURE.md).
