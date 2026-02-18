#!/usr/bin/env python3
"""
🎯 MAgNOlia TTS Management CLI
Swiss Army Knife for all project operations
"""

import sys
import subprocess
from pathlib import Path


# ANSI colors
class C:
    CY = "\033[96m"
    GR = "\033[92m"
    YE = "\033[93m"
    RD = "\033[91m"
    BL = "\033[94m"
    BO = "\033[1m"
    E = "\033[0m"


def header(t, c=C.CY):
    print(f"\n{c}{C.BO}{'='*60}\n{t:^60}\n{'='*60}{C.E}\n")


def ok(t):
    print(f"{C.GR}✅ {t}{C.E}")


def err(t):
    print(f"{C.RD}❌ {t}{C.E}")


def info(t):
    print(f"{C.CY}ℹ️  {t}{C.E}")


def warn(t):
    print(f"{C.YE}⚠️  {t}{C.E}")


ROOT = Path(__file__).parent
APP = ROOT / "app"
TESTS = ROOT / "tests"


def dev():
    header("MAgNOlia TTS Development Server")
    info("http://127.0.0.1:8084")
    subprocess.run("source yandex_api_env.sh 2>/dev/null; python run_app.py", shell=True)


def test(args=[]):
    header("Test Suite", C.GR)
    cmd = [sys.executable, "-m", "pytest", "tests/", "-q"]
    if "--coverage" in args or "-c" in args:
        cmd.extend(["--cov=app", "--cov-report=term-missing"])
        info("Coverage enabled")
    if "--verbose" in args or "-v" in args:
        cmd[-1] = "-v"
    r = subprocess.run(cmd)
    (ok if r.returncode == 0 else err)("Tests " + ("passed!" if r.returncode == 0 else "failed"))
    sys.exit(r.returncode)


def smoke():
    header("Smoke Test", C.YE)
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/test_constants.py",
            "tests/test_exceptions.py",
            "tests/test_voice_manager.py",
            "-q",
        ]
    )
    (ok if r.returncode == 0 else err)(
        "Smoke test " + ("passed!" if r.returncode == 0 else "failed")
    )


def demo(name=None):
    demos = {
        "lang-detect": "demos/demo_language_detector.py",
        "synthesis": "demos/test_synthesis.py",
        "mixed": "demos/mixed_audio_test.py",
        "voice-params": "demos/audio_test_suite.py",
        "ux": "demos/demo_improvements.py",
        "langdetect": "demos/test_langdetect_upgrade.py",
    }
    header("Demo Showcase")
    if not name or name == "all":
        info("Available: " + ", ".join(demos.keys()))
        if name == "all":
            [subprocess.run([sys.executable, f]) for n, f in demos.items() if (ROOT / f).exists()]
    elif name in demos and (ROOT / demos[name]).exists():
        info(f"Running {name}...")
        subprocess.run([sys.executable, demos[name]])
    else:
        err(f"Unknown demo: {name}")


def git_save(msg=None):
    if not msg:
        err("Message required")
        info('Usage: python manage.py git-save "msg"')
        sys.exit(1)
    header("Git Operations", C.BL)
    info("Adding...")
    subprocess.run(["git", "add", "."])
    info(f"Committing: {msg}")
    r = subprocess.run(["git", "commit", "-m", msg])
    if r.returncode != 0:
        warn("Nothing to commit")
        return
    info("Pushing...")
    subprocess.run(["git", "push"])
    ok("Pushed!")


def git_status():
    header("Git Status", C.BL)
    subprocess.run(["git", "status", "--short"])


def check():
    header("Quality Checks", C.YE)
    passed = True
    info("1️⃣ Python syntax...")
    for f in APP.glob("*.py"):
        if (
            subprocess.run(
                [sys.executable, "-m", "py_compile", str(f)], capture_output=True
            ).returncode
            != 0
        ):
            err(f"Syntax: {f.name}")
            passed = False
    if passed:
        ok("Syntax valid")
    info("2️⃣ Imports...")
    if (
        subprocess.run(
            [sys.executable, "-c", "from app import tts_service, synthesis, yandex_client"],
            capture_output=True,
        ).returncode
        == 0
    ):
        ok("Imports OK")
    else:
        err("Import errors")
        passed = False
    info("3️⃣ Quick tests...")
    if (
        subprocess.run(
            [sys.executable, "-m", "pytest", "tests/test_constants.py", "-q"], capture_output=True
        ).returncode
        == 0
    ):
        ok("Tests passed")
    else:
        err("Tests failed")
        passed = False
    print()
    (ok if passed else err)("All checks " + ("passed!" if passed else "failed"))
    sys.exit(0 if passed else 1)


