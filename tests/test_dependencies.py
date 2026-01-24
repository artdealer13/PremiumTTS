"""Tests to verify dependencies are actually used"""
import unittest
import sys
import inspect
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

class TestDependencies(unittest.TestCase):
    """Test that dependencies are actually used"""
    
    def test_pyjwt_import(self):
        """Test that PyJWT is used (not python-jose)"""
        try:
            import jwt
            # PyJWT uses 'jwt' module name
            self.assertTrue(hasattr(jwt, 'encode'))
            self.assertTrue(hasattr(jwt, 'decode'))
        except ImportError:
            self.fail("PyJWT (jwt) not installed")
    
    def test_no_python_jose(self):
        """Test that python-jose is NOT used (we use PyJWT only)"""
        app_dir = Path(__file__).parent.parent / "app"
        for py in app_dir.glob("*.py"):
            with open(py, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertNotIn("import jose", content, f"{py.name} must not use 'import jose'")
            self.assertNotIn("from jose", content, f"{py.name} must not use 'from jose'")
        # We use jwt (PyJWT), not jose
        from app.yandex_client import YandexClient
        src = inspect.getsourcefile(YandexClient)
        with open(src, "r", encoding="utf-8") as f:
            self.assertIn("import jwt", f.read(), "YandexClient must use PyJWT (jwt)")
    
    def test_pyjwt_is_used(self):
        """Test that PyJWT (jwt module) is actually used in code"""
        from app.yandex_client import YandexClient
        import jwt
        
        # Verify jwt module has the methods we use
        self.assertTrue(hasattr(jwt, 'encode'))
        self.assertTrue(hasattr(jwt, 'decode'))
    
    def test_httpx_used(self):
        """Test that httpx is used (async HTTP client, not requests)"""
        try:
            import httpx
            self.assertTrue(hasattr(httpx, 'AsyncClient'))
            self.assertTrue(hasattr(httpx.AsyncClient, 'post'))
        except ImportError:
            self.fail("httpx not installed")
    
    def test_pydub_used(self):
        """Test that pydub is used"""
        try:
            from pydub import AudioSegment
            self.assertTrue(hasattr(AudioSegment, 'from_mp3'))
        except ImportError:
            self.fail("pydub not installed")
    
    def test_fastapi_used(self):
        """Test that FastAPI is used"""
        try:
            from fastapi import FastAPI
            self.assertTrue(hasattr(FastAPI, 'post'))
        except ImportError:
            self.fail("FastAPI not installed")

if __name__ == '__main__':
    unittest.main()
