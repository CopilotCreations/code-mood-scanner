"""
Tests for the scanner module.
"""

import ast
import tempfile
import os
import gc
from pathlib import Path
from unittest import TestCase

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.scanner import Scanner, FunctionInfo, ModuleInfo, ClassInfo


def create_temp_file(content: str) -> Path:
    """Create a temporary file that's Windows-compatible.

    Args:
        content: The text content to write to the temporary file.

    Returns:
        Path object pointing to the created temporary file.
    """
    fd, path = tempfile.mkstemp(suffix='.py')
    os.close(fd)  # Close immediately to avoid Windows lock
    Path(path).write_text(content, encoding='utf-8')
    return Path(path)


def cleanup_temp_file(path: Path):
    """Safely clean up temp file on Windows.

    Forces garbage collection to release file handles before attempting
    to delete the file. Silently ignores PermissionError on Windows.

    Args:
        path: Path object pointing to the temporary file to delete.
    """
    gc.collect()  # Force garbage collection to release file handles
    try:
        if path.exists():
            path.unlink()
    except PermissionError:
        pass  # Best effort on Windows


class TestScanner(TestCase):
    """Tests for the Scanner class."""
    
    def test_init_with_valid_path(self):
        """Test scanner initialization with valid path.

        Verifies that the Scanner correctly stores the provided path
        when initialized with an existing directory.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            scanner = Scanner(tmpdir)
            self.assertEqual(scanner.path, Path(tmpdir))
    
    def test_init_with_invalid_path(self):
        """Test scanner initialization with non-existent path.

        Verifies that Scanner raises FileNotFoundError when initialized
        with a path that does not exist.
        """
        with self.assertRaises(FileNotFoundError) as context:
            Scanner("/nonexistent/path/that/does/not/exist")
        self.assertIn("does not exist", str(context.exception))
    
    def test_discover_files_empty_directory(self):
        """Test file discovery in empty directory.

        Verifies that discover_files returns an empty list when
        scanning a directory with no Python files.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            scanner = Scanner(tmpdir)
            files = list(scanner.discover_files())
            self.assertEqual(files, [])
    
    def test_discover_files_with_python_files(self):
        """Test file discovery with Python files.

        Verifies that discover_files finds only .py files and ignores
        other file types in the directory.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create test Python files
            Path(tmpdir, "test1.py").write_text("# test1")
            Path(tmpdir, "test2.py").write_text("# test2")
            Path(tmpdir, "readme.txt").write_text("not python")
            
            scanner = Scanner(tmpdir)
            files = list(scanner.discover_files())
            
            self.assertEqual(len(files), 2)
            self.assertTrue(all(f.suffix == '.py' for f in files))
    
    def test_discover_files_ignores_pycache(self):
        """Test that __pycache__ directories are ignored.

        Verifies that discover_files excludes Python files located
        within __pycache__ directories.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create files in __pycache__
            pycache = Path(tmpdir, "__pycache__")
            pycache.mkdir()
            Path(pycache, "cached.py").write_text("# cached")
            
            # Create normal file
            Path(tmpdir, "main.py").write_text("# main")
            
            scanner = Scanner(tmpdir)
            files = list(scanner.discover_files())
            
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0].name, "main.py")
    
    def test_discover_files_ignores_venv(self):
        """Test that venv directories are ignored.

        Verifies that discover_files excludes Python files located
        within virtual environment directories.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            venv = Path(tmpdir, "venv")
            venv.mkdir()
            Path(venv, "activate.py").write_text("# venv file")
            
            Path(tmpdir, "app.py").write_text("# app")
            
            scanner = Scanner(tmpdir)
            files = list(scanner.discover_files())
            
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0].name, "app.py")
    
    def test_discover_single_file(self):
        """Test scanning a single Python file.

        Verifies that Scanner can be initialized with a single file path
        instead of a directory, and discover_files returns that file.
        """
        path = create_temp_file("# single file")
        try:
            scanner = Scanner(str(path))
            files = list(scanner.discover_files())
            
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0], path)
        finally:
            cleanup_temp_file(path)
    
    def test_parse_file_simple_function(self):
        """Test parsing a file with a simple function.

        Verifies that parse_file correctly extracts function name,
        docstring, and public visibility from a simple function definition.
        """
        path = create_temp_file('''
def hello(name):
    """Say hello to someone."""
    return f"Hello, {name}!"
''')
        try:
            scanner = Scanner(str(path))
            module = scanner.parse_file(path)
            
            self.assertIsNotNone(module)
            self.assertEqual(len(module.functions), 1)
            self.assertEqual(module.functions[0].name, "hello")
            self.assertEqual(module.functions[0].docstring, "Say hello to someone.")
            self.assertTrue(module.functions[0].is_public)
        finally:
            cleanup_temp_file(path)
    
    def test_parse_file_with_class(self):
        """Test parsing a file with a class and methods.

        Verifies that parse_file correctly extracts class information
        including class name, docstring, and method definitions.
        """
        path = create_temp_file('''
class Calculator:
    """A simple calculator."""
    
    def add(self, a, b):
        """Add two numbers."""
        return a + b
    
    def _internal(self):
        pass
''')
        try:
            scanner = Scanner(str(path))
            module = scanner.parse_file(path)
            
            self.assertIsNotNone(module)
            self.assertEqual(len(module.classes), 1)
            self.assertEqual(module.classes[0].name, "Calculator")
            self.assertEqual(len(module.classes[0].methods), 2)
        finally:
            cleanup_temp_file(path)
    
    def test_parse_file_with_raises(self):
        """Test parsing a function that raises exceptions.

        Verifies that parse_file correctly identifies and records
        all exception types raised within a function.
        """
        path = create_temp_file('''
def validate(x):
    if x < 0:
        raise ValueError("x must be non-negative")
    if x > 100:
        raise Exception("too big")
''')
        try:
            scanner = Scanner(str(path))
            module = scanner.parse_file(path)
            
            func = module.functions[0]
            self.assertIn("ValueError", func.raises)
            self.assertIn("Exception", func.raises)
        finally:
            cleanup_temp_file(path)
    
    def test_parse_file_with_asserts(self):
        """Test parsing a function with assert statements.

        Verifies that parse_file correctly counts the number of
        assert statements within a function.
        """
        path = create_temp_file('''
def risky(x):
    assert x is not None
    assert x > 0
    return x * 2
''')
        try:
            scanner = Scanner(str(path))
            module = scanner.parse_file(path)
            
            func = module.functions[0]
            self.assertEqual(func.asserts, 2)
        finally:
            cleanup_temp_file(path)
    
    def test_parse_file_with_syntax_error(self):
        """Test parsing a file with syntax errors returns None.

        Verifies that parse_file gracefully handles files with syntax
        errors by returning None instead of raising an exception.
        """
        path = create_temp_file("def broken(\n  no closing paren")
        try:
            scanner = Scanner(str(path))
            module = scanner.parse_file(path)
            
            self.assertIsNone(module)
        finally:
            cleanup_temp_file(path)
    
    def test_parse_file_private_function(self):
        """Test that private functions are identified.

        Verifies that parse_file correctly identifies functions as private
        when their names start with underscores, and public otherwise.
        """
        path = create_temp_file('''
def _private_func():
    pass

def __dunder_private():
    pass

def public_func():
    pass
''')
        try:
            scanner = Scanner(str(path))
            module = scanner.parse_file(path)
            
            names = {f.name: f.is_public for f in module.functions}
            self.assertFalse(names["_private_func"])
            self.assertFalse(names["__dunder_private"])
            self.assertTrue(names["public_func"])
        finally:
            cleanup_temp_file(path)
    
    def test_parse_file_with_validation(self):
        """Test detection of validation patterns.

        Verifies that parse_file detects functions that contain
        input validation logic such as isinstance checks.
        """
        path = create_temp_file('''
def validated(x):
    if not isinstance(x, int):
        raise TypeError("x must be int")
    return x
''')
        try:
            scanner = Scanner(str(path))
            module = scanner.parse_file(path)
            
            func = module.functions[0]
            self.assertTrue(func.has_validation)
        finally:
            cleanup_temp_file(path)
    
    def test_parse_file_with_magic_constants(self):
        """Test detection of magic constants.

        Verifies that parse_file identifies magic numbers and constants
        that are assigned to variables within functions.
        """
        path = create_temp_file('''
def magic():
    timeout = 42
    threshold = 3.14159
    return timeout * threshold
''')
        try:
            scanner = Scanner(str(path))
            module = scanner.parse_file(path)
            
            func = module.functions[0]
            magic_values = [v for _, v in func.magic_constants]
            self.assertIn(42, magic_values)
            self.assertIn(3.14159, magic_values)
        finally:
            cleanup_temp_file(path)
    
    def test_scan_yields_modules(self):
        """Test that scan() yields ModuleInfo objects.

        Verifies that the scan method yields ModuleInfo instances
        for each Python file found in the target directory.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            Path(tmpdir, "mod1.py").write_text("def func1(): pass")
            Path(tmpdir, "mod2.py").write_text("def func2(): pass")
            
            scanner = Scanner(tmpdir)
            modules = list(scanner.scan())
            
            self.assertEqual(len(modules), 2)
            self.assertTrue(all(isinstance(m, ModuleInfo) for m in modules))
    
    def test_parse_file_with_global_refs(self):
        """Test detection of global references.

        Verifies that parse_file correctly identifies and records
        global variable references within functions.
        """
        path = create_temp_file('''
CONFIG = {"key": "value"}

def uses_global():
    global CONFIG
    return CONFIG
''')
        try:
            scanner = Scanner(str(path))
            module = scanner.parse_file(path)
            
            func = module.functions[0]
            self.assertIn("CONFIG", func.global_refs)
        finally:
            cleanup_temp_file(path)
    
    def test_parse_file_return_count(self):
        """Test counting return statements.

        Verifies that parse_file correctly counts all return
        statements within a function, including early returns.
        """
        path = create_temp_file('''
def multi_return(x):
    if x < 0:
        return -1
    if x == 0:
        return 0
    if x > 100:
        return 100
    return x
''')
        try:
            scanner = Scanner(str(path))
            module = scanner.parse_file(path)
            
            func = module.functions[0]
            self.assertEqual(func.return_count, 4)
        finally:
            cleanup_temp_file(path)


class TestFunctionInfo(TestCase):
    """Tests for FunctionInfo dataclass."""
    
    def test_function_info_defaults(self):
        """Test FunctionInfo default values.

        Verifies that FunctionInfo dataclass fields have correct
        default values when not explicitly provided.
        """
        node = ast.parse("def test(): pass").body[0]
        info = FunctionInfo(
            name="test",
            filepath="/test.py",
            lineno=1,
            end_lineno=1,
            docstring=None,
            is_public=True,
            ast_node=node
        )
        
        self.assertEqual(info.raises, [])
        self.assertEqual(info.asserts, 0)
        self.assertEqual(info.return_count, 0)
        self.assertFalse(info.has_validation)


if __name__ == "__main__":
    import unittest
    unittest.main()
