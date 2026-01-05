"""
Tests for the heuristics module.
"""

import ast
import tempfile
import os
from pathlib import Path
from unittest import TestCase

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.scanner import FunctionInfo
from src.heuristics import (
    get_all_heuristics,
    NoDocstringWithException,
    BareRaiseOrAssert,
    ShortErrorMessages,
    PublicFunctionNoValidation,
    MultipleExitPaths,
    HostileComments,
    MagicConstants,
    GlobalStateDependency,
    ImplicitPreconditions,
    HeuristicResult,
)


def make_function_info(
    code: str,
    name: str = "test_func",
    is_public: bool = True
) -> FunctionInfo:
    """Create a FunctionInfo object from a code string for testing.

    Parses the provided Python code string, extracts the specified function,
    and analyzes its body to populate a FunctionInfo object with details
    about raises, asserts, returns, validation, magic constants, and globals.

    Args:
        code: A string containing valid Python code with at least one function.
        name: The name of the function to extract from the code.
        is_public: Whether the function should be marked as public.

    Returns:
        A FunctionInfo object populated with analysis results from the parsed
        function.

    Raises:
        ValueError: If the specified function name is not found in the code.
    """
    tree = ast.parse(code)
    func_node = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            func_node = node
            break
    
    if func_node is None:
        raise ValueError(f"Function {name} not found in code")
    
    docstring = ast.get_docstring(func_node)
    
    info = FunctionInfo(
        name=name,
        filepath="/test.py",
        lineno=func_node.lineno,
        end_lineno=getattr(func_node, 'end_lineno', func_node.lineno),
        docstring=docstring,
        is_public=is_public,
        ast_node=func_node
    )
    
    # Analyze body
    for child in ast.walk(func_node):
        if isinstance(child, ast.Raise):
            if child.exc:
                if isinstance(child.exc, ast.Call):
                    if isinstance(child.exc.func, ast.Name):
                        info.raises.append(child.exc.func.id)
                elif isinstance(child.exc, ast.Name):
                    info.raises.append(child.exc.id)
            else:
                info.raises.append("bare_raise")
        elif isinstance(child, ast.Assert):
            info.asserts += 1
        elif isinstance(child, ast.Return):
            info.return_count += 1
        elif isinstance(child, ast.Call):
            if isinstance(child.func, ast.Name):
                if child.func.id in ('isinstance', 'hasattr', 'callable'):
                    info.has_validation = True
        elif isinstance(child, ast.Constant):
            if isinstance(child.value, (int, float)) and child.value not in (0, 1, -1, 2, True, False, None):
                if hasattr(child, 'lineno'):
                    info.magic_constants.append((child.lineno, child.value))
        elif isinstance(child, ast.Global):
            info.global_refs.extend(child.names)
    
    return info


class TestGetAllHeuristics(TestCase):
    """Tests for the get_all_heuristics function."""
    
    def test_returns_list(self):
        """Test that get_all_heuristics returns a list.

        Verifies that the get_all_heuristics function returns a list type.
        """
        heuristics = get_all_heuristics()
        self.assertIsInstance(heuristics, list)
    
    def test_returns_heuristic_instances(self):
        """Test that all returned items are valid heuristic instances.

        Verifies that each item in the returned list has the required
        heuristic attributes: evaluate, name, and max_points.
        """
        heuristics = get_all_heuristics()
        self.assertTrue(len(heuristics) > 0)
        for h in heuristics:
            self.assertTrue(hasattr(h, 'evaluate'))
            self.assertTrue(hasattr(h, 'name'))
            self.assertTrue(hasattr(h, 'max_points'))


