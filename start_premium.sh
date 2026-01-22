#!/bin/bash

# MAgNOlia TTS Startup Script
# This script starts the MAgNOlia TTS service

echo "🎙️ MAgNOlia TTS v2.0.0"
echo "================================"
echo "🌟 Powered by Maksim Novihin"

# Check if we're in the right directory
if [ ! -f "app/tts_service.py" ]; then
    echo "❌ Error: tts_service.py not found"
    echo "Please run this script from the PremiumTTS directory"
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "../venv" ]; then
    echo "⚠️  Virtual environment not found. Creating one..."
    python3 -m venv ../venv
    echo "✅ Virtual environment created"
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source ../venv/bin/activate

# Install requirements
echo "📦 Installing requirements..."
pip install -r config/requirements.txt

# Copy service account key if it exists in parent directory
if [ -f "../service_account_key.json" ] && [ ! -f "service_account_key.json" ]; then
    echo "🔑 Copying service account key..."
    cp ../service_account_key.json ./
fi

# Start the service
echo "🚀 Starting MAgNOlia TTS..."
echo "🌐 The application will be available at: http://127.0.0.1:8084"
echo "📱 Your browser should open automatically"
echo ""
echo "Press Ctrl+C to stop the service"
echo ""

# Open browser after a delay
(sleep 3 && open "http://127.0.0.1:8084") &

# Start the Python service
python3 run_app.py 