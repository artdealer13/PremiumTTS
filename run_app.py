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
    try:
        from app.tts_service import service
    except ImportError as e:
        print(f"Import error: {e}")
        print("Fix: ./start_premium.sh  OR:  source .venv/bin/activate && pip install -r config/requirements.txt")
        sys.exit(1)
    except FileNotFoundError as e:
        print(f"Config error: {e}")
        print("Add service_account_key.json to the project root (or parent folder).")
        sys.exit(1)
    except ValueError as e:
        if "service_account_key" in str(e):
            print(f"Config error: {e}")
            print("Fix the JSON in service_account_key.json.")
            sys.exit(1)
        raise

    print("MAgNOlia TTS v2.0.0 | http://127.0.0.1:8084 | Ctrl+C to stop")
    browser_thread = threading.Thread(target=open_browser, daemon=True)
    browser_thread.start()

    try:
        service.run(host="127.0.0.1", port=8084, reload=False)
    except KeyboardInterrupt:
        print("\nStopped.")
        sys.exit(0)

if __name__ == "__main__":
    main() 