class TestNoDocstringWithException(TestCase):
    """Tests for NoDocstringWithException heuristic."""
    
    def test_no_docstring_with_raise(self):
        """Test function without docstring that raises an exception.

        Verifies that a function lacking a docstring but containing a raise
        statement triggers the heuristic and returns a positive score.
        """
        code = '''
def test_func(x):
    if x < 0:
        raise ValueError("negative")
'''
        info = make_function_info(code)
        heuristic = NoDocstringWithException()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
    
    def test_docstring_with_raise(self):
        """Test function with docstring that raises an exception.

        Verifies that a function with a docstring that also raises an
        exception does not trigger the heuristic and returns zero points.
        """
        code = '''
def test_func(x):
    """Validate x is positive."""
    if x < 0:
        raise ValueError("negative")
'''
        info = make_function_info(code)
        heuristic = NoDocstringWithException()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)
    
    def test_no_docstring_no_raise(self):
        """Test function without docstring that does not raise.

        Verifies that a function without a docstring that also does not
        raise any exception returns zero points.
        """
        code = '''
def test_func(x):
    return x + 1
'''
        info = make_function_info(code)
        heuristic = NoDocstringWithException()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)
    
    def test_no_docstring_with_assert(self):
        """Test function without docstring that uses assert.

        Verifies that a function lacking a docstring but containing assert
        statements triggers the heuristic and returns a positive score.
        """
        code = '''
def test_func(x):
    assert x is not None
    return x
'''
        info = make_function_info(code)
        heuristic = NoDocstringWithException()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)


class TestBareRaiseOrAssert(TestCase):
    """Tests for BareRaiseOrAssert heuristic."""
    
    def test_bare_raise(self):
        """Test detection of bare raise statement.

        Verifies that a bare raise (without an exception type) is detected
        by the heuristic and returns a positive score with appropriate details.
        """
        info = FunctionInfo(
            name="test", filepath="/test.py", lineno=1, end_lineno=5,
            docstring=None, is_public=True, ast_node=ast.parse("def test(): pass").body[0]
        )
        info.raises = ["bare_raise"]
        
        heuristic = BareRaiseOrAssert()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
        self.assertIn("bare raise", result.details)
    
    def test_generic_exception(self):
        """Test detection of generic Exception class.

        Verifies that raising the generic Exception class instead of a
        specific exception type triggers the heuristic.
        """
        code = '''
def test_func():
    raise Exception("error")
'''
        info = make_function_info(code)
        heuristic = BareRaiseOrAssert()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
    
    def test_many_asserts(self):
        """Test detection of excessive assert statements.

        Verifies that functions with many assert statements trigger the
        heuristic and return a positive score.
        """
        code = '''
def test_func(a, b, c):
    assert a
    assert b
    assert c
    return a + b + c
'''
        info = make_function_info(code)
        heuristic = BareRaiseOrAssert()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
    
    def test_no_issues(self):
        """Test function with no bare raises or excessive asserts.

        Verifies that a function raising specific exceptions without
        bare raises or excessive asserts returns a low or zero score.
        """
        code = '''
def test_func(x):
    if x < 0:
        raise ValueError("x must be non-negative")
    return x
'''
        info = make_function_info(code)
        heuristic = BareRaiseOrAssert()
        result = heuristic.evaluate(info)
        
        # Should have low or zero points (ValueError is specific)
        self.assertLess(result.points, 5)


class TestShortErrorMessages(TestCase):
    """Tests for ShortErrorMessages heuristic."""
    
    def test_short_message(self):
        """Test detection of short error message.

        Verifies that exceptions raised with very short, non-descriptive
        error messages trigger the heuristic.
        """
        code = '''
def test_func(x):
    if x < 0:
        raise ValueError("bad")
'''
        info = make_function_info(code)
        heuristic = ShortErrorMessages()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
    
    def test_long_message(self):
        """Test function with descriptive error message.

        Verifies that exceptions raised with descriptive, helpful error
        messages do not trigger the heuristic.
        """
        code = '''
def test_func(x):
    if x < 0:
        raise ValueError("The value of x must be non-negative, but received a negative value")
'''
        info = make_function_info(code)
        heuristic = ShortErrorMessages()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)
    
    def test_no_error_message(self):
        """Test function with no error messages.

        Verifies that functions without any raise statements return
        zero points from this heuristic.
        """
        code = '''
def test_func(x):
    return x + 1
'''
        info = make_function_info(code)
        heuristic = ShortErrorMessages()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)


