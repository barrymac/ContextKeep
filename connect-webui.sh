#!/bin/bash
# ContextKeep - Connect to Server WebUI via SSH Tunnel
# Note: Remote server does NOT have Kanban. Use ./start-local-webui.sh for full features.

SERVER="root@138.199.229.229"
REMOTE_PORT=5000
LOCAL_PORT=5001

echo "🧠 ContextKeep Remote WebUI Tunnel"
echo "=================================="
echo "⚠️  Note: Remote server has no Kanban feature"
echo "Server: $SERVER"
echo "Local URL: http://localhost:5001"
echo ""
echo "Press Ctrl+C to close tunnel"
echo ""

# Create SSH tunnel
ssh -L $LOCAL_PORT:localhost:$REMOTE_PORT $SERVER -N