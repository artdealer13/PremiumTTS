#!/usr/bin/env python3
"""Setup script for MAgNOlia TTS macOS application via py2app."""

import os
import sys
import shutil
import subprocess
from pathlib import Path

# Add requirements for py2app
PY2APP_REQUIREMENTS = [
    "py2app>=0.28.6",
    "altgraph>=0.17.3",
    "modulegraph>=0.19.3",
    "macholib>=1.16.2",
]


class MacOSAppBuilder:
    def __init__(self):
        self.app_name = "MAgNOlia TTS"
        self.bundle_id = "com.magnolia.tts"
        self.version = "2.0.0"
        # scripts/setup_macos.py -> project root is one level up
        self.base_dir = Path(__file__).resolve().parent.parent
        self.build_dir = self.base_dir / "build"
        self.dist_dir = self.base_dir / "dist"

    def check_python_version(self):
        """Check if Python version is compatible"""
        if sys.version_info < (3.8):
            print("Error: Python 3.8 or higher is required")
            sys.exit(1)
        print(f"✓ Python {sys.version} detected")

    def install_dependencies(self):
        """Install required dependencies"""
        print("Installing dependencies...")

        # Install py2app requirements
        for package in PY2APP_REQUIREMENTS:
            try:
                subprocess.run(
                    [sys.executable, "-m", "pip", "install", package],
                    check=True,
                    capture_output=True,
                )
                print(f"✓ Installed {package}")
            except subprocess.CalledProcessError as e:
                print(f"✗ Failed to install {package}: {e}")
                return False

        # Install app requirements
        requirements_file = self.base_dir / "config" / "requirements.txt"
        if requirements_file.exists():
            try:
                subprocess.run(
                    [sys.executable, "-m", "pip", "install", "-r", str(requirements_file)],
                    check=True,
                )
                print("✓ Installed application requirements")
            except subprocess.CalledProcessError as e:
                print(f"✗ Failed to install requirements: {e}")
                return False

        return True

    def create_launcher_script(self):
        """Create the main launcher script"""
        launcher_content = '''#!/usr/bin/env python3
"""
    MAgNOlia TTS Launcher
This script starts the TTS service and opens the web interface
"""

import os
import sys
import time
import webbrowser
import threading
import subprocess
from pathlib import Path

def find_resource_path():
    """Find the path to resources"""
    if getattr(sys, 'frozen', False):
        # py2app provides RESOURCEPATH; keep _MEIPASS fallback for compatibility
        return Path(getattr(sys, '_MEIPASS', os.environ.get('RESOURCEPATH', Path(__file__).parent)))
    else:
        # Running in normal Python environment
        return Path(__file__).parent

def start_server():
    """Start the TTS server"""
    resource_path = find_resource_path()
    app_path = resource_path / "app" / "tts_service.py"
    
    # Set environment variables
    os.environ["PYTHONPATH"] = str(resource_path)
    
    try:
        # Import and run the service
        sys.path.insert(0, str(resource_path))
        from app.tts_service import service
        
        print("Starting MAgNOlia TTS...")
        service.run(host="127.0.0.1", port=8084, reload=False)
        
    except ImportError as e:
        print(f"Error importing service: {e}")
        # Fallback to subprocess
        subprocess.run([sys.executable, str(app_path)])

def open_browser():
    """Open web browser after a delay"""
    time.sleep(3)  # Wait for server to start
    webbrowser.open("http://127.0.0.1:8084")

def main():
    """Main launcher function"""
    print("MAgNOlia TTS v2.0.0")
    print("Starting application...")
    
    # Start browser in a separate thread
    browser_thread = threading.Thread(target=open_browser)
    browser_thread.daemon = True
    browser_thread.start()
    
    # Start the server (this will block)
    start_server()

if __name__ == "__main__":
    main()
'''

        launcher_path = self.base_dir / "launcher.py"
        with open(launcher_path, "w") as f:
            f.write(launcher_content)

        print(f"✓ Created launcher script: {launcher_path}")
        return launcher_path

    def create_setup_py(self):
        """Create py2app setup.py"""
        icon_path = self.base_dir / "AppIcon.icns"
        iconfile_value = str(icon_path) if icon_path.exists() else None

        setup_content = f"""
from setuptools import setup
import py2app
from pathlib import Path

APP = ['launcher.py']
DATA_FILES = [
    ('app', ['app/tts_service.py']),
    ('templates', ['templates/premium_index.html']),
    ('static/css', []),
    ('static/js', ['static/js/premium-app.js']),
    ('static/assets', []),
    ('config', ['config/requirements.txt']),
]

OPTIONS = {{
    'argv_emulation': False,
    'plist': {{
        'CFBundleName': '{self.app_name}',
        'CFBundleDisplayName': '{self.app_name}',
        'CFBundleIdentifier': '{self.bundle_id}',
        'CFBundleVersion': '{self.version}',
        'CFBundleShortVersionString': '{self.version}',
        'CFBundleInfoDictionaryVersion': '6.0',
        'LSUIElement': False,
        'NSHighResolutionCapable': True,
        'CFBundleDocumentTypes': [
            {{
                'CFBundleTypeName': 'Text Document',
                'CFBundleTypeExtensions': ['txt'],
                'CFBundleTypeRole': 'Editor'
            }}
        ]
    }},
    'packages': ['fastapi', 'uvicorn', 'httpx', 'jwt', 'pydub', 'cryptography'],
        'includes': ['app.tts_service'],
    'excludes': ['tkinter', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6'],
    'iconfile': {repr(iconfile_value)},
    'resources': [],
    'frameworks': [],
    'semi_standalone': False,
    'site_packages': True,
}}

setup(
    app=APP,
    data_files=DATA_FILES,
    options={{'py2app': OPTIONS}},
    setup_requires=['py2app'],
    install_requires=[
        'fastapi>=0.104.1',
        'uvicorn[standard]>=0.24.0',
        'httpx>=0.28.1',
        'PyJWT>=2.10.1',
        'cryptography>=42.0.0',
        'pydub>=0.25.1',
    ]
)
"""

        setup_path = self.base_dir / "setup.py"
        with open(setup_path, "w") as f:
            f.write(setup_content)

        print(f"✓ Created setup.py: {setup_path}")
        return setup_path

    def clean_build(self):
        """Clean previous build artifacts"""
        print("Cleaning previous builds...")

        for directory in [self.build_dir, self.dist_dir]:
            if directory.exists():
                shutil.rmtree(directory)
                print(f"✓ Removed {directory}")

    def build_app(self):
        """Build the macOS application"""
        print("Building macOS application...")

        try:
            # Run py2app
            result = subprocess.run(
                [sys.executable, "setup.py", "py2app", "--alias"],
                cwd=self.base_dir,
                capture_output=True,
                text=True,
            )

            if result.returncode == 0:
                print("✓ Application built successfully!")
                app_path = self.dist_dir / f"{self.app_name}.app"
                if app_path.exists():
                    print(f"✓ Application created at: {app_path}")
                    return app_path
            else:
                print(f"✗ Build failed: {result.stderr}")
                return None

        except Exception as e:
            print(f"✗ Build error: {e}")
            return None

    def create_dmg(self, app_path):
        """Create a DMG installer (optional)"""
        print("Creating DMG installer...")

        dmg_name = f"{self.app_name.replace(' ', '')}-{self.version}.dmg"
        dmg_path = self.dist_dir / dmg_name

        try:
            # Remove existing DMG
            if dmg_path.exists():
                dmg_path.unlink()

            # Create DMG
            subprocess.run(
                [
                    "hdiutil",
                    "create",
                    "-volname",
                    self.app_name,
                    "-srcfolder",
                    str(app_path),
                    "-ov",
                    "-format",
                    "UDZO",
                    str(dmg_path),
                ],
                check=True,
            )

            print(f"✓ DMG created: {dmg_path}")
            return dmg_path

        except subprocess.CalledProcessError as e:
            print(f"✗ DMG creation failed: {e}")
            return None

    def build(self):
        """Main build process"""
        print(f"Building {self.app_name} v{self.version}")
        print("=" * 50)

        # Check Python version
        self.check_python_version()

        # Install dependencies
        if not self.install_dependencies():
            print("✗ Failed to install dependencies")
            return False

        # Create necessary files
        launcher_path = self.create_launcher_script()
        setup_path = self.create_setup_py()

        # Clean and build
        self.clean_build()
        app_path = self.build_app()

        if app_path:
            print(f"\\n✅ Build completed successfully!")
            print(f"📱 Application: {app_path}")

            # Optionally create DMG
            create_dmg = input("\\nCreate DMG installer? (y/N): ").lower().strip()
            if create_dmg == "y":
                dmg_path = self.create_dmg(app_path)
                if dmg_path:
                    print(f"💿 DMG installer: {dmg_path}")

            print(f"\\n🚀 To run the app, double-click: {app_path}")
            return True
        else:
            print("\\n✗ Build failed")
            return False


def main():
    """Main function"""
    builder = MacOSAppBuilder()

    if len(sys.argv) > 1 and sys.argv[1] == "--clean":
        builder.clean_build()
        print("Build artifacts cleaned.")
        return

    success = builder.build()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
