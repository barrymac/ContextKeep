#!/bin/sh
set -e

python server.py --transport sse --host 0.0.0.0 --port 5100 &
MCP_PID=$!

python webui.py &
WEBUI_PID=$!

trap "kill $MCP_PID $WEBUI_PID 2>/dev/null; exit 0" TERM INT

wait $MCP_PID
wait $WEBUI_PID
