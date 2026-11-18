#!/bin/bash
# usage: lab/tmp_iproxy_run.sh "<remote command>" [timeout]
CMD="$1"; TO="${2:-60}"
UDID=<DEVICE_UDID_14_6>
iproxy 2230 2224 -u $UDID >/dev/null 2>&1 & IPID=$!
sleep 2
ssh -p 2230 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    -o LogLevel=ERROR -o ConnectTimeout=8 spby@127.0.0.1 "$CMD" 2>/dev/null
RC=$?
kill $IPID 2>/dev/null
exit $RC
