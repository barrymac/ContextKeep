#!/bin/bash
# ContextKeep - Sync Data from Server
# Backs up server memories to local and optionally starts local WebUI

SERVER="root@138.199.229.229"
REMOTE_DATA="/root/ContextKeep/data/"
LOCAL_DIR="$(dirname "$0")"
LOCAL_DATA="$LOCAL_DIR/data/"

echo "🧠 ContextKeep Sync"
echo "==================="
echo ""

# Create local data directory if needed
mkdir -p "$LOCAL_DATA/memories"

# Sync from server
echo "📥 Syncing memories from server..."
rsync -avz --delete "$SERVER:$REMOTE_DATA" "$LOCAL_DATA"

# Count synced memories
MEMORY_COUNT=$(ls "$LOCAL_DATA/memories/"*.json 2>/dev/null | wc -l | tr -d ' ')
echo ""
echo "✅ Synced $MEMORY_COUNT memories"
echo "📁 Local path: $LOCAL_DATA"
echo ""

# Ask if user wants to start local WebUI
read -p "Start local WebUI? (y/n) " -n 1 -r
echo ""
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "🚀 Starting local WebUI at http://localhost:5001"
    echo "📋 Kanban Board: http://localhost:5001/job-board"
    echo "Press Ctrl+C to stop"
    cd "$LOCAL_DIR"
    source venv/bin/activate
    python webui.py
fi