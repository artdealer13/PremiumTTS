#!/usr/bin/env python3
import sys
import time
import webbrowser
import threading
from pathlib import Path

# Add current directory to Python path
sys.path.insert(0, str(Path(__file__).parent))

def open_browser():
    """Open web browser after a delay"""
    time.sleep(3)  # Wait for server to start
    try:
        webbrowser.open("http://127.0.0.1:8084")
        print("🌐 Browser opened at http://127.0.0.1:8084")
    except Exception as e:
        print(f"Could not open browser automatically: {e}")
        print("Please open http://127.0.0.1:8084 in your browser")

def main():
    """Main application launcher"""
    print("🎙️ MAgNOlia TTS v2.0.0")
    print("================================")
    print("🌟 Powered by Maksim Novihin")
    print("Starting MAgNOlia TTS...")
    print("🌐 The application will be available at: http://127.0.0.1:8084")
    print("📱 Your browser should open automatically")
    print("")
    print("Press Ctrl+C to stop the service")
    print("")
    
    # Start browser in a separate thread
    browser_thread = threading.Thread(target=open_browser)
    browser_thread.daemon = True
    browser_thread.start()
    
    # Import and run the service
    try:
        from app.tts_service import service
        service.run(host="127.0.0.1", port=8084, reload=False)
    except ImportError as e:
        print(f"Error importing service: {e}")
        print("Make sure you're running from the PremiumTTS directory")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n👋 MAgNOlia TTS stopped")
        sys.exit(0)

if __name__ == "__main__":
    main() 