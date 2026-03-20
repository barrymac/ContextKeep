#!/bin/bash
# ContextKeep - Start Local WebUI
# Starts the WebUI on port 5001 (avoiding macOS AirPlay on 5000)

cd "$(dirname "$0")"

echo "🧠 ContextKeep Local WebUI"
echo "=========================="
echo ""
echo "Starting server on port 5001..."
echo "Memory Manager: http://localhost:5001/"
echo "Kanban Board:   http://localhost:5001/job-board"
echo ""
echo "Press Ctrl+C to stop"
echo ""

source venv/bin/activate
python webui.py