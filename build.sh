#!/usr/bin/env bash
set -e

echo "=== Building React frontend ==="
cd frontend
npm ci
npm run build
cd ..

echo "=== Installing Python dependencies ==="
pip install -r backend/requirements.txt

echo "=== Creating storage directories ==="
STORAGE_DIR="${STORAGE_ROOT:-/tmp/storage}"
mkdir -p "$STORAGE_DIR/videos"
mkdir -p "$STORAGE_DIR/extracted_frames"
mkdir -p "$STORAGE_DIR/annotated_frames"
mkdir -p "$STORAGE_DIR/enrolled_faces"

echo "=== Build complete ==="