def info_cmd():
    header("Project Info")
    py = len(list(APP.glob("*.py")))
    t = len(list(TESTS.glob("test_*.py")))
    lines = sum(len(open(f).readlines()) for f in APP.glob("*.py"))
    print(
        f"{C.CY}Version:{C.E}          2.0.0\n{C.CY}Core Modules:{C.E}     {py}\n{C.CY}Test Files:{C.E}       {t}\n{C.CY}Lines of Code:{C.E}    ~{lines:,}\n{C.CY}Framework:{C.E}        FastAPI 0.115.6\n{C.CY}Lang Detection:{C.E}   langdetect (Google)"
    )
    print(f"\n{C.BO}{C.CY}✨ Features:{C.E}")
    [
        print(f"  {f}")
        for f in [
            "🎤 Premium TTS (Yandex)",
            "🌍 Mixed language (RU/EN)",
            "🎨 Dark/Light theme",
            "⌨️  Keyboard shortcuts",
            "♿ ARIA accessibility",
            "🎭 Voice preview",
            "📊 Privacy analytics",
        ]
    ]


def clean(mode=None):
    header("Cleaning", C.YE)
    info("Cache...")
    subprocess.run("find . -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null", shell=True)
    subprocess.run("find . -type d -name '.pytest_cache' -exec rm -rf {} + 2>/dev/null", shell=True)
    ok("Cache cleaned")
    if mode == "--all":
        info("Logs...")
        [f.unlink() for f in (ROOT / "logs").glob("*.log") if (ROOT / "logs").exists()]
        ok("Logs cleaned")
        info("Audio...")
        [
            f.unlink()
            for f in (ROOT / "audio_files").glob("*.mp3")
            if (ROOT / "audio_files").exists()
        ]
        ok("Audio cleaned")
    print()
    ok("Cleanup complete!")


def help_cmd():
    print(f"\n{C.BO}{C.CY}🎯 MAgNOlia TTS Management CLI{C.E}\n\n{C.BO}Commands:{C.E}\n")
    cmds = [
        ("dev", "🚀 Start dev server"),
        ("test", "✅ Run tests (--coverage, --verbose)"),
        ("smoke", "💨 Quick smoke test"),
        ("demo [name]", "🎭 Run demos (lang-detect, synthesis, mixed, ux, all)"),
        ('git-save "msg"', "💾 Git add+commit+push"),
        ("git-status", "📊 Git status"),
        ("check", "🔍 Quality checks"),
        ("info", "📊 Project info"),
        ("clean [--all]", "🧹 Clean files"),
        ("help", "❓ Show help"),
    ]
    for cmd, desc in cmds:
        print(f"  {C.CY}{cmd:20}{C.E} {desc}")
    print(
        f'\n{C.BO}Usage:{C.E} python manage.py <command> [args]\n\n{C.BO}Examples:{C.E}\n  python manage.py dev\n  python manage.py test --coverage\n  python manage.py demo lang-detect\n  python manage.py git-save "Added feature"\n'
    )


def main():
    if len(sys.argv) < 2:
        help_cmd()
        return
    cmd, args = sys.argv[1], sys.argv[2:]
    cmds = {
        "dev": dev,
        "start": dev,
        "test": lambda: test(args),
        "smoke": smoke,
        "demo": lambda: demo(args[0] if args else None),
        "git-save": lambda: git_save(" ".join(args) if args else None),
        "git-status": git_status,
        "check": check,
        "info": info_cmd,
        "clean": lambda: clean(args[0] if args else None),
        "help": help_cmd,
        "--help": help_cmd,
        "-h": help_cmd,
    }
    try:
        cmds[cmd]() if cmd in cmds else (
            err(f"Unknown: {cmd}"),
            info("Run: python manage.py help"),
            sys.exit(1),
        )
    except KeyboardInterrupt:
        print(f"\n{C.YE}Interrupted{C.E}")
    except Exception as e:
        err(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
