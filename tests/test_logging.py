"""Tests for file logging functionality"""
import unittest
import sys
import os
import tempfile
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

class TestLogging(unittest.TestCase):
    """Test logging configuration"""
    
    def setUp(self):
        """Setup test environment"""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.log_file = self.temp_dir / "test.log"
    
    def tearDown(self):
        """Cleanup"""
        import shutil
        # Remove all log files (including rotated ones)
        for log_file in self.temp_dir.glob("*.log*"):
            if log_file.exists():
                log_file.unlink()
        # Remove directory
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test_file_logging_setup(self):
        """Test that file logging can be configured"""
        # Create file handler
        file_handler = logging.FileHandler(str(self.log_file))
        file_handler.setLevel(logging.ERROR)
        file_handler.setFormatter(
            logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        )
        
        # Create logger
        logger = logging.getLogger('test_logger')
        logger.setLevel(logging.ERROR)
        logger.addHandler(file_handler)
        
        # Log error
        logger.error("Test error message")
        
        # Check that log file was created
        self.assertTrue(self.log_file.exists())
        
        # Check that message was written
        with open(self.log_file, 'r') as f:
            content = f.read()
            self.assertIn("Test error message", content)
    
    def test_logging_format(self):
        """Test that logging format includes necessary information"""
        file_handler = logging.FileHandler(str(self.log_file))
        file_handler.setFormatter(
            logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        )
        
        logger = logging.getLogger('test')
        logger.addHandler(file_handler)
        logger.error("Error with details")
        
        with open(self.log_file, 'r') as f:
            content = f.read()
            # Should contain timestamp, logger name, level, and message
            self.assertIn("test", content)
            self.assertIn("ERROR", content)
            self.assertIn("Error with details", content)
    
    def test_log_rotation(self):
        """Test that log rotation can be configured"""
        from logging.handlers import RotatingFileHandler
        
        # Create rotating file handler
        handler = RotatingFileHandler(
            str(self.log_file),
            maxBytes=1024,  # 1KB max
            backupCount=3
        )
        
        logger = logging.getLogger('rotating_test')
        logger.addHandler(handler)
        
        # Write enough to trigger rotation
        for i in range(100):
            logger.error(f"Test message {i}")
        
        # Check that log file exists
        self.assertTrue(self.log_file.exists())

if __name__ == '__main__':
    unittest.main()
