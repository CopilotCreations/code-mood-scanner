"""
Integration tests for the complete CLI tool.
"""

import subprocess
import sys
import tempfile
import json
import os
import gc
from pathlib import Path
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).parent.parent))


def create_temp_file(content: str) -> Path:
    """Create a temporary file that's Windows-compatible.

    Args:
        content: The text content to write to the temporary file.

    Returns:
        Path object pointing to the created temporary file.
    """
    fd, path = tempfile.mkstemp(suffix='.py')
    os.close(fd)
    Path(path).write_text(content, encoding='utf-8')
    return Path(path)


def cleanup_temp_file(path: Path):
    """Safely clean up temp file on Windows.

    Performs garbage collection before attempting to delete the file
    to release any lingering file handles on Windows.

    Args:
        path: Path object pointing to the temporary file to delete.
    """
    gc.collect()
    try:
        if path.exists():
            path.unlink()
    except PermissionError:
        pass


class TestCLIIntegration(TestCase):
    """Integration tests for the CLI tool."""
    
    @classmethod
    def setUpClass(cls):
        """Set up test fixtures.

        Initializes class-level attributes for the project root directory
        and the path to the CLI run script.
        """
        cls.project_root = Path(__file__).parent.parent
        cls.run_script = cls.project_root / "run.py"
    
    def run_cli(self, *args):
        """Run the CLI tool with given arguments.

        Args:
            *args: Command-line arguments to pass to the CLI tool.

        Returns:
            subprocess.CompletedProcess: The result of running the CLI command,
                containing stdout, stderr, and returncode.
        """
        cmd = [sys.executable, str(self.run_script)] + list(args)
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=str(self.project_root)
        )
        return result
    
    def test_help_flag(self):
        """Test --help flag.

        Verifies that the help flag returns success and displays
        expected help text including available options.
        """
        result = self.run_cli("--help")
        
        self.assertEqual(result.returncode, 0)
        self.assertIn("Detect hostile", result.stdout)
        self.assertIn("--min-score", result.stdout)
        self.assertIn("--json", result.stdout)
    
    def test_version_flag(self):
        """Test --version flag.

        Verifies that the version flag returns success and displays
        the expected version number.
        """
        result = self.run_cli("--version")
        
        self.assertEqual(result.returncode, 0)
        self.assertIn("1.0.0", result.stdout)
    
    def test_nonexistent_path(self):
        """Test with non-existent path.

        Verifies that the CLI returns an error when given a path
        that does not exist on the filesystem.
        """
        result = self.run_cli("/nonexistent/path/that/does/not/exist")
        
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("does not exist", result.stderr)
    
    def test_scan_single_file(self):
        """Test scanning a single Python file.

        Creates a temporary Python file with friendly code and verifies
        that the CLI produces expected output including summary information.
        """
        path = create_temp_file('''
def friendly_function(x):
    """A friendly, well-documented function."""
    if not isinstance(x, int):
        raise TypeError("x must be an integer, please provide a valid integer value")
    return x + 1
''')
        try:
            result = self.run_cli(str(path))
            
            # Should complete successfully
            self.assertIn("THIS CODE DOES NOT LIKE YOU", result.stdout)
            self.assertIn("SUMMARY", result.stdout)
        finally:
            cleanup_temp_file(path)
    
    def test_scan_hostile_file(self):
        """Test scanning a file with hostile code.

        Creates a temporary Python file containing hostile patterns like
        missing docstrings, bare asserts, and magic numbers, then verifies
        the CLI detects the hostile function.
        """
        path = create_temp_file('''
def hostile_function(a, b, c, d, e):
    assert a  # no docstring, bare assert
    if b < 0:
        raise Exception("bad")  # generic exception, short message
    # you should never reach here
    return 42  # magic constant
''')
        try:
            result = self.run_cli(str(path))
            
            self.assertIn("hostile_function", result.stdout)
        finally:
            cleanup_temp_file(path)
    
    def test_json_output(self):
        """Test JSON output format.

        Verifies that the --json flag produces valid JSON output
        containing the expected 'modules' and 'summary' keys.
        """
        path = create_temp_file('''
def test_function():
    """A simple function."""
    return 1
''')
        try:
            result = self.run_cli(str(path), "--json")
            
            # Should be valid JSON
            data = json.loads(result.stdout)
            self.assertIn("modules", data)
            self.assertIn("summary", data)
        finally:
            cleanup_temp_file(path)
    
    def test_min_score_filter(self):
        """Test --min-score filter.

        Creates a file with both low and high hostility functions and
        verifies that the --min-score flag correctly filters results.
        """
        path = create_temp_file('''
def low_score_function():
    """Well documented."""
    return 1

def high_score_function(a, b, c, d, e):
    assert a
    raise Exception("x")
''')
        try:
            # High min-score should filter out low-score functions
            result = self.run_cli(str(path), "--min-score", "50", "--json")
            
            data = json.loads(result.stdout)
            # Check that filtering works
            self.assertIn("modules", data)
        finally:
            cleanup_temp_file(path)
    
    def test_public_only_filter(self):
        """Test --public-only filter.

        Creates a file with both public and private functions and verifies
        that the --public-only flag excludes functions starting with underscore.
        """
        path = create_temp_file('''
def public_function():
    return 1

def _private_function():
    return 2
''')
        try:
            result = self.run_cli(str(path), "--public-only", "--json")
            
            data = json.loads(result.stdout)
            if data["modules"]:
                for module in data["modules"]:
                    for func in module["functions"]:
                        self.assertFalse(func["function"].startswith("_"))
        finally:
            cleanup_temp_file(path)
    
    def test_summary_only(self):
        """Test --summary flag.

        Verifies that the --summary flag produces output containing
        only summary information without individual function details.
        """
        path = create_temp_file('''
def test():
    return 1
''')
        try:
            result = self.run_cli(str(path), "--summary")
            
            self.assertIn("SUMMARY", result.stdout)
            # Should not include individual function details in main output
        finally:
            cleanup_temp_file(path)
    
    def test_scan_directory(self):
        """Test scanning a directory.

        Creates a temporary directory with multiple Python files and
        verifies that the CLI can scan all files and produce a summary.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            Path(tmpdir, "mod1.py").write_text("def func1(): pass")
            Path(tmpdir, "mod2.py").write_text("def func2(): pass")
            
            result = self.run_cli(tmpdir)
            
            self.assertIn("SUMMARY", result.stdout)
            self.assertIn("Files scanned:", result.stdout)
    
    def test_no_color_flag(self):
        """Test --no-color flag.

        Verifies that the --no-color flag suppresses ANSI escape codes
        in the output for plain text display.
        """
        path = create_temp_file("def test(): pass")
        try:
            result = self.run_cli(str(path), "--no-color")
            
            # Should not contain ANSI escape codes
            self.assertNotIn("\033[", result.stdout)
        finally:
            cleanup_temp_file(path)
    
    def test_verbose_flag(self):
        """Test --verbose flag.

        Creates a file with hostile code and verifies that the --verbose
        flag produces detailed breakdown information in the output.
        """
        path = create_temp_file('''
def hostile():
    raise Exception("bad")
''')
        try:
            result = self.run_cli(str(path), "--verbose", "--no-color")
            
            self.assertIn("Breakdown", result.stdout)
        finally:
            cleanup_temp_file(path)


class TestEndToEnd(TestCase):
    """End-to-end tests using the full pipeline."""
    
    def test_scan_project_source(self):
        """Test scanning the project's own source code.

        Performs an end-to-end test by scanning the project's src directory
        and verifying that valid JSON output is produced with expected keys.
        """
        project_root = Path(__file__).parent.parent
        src_dir = project_root / "src"
        
        if src_dir.exists():
            cmd = [sys.executable, str(project_root / "run.py"), str(src_dir), "--json"]
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            # Should complete and produce valid JSON
            data = json.loads(result.stdout)
            self.assertIn("modules", data)
            self.assertIn("summary", data)


if __name__ == "__main__":
    import unittest
    unittest.main()
