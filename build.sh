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
mkdir -p /tmp/storage/videos
mkdir -p /tmp/storage/extracted_frames
mkdir -p /tmp/storage/annotated_frames
mkdir -p /tmp/storage/enrolled_faces

echo "=== Build complete ==="
