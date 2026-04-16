#!/usr/bin/env python3
"""
Baseline Capture Script for Magnolia TTS v1
Synthesizes control texts using current v1 API and saves results for comparison.
"""

import json
import os
import sys
import requests
import hashlib
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

# Configuration
PROJECT_ROOT = Path(__file__).parent.parent
BASELINE_DIR = PROJECT_ROOT / "tests" / "data" / "v1_baseline"
BASELINE_TEXTS_FILE = PROJECT_ROOT / "tests" / "data" / "baseline_texts.json"
BASELINE_MANIFEST = BASELINE_DIR / "baseline_manifest.json"

# API endpoint (local dev server assumed)
API_BASE_URL = os.getenv("TTS_API_URL", "http://localhost:8084")
SYNTHESIZE_ENDPOINT = f"{API_BASE_URL}/synthesize_v2"  # Use v2 endpoint

# Voices and parameters for baseline
PILOT_VOICES = ["alena", "filipp"]  # Start with 2 voices for quick baseline
DEFAULT_SPEED = 1.0
DEFAULT_EMOTION = "neutral"
DEFAULT_FORMAT = "mp3"


def load_baseline_texts() -> Dict:
    """Load control texts from JSON manifest."""
    if not BASELINE_TEXTS_FILE.exists():
        print(f"❌ Baseline texts file not found: {BASELINE_TEXTS_FILE}")
        return None
    
    with open(BASELINE_TEXTS_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def file_hash(content: bytes) -> str:
    """Calculate SHA256 hash of audio file."""
    return hashlib.sha256(content).hexdigest()


def synthesize_text(text: str, voice: str, speed: float = DEFAULT_SPEED, 
                   emotion: str = DEFAULT_EMOTION, format: str = DEFAULT_FORMAT) -> Optional[bytes]:
    """Call v2 synthesis API. Returns audio bytes or None if failed."""
    try:
        data = {
            "text": text,
            "voice": voice,
            "speed": str(speed),
            "emotion": emotion,
            "format": format,
            "language": "ru-RU",
            "sampleRate": "48000"
        }
        
        response = requests.post(SYNTHESIZE_ENDPOINT, data=data, timeout=30)
        
        if response.status_code == 200:
            return response.content
        else:
            print(f"⚠️  Synthesis failed for voice={voice}, text={text[:30]}... "
                  f"HTTP {response.status_code}")
            if response.text:
                print(f"     Response: {response.text[:100]}")
            return None
    
    except requests.exceptions.ConnectionError:
        print(f"❌ Cannot connect to API at {API_BASE_URL}")
        print("   Make sure the TTS server is running: python run_app.py")
        return None
    except Exception as e:
        print(f"❌ Synthesis error: {e}")
        return None


def run_baseline_capture():
    """Main baseline capture workflow."""
    print("=" * 70)
    print("🎯 Baseline Capture for Magnolia TTS v1")
    print("=" * 70)
    
    # Verify API is accessible
    print(f"\n🔗 Checking API at {API_BASE_URL}...")
    try:
        test_params = {"text": "Hello", "voice": "alena"}
        response = requests.get(SYNTHESIZE_ENDPOINT, params=test_params, timeout=5)
        if response.status_code == 200:
            print(f"✅ API is accessible (endpoint: {SYNTHESIZE_ENDPOINT})")
        else:
            print(f"⚠️  API responded with {response.status_code}")
    except requests.exceptions.ConnectionError:
        print(f"❌ Cannot reach API at {API_BASE_URL}")
        print("   Start the server with: python run_app.py")
        return False
    except Exception as e:
        print(f"❌ API error: {e}")
        return False
    
    # Load baseline texts
    print(f"\n📖 Loading baseline texts from {BASELINE_TEXTS_FILE.name}...")
    baseline_data = load_baseline_texts()
    if not baseline_data:
        return False
    
    control_texts = baseline_data.get("baseline_control_texts", [])
    print(f"✅ Loaded {len(control_texts)} control texts")
    
    # Create output manifest
    manifest = {
        "metadata": {
            "created_at": datetime.now().isoformat(),
            "api_url": API_BASE_URL,
            "api_version": "v1",
            "voices": PILOT_VOICES,
            "parameters": {
                "speed": DEFAULT_SPEED,
                "emotion": DEFAULT_EMOTION,
                "format": DEFAULT_FORMAT
            },
            "total_syntheses": 0,
            "successful_syntheses": 0
        },
        "syntheses": []
    }
    
    total_texts = len(control_texts)
    successful = 0
    
    # Synthesize each text
    print(f"\n🎙️  Starting synthesis (texts: {total_texts}, voices: {len(PILOT_VOICES)})...")
    
    for idx, text_entry in enumerate(control_texts, 1):
        text_id = text_entry.get("id", f"text_{idx}")
        text_content = text_entry.get("text", "")
        text_language = text_entry.get("language", "unknown")
        
        print(f"\n[{idx}/{total_texts}] {text_id} ({text_language})")
        print(f"    Text: {text_content[:60]}...")
        
        # Try each voice
        for voice in PILOT_VOICES:
            # Add delay to respect rate limits (10/minute = 6 second delay)
            time.sleep(7)
            result = synthesize_text(text_content, voice)
            
            if result:
                # Save audio file
                audio_hash = file_hash(result)
                filename = f"{text_id}_{voice}_{audio_hash[:8]}.{DEFAULT_FORMAT}"
                filepath = BASELINE_DIR / filename
                
                with open(filepath, 'wb') as f:
                    f.write(result)
                
                # Record in manifest
                synthesis_record = {
                    "text_id": text_id,
                    "text_language": text_language,
                    "voice": voice,
                    "speed": DEFAULT_SPEED,
                    "emotion": DEFAULT_EMOTION,
                    "format": DEFAULT_FORMAT,
                    "file": filename,
                    "file_size_bytes": len(result),
                    "file_hash": audio_hash,
                    "timestamp": datetime.now().isoformat(),
                    "status": "success"
                }
                manifest["syntheses"].append(synthesis_record)
                successful += 1
                
                print(f"    ✅ {voice}: {len(result)} bytes → {filename}")
            else:
                print(f"    ⚠️  {voice}: synthesis failed")
    
    # Update manifest stats
    manifest["metadata"]["total_syntheses"] = len(control_texts) * len(PILOT_VOICES)
    manifest["metadata"]["successful_syntheses"] = successful
    
    # Save manifest
    with open(BASELINE_MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    
    print(f"\n" + "=" * 70)
    print(f"📊 Baseline Capture Complete")
    print(f"   Total texts: {total_texts}")
    print(f"   Voices tested: {len(PILOT_VOICES)}")
    print(f"   Successful syntheses: {successful}/{manifest['metadata']['total_syntheses']}")
    print(f"   Files saved to: {BASELINE_DIR}")
    print(f"   Manifest: {BASELINE_MANIFEST}")
    print("=" * 70)
    
    return successful > 0


if __name__ == "__main__":
    # Check if BASELINE_DIR exists, create if needed
    BASELINE_DIR.mkdir(parents=True, exist_ok=True)
    
    success = run_baseline_capture()
    sys.exit(0 if success else 1)
