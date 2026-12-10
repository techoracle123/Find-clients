#!/usr/bin/env bash
# CLIENTHUNTER AI startup (macOS/Linux/WSL)
set -e
cd "$(dirname "$0")"

echo "[1/4] Backend dependencies..."
python3 -m pip install -r backend/requirements.txt --quiet

echo "[2/4] Frontend dependencies..."
(cd frontend && npm install --silent)

echo "[3/4] Starting backend on :8000..."
(cd backend && python3 -m uvicorn app.main:app --port 8000) &
BACK=$!

echo "[4/4] Starting frontend on :5173..."
(cd frontend && npm run dev) &
FRONT=$!

echo ""
echo "Dashboard: http://localhost:5173"
echo "API:       http://localhost:8000"
echo "Ctrl+C to stop."
trap "kill $BACK $FRONT 2>/dev/null" EXIT
wait