class TestPublicFunctionNoValidation(TestCase):
    """Tests for PublicFunctionNoValidation heuristic."""
    
    def test_public_no_validation(self):
        """Test public function with arguments but no validation.

        Verifies that public functions accepting arguments without any
        input validation trigger the heuristic.
        """
        code = '''
def test_func(a, b, c):
    return a + b + c
'''
        info = make_function_info(code, is_public=True)
        heuristic = PublicFunctionNoValidation()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
    
    def test_private_no_validation(self):
        """Test private function with no validation.

        Verifies that private functions (prefixed with underscore) without
        validation do not trigger the heuristic since internal functions
        may rely on caller validation.
        """
        code = '''
def _test_func(a, b, c):
    return a + b + c
'''
        info = make_function_info(code, name="_test_func", is_public=False)
        heuristic = PublicFunctionNoValidation()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)
    
    def test_public_with_validation(self):
        """Test public function with input validation.

        Verifies that public functions that perform input validation
        (using isinstance, hasattr, etc.) do not trigger the heuristic.
        """
        code = '''
def test_func(x):
    if not isinstance(x, int):
        raise TypeError("x must be int")
    return x
'''
        info = make_function_info(code)
        heuristic = PublicFunctionNoValidation()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)
    
    def test_no_args(self):
        """Test function with no arguments.

        Verifies that functions without arguments do not trigger the
        validation heuristic since there is nothing to validate.
        """
        code = '''
def test_func():
    return 42
'''
        info = make_function_info(code)
        heuristic = PublicFunctionNoValidation()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)


class TestMultipleExitPaths(TestCase):
    """Tests for MultipleExitPaths heuristic."""
    
    def test_many_returns(self):
        """Test function with many return statements.

        Verifies that functions with excessive return statements trigger
        the heuristic, indicating complex control flow.
        """
        code = '''
def test_func(x):
    if x < 0:
        return -1
    if x == 0:
        return 0
    if x == 1:
        return 1
    if x == 2:
        return 2
    if x == 3:
        return 3
    return x
'''
        info = make_function_info(code)
        heuristic = MultipleExitPaths()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
    
    def test_few_returns(self):
        """Test function with few return statements.

        Verifies that functions with a reasonable number of return
        statements do not trigger the heuristic.
        """
        code = '''
def test_func(x):
    if x < 0:
        return -1
    return x
'''
        info = make_function_info(code)
        heuristic = MultipleExitPaths()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)


class TestHostileComments(TestCase):
    """Tests for HostileComments heuristic."""
    
    def test_should_not_reach_here(self):
        """Test detection of 'should not reach here' comment.

        Verifies that comments indicating unreachable code trigger
        the hostile comments heuristic.
        """
        info = FunctionInfo(
            name="test", filepath="/test.py", lineno=1, end_lineno=5,
            docstring=None, is_public=True, ast_node=ast.parse("def test(): pass").body[0]
        )
        info.comments = ["# you should never reach here"]
        
        heuristic = HostileComments()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
    
    def test_dont_touch(self):
        """Test detection of 'don't touch' comment.

        Verifies that comments warning against modifying code trigger
        the hostile comments heuristic.
        """
        info = FunctionInfo(
            name="test", filepath="/test.py", lineno=1, end_lineno=5,
            docstring=None, is_public=True, ast_node=ast.parse("def test(): pass").body[0]
        )
        info.comments = ["# don't touch this code"]
        
        heuristic = HostileComments()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
    
    def test_no_hostile_comments(self):
        """Test function with normal comments.

        Verifies that regular, helpful comments do not trigger the
        hostile comments heuristic.
        """
        info = FunctionInfo(
            name="test", filepath="/test.py", lineno=1, end_lineno=5,
            docstring=None, is_public=True, ast_node=ast.parse("def test(): pass").body[0]
        )
        info.comments = ["# Calculate the sum of values"]
        
        heuristic = HostileComments()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)
    
    def test_magic_comment(self):
        """Test detection of 'magic' comments.

        Verifies that comments referring to code as magic or mysterious
        trigger the hostile comments heuristic.
        """
        info = FunctionInfo(
            name="test", filepath="/test.py", lineno=1, end_lineno=5,
            docstring=None, is_public=True, ast_node=ast.parse("def test(): pass").body[0]
        )
        info.comments = ["# this is black magic"]
        
        heuristic = HostileComments()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)


