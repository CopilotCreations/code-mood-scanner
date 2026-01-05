"""
Scanner module - Parses Python files and extracts AST information.

This module handles file discovery and AST parsing for the hostile code detector.
"""

import ast
import os
import tokenize
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator, List, Optional, Tuple


@dataclass
class FunctionInfo:
    """Information about a parsed function."""
    name: str
    filepath: str
    lineno: int
    end_lineno: int
    docstring: Optional[str]
    is_public: bool
    ast_node: ast.FunctionDef
    raises: List[str] = field(default_factory=list)
    asserts: int = 0
    return_count: int = 0
    has_validation: bool = False
    comments: List[str] = field(default_factory=list)
    magic_constants: List[Tuple[int, any]] = field(default_factory=list)
    global_refs: List[str] = field(default_factory=list)


@dataclass
class ModuleInfo:
    """Information about a parsed module."""
    filepath: str
    functions: List[FunctionInfo]
    classes: List['ClassInfo']
    module_docstring: Optional[str]
    source_lines: List[str]


@dataclass
class ClassInfo:
    """Information about a parsed class."""
    name: str
    filepath: str
    lineno: int
    methods: List[FunctionInfo]
    docstring: Optional[str]
    is_public: bool


class Scanner:
    """
    Scans Python files and extracts AST information for analysis.
    
    This scanner is read-only and will never modify any files.
    """
    
    IGNORED_DIRS = {
        '__pycache__', '.git', '.svn', '.hg', 'node_modules',
        'venv', '.venv', 'env', '.env', '.tox', 'eggs', '*.egg-info',
        'build', 'dist', '.pytest_cache', '.mypy_cache'
    }
    
    def __init__(self, path: str):
        """
        Initialize the scanner with a path to scan.
        
        Args:
            path: Path to a file or directory to scan.
        """
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(
                f"Path '{path}' does not exist. Please provide a valid file or directory path."
            )
    
    def discover_files(self) -> Iterator[Path]:
        """
        Discover all Python files in the given path.
        
        Yields:
            Path objects for each Python file found.
        """
        if self.path.is_file():
            if self.path.suffix == '.py':
                yield self.path
            return
        
        for root, dirs, files in os.walk(self.path):
            # Filter out ignored directories
            dirs[:] = [d for d in dirs if d not in self.IGNORED_DIRS and not d.endswith('.egg-info')]
            
            for file in files:
                if file.endswith('.py'):
                    yield Path(root) / file
    
    def parse_file(self, filepath: Path) -> Optional[ModuleInfo]:
        """
        Parse a Python file and extract module information.
        
        Args:
            filepath: Path to the Python file.
            
        Returns:
            ModuleInfo object or None if parsing fails.
        """
        try:
            source = filepath.read_text(encoding='utf-8')
            source_lines = source.splitlines()
            tree = ast.parse(source, filename=str(filepath))
        except (SyntaxError, UnicodeDecodeError) as e:
            # File has syntax errors or encoding issues - skip it
            return None
        
        comments = self._extract_comments(filepath)
        module_docstring = ast.get_docstring(tree)
        
        functions = []
        classes = []
        
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                # Only process top-level functions (not methods)
                if self._is_top_level(tree, node):
                    func_info = self._extract_function_info(node, filepath, source_lines, comments)
                    functions.append(func_info)
            
            elif isinstance(node, ast.ClassDef):
                class_info = self._extract_class_info(node, filepath, source_lines, comments)
                classes.append(class_info)
        
        return ModuleInfo(
            filepath=str(filepath),
            functions=functions,
            classes=classes,
            module_docstring=module_docstring,
            source_lines=source_lines
        )
    
    def _is_top_level(self, tree: ast.Module, node: ast.AST) -> bool:
        """Check if a node is at the module level (not nested in a class).

        Args:
            tree: The parsed AST module.
            node: The AST node to check.

        Returns:
            True if the node is a direct child of the module, False otherwise.
        """
        for top_node in tree.body:
            if top_node is node:
                return True
        return False
    
    def _extract_comments(self, filepath: Path) -> dict:
        """Extract comments from a file using tokenize.

        Args:
            filepath: Path to the Python file.

        Returns:
            Dictionary mapping line numbers to comment text.
        """
        comments = {}
        try:
            with open(filepath, 'rb') as f:
                tokens = tokenize.tokenize(f.readline)
                for token in tokens:
                    if token.type == tokenize.COMMENT:
                        comments[token.start[0]] = token.string
        except tokenize.TokenizeError:
            pass
        return comments
    
    def _extract_function_info(
        self,
        node: ast.FunctionDef,
        filepath: Path,
        source_lines: List[str],
        comments: dict
    ) -> FunctionInfo:
        """Extract detailed information from a function node.

        Args:
            node: The function definition AST node.
            filepath: Path to the source file.
            source_lines: List of source code lines.
            comments: Dictionary mapping line numbers to comments.

        Returns:
            FunctionInfo object containing extracted function details.
        """
        is_public = not node.name.startswith('_')
        docstring = ast.get_docstring(node)
        
        func_info = FunctionInfo(
            name=node.name,
            filepath=str(filepath),
            lineno=node.lineno,
            end_lineno=getattr(node, 'end_lineno', node.lineno),
            docstring=docstring,
            is_public=is_public,
            ast_node=node
        )
        
        # Analyze function body
        self._analyze_function_body(node, func_info, comments)
        
        return func_info
    
    def _analyze_function_body(
        self,
        node: ast.FunctionDef,
        func_info: FunctionInfo,
        comments: dict
    ) -> None:
        """Analyze a function's body for hostility signals.

        Extracts information about raises, asserts, returns, validation
        patterns, magic constants, global references, and comments.

        Args:
            node: The function definition AST node.
            func_info: FunctionInfo object to populate with analysis results.
            comments: Dictionary mapping line numbers to comments.
        """
        for child in ast.walk(node):
            # Track raises
            if isinstance(child, ast.Raise):
                if child.exc:
                    raise_type = self._get_exception_type(child.exc)
                    func_info.raises.append(raise_type)
                else:
                    func_info.raises.append("bare_raise")
            
            # Track asserts
            elif isinstance(child, ast.Assert):
                func_info.asserts += 1
            
            # Track returns (multiple exit paths)
            elif isinstance(child, ast.Return):
                func_info.return_count += 1
            
            # Track validation patterns (isinstance, type checks at start)
            elif isinstance(child, ast.Call):
                if isinstance(child.func, ast.Name):
                    if child.func.id in ('isinstance', 'hasattr', 'callable'):
                        func_info.has_validation = True
            
            # Track magic constants
            elif isinstance(child, ast.Constant):
                if isinstance(child.value, (int, float)) and child.value not in (0, 1, -1, 2, True, False, None):
                    if hasattr(child, 'lineno'):
                        func_info.magic_constants.append((child.lineno, child.value))
            
            # Track global references
            elif isinstance(child, ast.Global):
                func_info.global_refs.extend(child.names)
            elif isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
                # We'll mark obvious global state patterns
                if child.id.isupper() and len(child.id) > 2:
                    func_info.global_refs.append(child.id)
        
        # Extract comments within function range
        for lineno, comment in comments.items():
            if node.lineno <= lineno <= getattr(node, 'end_lineno', node.lineno + 100):
                func_info.comments.append(comment)
    
    def _get_exception_type(self, exc_node: ast.AST) -> str:
        """Get the exception type from a raise statement.

        Args:
            exc_node: The exception AST node from a raise statement.

        Returns:
            The name of the exception type, or "unknown" if it cannot be determined.
        """
        if isinstance(exc_node, ast.Call):
            if isinstance(exc_node.func, ast.Name):
                return exc_node.func.id
            elif isinstance(exc_node.func, ast.Attribute):
                return exc_node.func.attr
        elif isinstance(exc_node, ast.Name):
            return exc_node.id
        return "unknown"
    
    def _extract_class_info(
        self,
        node: ast.ClassDef,
        filepath: Path,
        source_lines: List[str],
        comments: dict
    ) -> ClassInfo:
        """Extract detailed information from a class node.

        Args:
            node: The class definition AST node.
            filepath: Path to the source file.
            source_lines: List of source code lines.
            comments: Dictionary mapping line numbers to comments.

        Returns:
            ClassInfo object containing extracted class details and methods.
        """
        is_public = not node.name.startswith('_')
        docstring = ast.get_docstring(node)
        
        methods = []
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                method_info = self._extract_function_info(item, filepath, source_lines, comments)
                methods.append(method_info)
        
        return ClassInfo(
            name=node.name,
            filepath=str(filepath),
            lineno=node.lineno,
            methods=methods,
            docstring=docstring,
            is_public=is_public
        )
    
    def scan(self) -> Iterator[ModuleInfo]:
        """
        Scan all Python files and yield module information.
        
        Yields:
            ModuleInfo objects for each successfully parsed file.
        """
        for filepath in self.discover_files():
            module_info = self.parse_file(filepath)
            if module_info:
                yield module_info
