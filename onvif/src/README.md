# Custom camera-native components

- `yi_normalize.c`: RTSP/TCP demux, H.264 header filters, and atomic, timestamped access-unit output.
- `yi_h264_server.cpp`: bounded-queue live555 RTSP server with mandatory IPv4 binding.
- `arm_sync.c`: Linux ARMv5 atomic operations needed by the C++ runtime.

`yi_au.h` defines the local record protocol. These are the test5 sources. See [building](../../docs/BUILDING.md) for the complete dependency bundle and build scripts. Component license terms are described in [architecture](../../docs/ARCHITECTURE.md).