class TestMagicConstants(TestCase):
    """Tests for MagicConstants heuristic."""
    
    def test_magic_numbers(self):
        """Test detection of magic numbers.

        Verifies that unexplained numeric constants in code trigger
        the magic constants heuristic.
        """
        code = '''
def test_func(x):
    return x * 42 + 3.14159
'''
        info = make_function_info(code)
        heuristic = MagicConstants()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
    
    def test_no_magic_numbers(self):
        """Test function with no magic numbers.

        Verifies that functions using only common constants (0, 1, -1, 2)
        do not trigger the magic constants heuristic.
        """
        code = '''
def test_func(x):
    return x + 1
'''
        info = make_function_info(code)
        heuristic = MagicConstants()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)


class TestGlobalStateDependency(TestCase):
    """Tests for GlobalStateDependency heuristic."""
    
    def test_global_reference(self):
        """Test detection of global references.

        Verifies that functions using global variables trigger the
        global state dependency heuristic.
        """
        info = FunctionInfo(
            name="test", filepath="/test.py", lineno=1, end_lineno=5,
            docstring=None, is_public=True, ast_node=ast.parse("def test(): pass").body[0]
        )
        info.global_refs = ["CONFIG", "SETTINGS"]
        
        heuristic = GlobalStateDependency()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
    
    def test_no_global_reference(self):
        """Test function with no global references.

        Verifies that functions without global variable usage do not
        trigger the global state dependency heuristic.
        """
        info = FunctionInfo(
            name="test", filepath="/test.py", lineno=1, end_lineno=5,
            docstring=None, is_public=True, ast_node=ast.parse("def test(): pass").body[0]
        )
        info.global_refs = []
        
        heuristic = GlobalStateDependency()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)


class TestImplicitPreconditions(TestCase):
    """Tests for ImplicitPreconditions heuristic."""
    
    def test_many_args_no_docstring(self):
        """Test function with many arguments and no documentation.

        Verifies that functions with multiple parameters but lacking
        documentation trigger the implicit preconditions heuristic.
        """
        code = '''
def test_func(a, b, c, d, e):
    if a < 0:
        raise ValueError("bad")
    return a + b + c + d + e
'''
        info = make_function_info(code)
        heuristic = ImplicitPreconditions()
        result = heuristic.evaluate(info)
        
        self.assertGreater(result.points, 0)
    
    def test_simple_documented_function(self):
        """Test simple function with documentation and no arguments.

        Verifies that well-documented functions without parameters do
        not trigger the implicit preconditions heuristic.
        """
        code = '''
def test_func():
    """Return a constant."""
    return 1
'''
        info = make_function_info(code)
        heuristic = ImplicitPreconditions()
        result = heuristic.evaluate(info)
        
        self.assertEqual(result.points, 0)


class TestHeuristicResult(TestCase):
    """Tests for HeuristicResult dataclass."""
    
    def test_result_creation(self):
        """Test creating a HeuristicResult dataclass instance.

        Verifies that HeuristicResult can be instantiated with all
        required fields and that values are correctly stored.
        """
        result = HeuristicResult(
            heuristic_name="test_heuristic",
            points=5,
            max_points=10,
            description="Test description",
            details="Some details"
        )
        
        self.assertEqual(result.heuristic_name, "test_heuristic")
        self.assertEqual(result.points, 5)
        self.assertEqual(result.max_points, 10)
        self.assertEqual(result.description, "Test description")
        self.assertEqual(result.details, "Some details")


if __name__ == "__main__":
    import unittest
    unittest.main()
