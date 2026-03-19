#!/bin/bash
# ContextKeep - Connect to Server WebUI
# Creates SSH tunnel to access remote WebUI at http://localhost:5000

SERVER="root@138.199.229.229"
REMOTE_PORT=5000
LOCAL_PORT=5000

echo "🧠 ContextKeep WebUI Tunnel"
echo "=========================="
echo "Server: $SERVER"
echo "Local URL: http://localhost:$LOCAL_PORT"
echo ""
echo "Press Ctrl+C to close tunnel"
echo ""

# Create SSH tunnel
ssh -L $LOCAL_PORT:localhost:$REMOTE_PORT $SERVER -N