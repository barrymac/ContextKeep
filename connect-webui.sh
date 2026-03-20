#!/bin/bash
# ContextKeep - Connect to Server WebUI (LEGACY - use start-local-webui.sh instead)
# Creates SSH tunnel to access remote WebUI
# NOTE: Remote server doesn't have Kanban feature. Use ./start-local-webui.sh for full features.

SERVER="root@138.199.229.229"
REMOTE_PORT=5000
LOCAL_PORT=5001

echo "⚠️  WARNING: This connects to the REMOTE server"
echo "   The remote server does NOT have the Kanban Job Board feature."
echo "   Use ./start-local-webui.sh for the full feature set."
echo ""
read -p "Continue with remote tunnel? (y/n): " confirm
if [[ "$confirm" != "y" ]]; then
    echo "Cancelled. Use ./start-local-webui.sh instead."
    exit 0
fi

echo ""
echo "🧠 ContextKeep Remote WebUI Tunnel"
echo "=================================="
echo "Server: $SERVER"
echo "Local URL: http://localhost:5001"
echo ""
echo "Press Ctrl+C to close tunnel"
echo ""

# Create SSH tunnel
ssh -L $LOCAL_PORT:localhost:$REMOTE_PORT $SERVER -N