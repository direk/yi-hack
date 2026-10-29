#!/bin/sh
# Called at the end of fritz-smh SD startup. No firmware partition writes.
BASE=/tmp/hd1/yi-onvif
sleep 2
sh "$BASE/start.sh" > /tmp/yi-onvif-boot.log 2>&1
