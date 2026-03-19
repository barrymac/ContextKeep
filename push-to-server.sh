#!/bin/bash
# ContextKeep - Push Local Data to Server
# Uploads local memories to server (use with caution!)

SERVER="root@138.199.229.229"
REMOTE_DATA="/root/ContextKeep/data/"
LOCAL_DIR="$(dirname "$0")"
LOCAL_DATA="$LOCAL_DIR/data/"

echo "🧠 ContextKeep - Push to Server"
echo "==============================="
echo ""
echo "⚠️  WARNING: This will overwrite server data!"
echo ""

# Count local memories
MEMORY_COUNT=$(ls "$LOCAL_DATA/memories/"*.json 2>/dev/null | wc -l | tr -d ' ')
echo "Local memories: $MEMORY_COUNT"
echo ""

read -p "Continue? (y/n) " -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Cancelled."
    exit 0
fi

# Push to server
echo "📤 Pushing memories to server..."
rsync -avz --delete "$LOCAL_DATA" "$SERVER:$REMOTE_DATA"

echo ""
echo "✅ Done!"