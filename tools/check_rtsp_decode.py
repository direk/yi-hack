#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Strictly decode an RTSP stream without saving pictures; report timed freezes.

Requires ffmpeg on the test computer. This never changes camera settings.
Example: python3 tools/check_rtsp_decode.py rtsp://CAMERA:28554/ch0_0.h264 --duration 300
"""
import argparse
import json
from pathlib import Path
import subprocess
import threading
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url')
    parser.add_argument('--duration', type=float, default=60)
    parser.add_argument('--max-gap', type=float, default=5)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.duration <= 0 or args.max_gap <= 0:
        parser.error('Duration and maximum frame gap must be positive')
    command = [
        'ffmpeg', '-hide_banner', '-v', 'warning', '-xerror', '-err_detect', 'explode',
        '-rtsp_transport', 'tcp', '-timeout', '10000000', '-threads', '1',
        '-i', args.url, '-map', '0:v:0', '-t', str(args.duration),
        '-fps_mode', 'passthrough', '-enc_time_base', '1:90000',
        '-f', 'null', '-', '-stats_period', '0.5', '-progress', 'pipe:1', '-nostats',
    ]
    started = time.monotonic()
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    fields, errors = {}, []
    timing = {'last_frame': 0, 'last_change': None, 'max_gap': 0.0}

    def progress():
        for line in process.stdout:
            if '=' not in line:
                continue
            key, value = line.strip().split('=', 1)
            fields[key] = value
            if key == 'frame' and int(value) > timing['last_frame']:
                now = time.monotonic()
                if timing['last_change'] is not None:
                    timing['max_gap'] = max(timing['max_gap'], now - timing['last_change'])
                timing['last_frame'], timing['last_change'] = int(value), now

    def stderr():
        errors.append(process.stderr.read())

    workers = [threading.Thread(target=progress), threading.Thread(target=stderr)]
    for worker in workers:
        worker.start()
    timed_out = False
    try:
        process.wait(timeout=args.duration + 40)
    except subprocess.TimeoutExpired:
        timed_out = True
        process.kill()
        process.wait()
    for worker in workers:
        worker.join()
    elapsed = time.monotonic() - started
    stderr_text = ''.join(errors)
    try:
        media_seconds = int(fields.get('out_time_us', '0')) / 1e6
    except ValueError:
        media_seconds = 0.0
    passed = (process.returncode == 0 and not stderr_text and not timed_out
              and timing['last_frame'] > 0 and media_seconds >= args.duration * 0.98
              and timing['max_gap'] <= args.max_gap)
    result = {
        'passed': passed, 'exit': process.returncode, 'timed_out': timed_out,
        'requested_seconds': args.duration, 'wall_seconds': round(elapsed, 2),
        'media_seconds': round(media_seconds, 3), 'decoded_frames': timing['last_frame'],
        'max_frame_gap_seconds': round(timing['max_gap'], 3),
        'last_progress': fields, 'stderr': stderr_text,
    }
    encoded = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(encoded)
    print(encoded, end='')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
