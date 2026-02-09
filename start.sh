#!/bin/bash

# CyberGuard Quick Start Script

set -e

echo "🛡️  CyberGuard - Autonomous Cyber Defense System"
echo "================================================"
echo

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    exit 1
fi

# Check if Docker Compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p data/raw runtime/windows

# Check if DriftCatcher API is accessible
echo "🔍 Checking DriftCatcher API..."
DRIFTCATCHER_URL="${DRIFTCATCHER_API_URL:-http://localhost:8000}"

if curl -s -f "${DRIFTCATCHER_URL}/health" > /dev/null 2>&1; then
    echo "✅ DriftCatcher API is accessible at ${DRIFTCATCHER_URL}"
else
    echo "⚠️  Warning: DriftCatcher API not accessible at ${DRIFTCATCHER_URL}"
    echo "   Make sure DriftCatcher is running or set DRIFTCATCHER_API_URL"
    echo "   Example: export DRIFTCATCHER_API_URL=http://192.168.1.100:8000"
    echo
fi

# Build Docker image
echo "🏗️  Building Docker image..."
docker build -t cyberguard:latest .

# Start container
echo "🚀 Starting CyberGuard..."
docker-compose up -d

# Wait for container to be ready
echo "⏳ Waiting for CyberGuard to start..."
sleep 5

# Check if container is running
if docker ps | grep -q cyberguard-app; then
    echo "✅ CyberGuard is running!"
    echo
    echo "📊 Access Dashboard:"
    echo "   http://localhost:8080"
    echo
    echo "📋 View logs:"
    echo "   docker-compose logs -f cyberguard"
    echo
    echo "🛑 Stop CyberGuard:"
    echo "   docker-compose down"
else
    echo "❌ Failed to start CyberGuard"
    echo "   Check logs: docker-compose logs cyberguard"
    exit 1
fi
