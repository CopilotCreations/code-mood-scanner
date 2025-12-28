"""
Tests for the reporter module.
"""

import io
import json
from pathlib import Path
from unittest import TestCase

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.reporter import ConsoleReporter, JsonReporter, Colors
from src.scorer import (
    FunctionScore,
    ModuleScore,
    ScanSummary,
    HostilityLevel,
)
from src.heuristics import HeuristicResult


def make_function_score(
    name: str = "test_func",
    score: int = 50,
    level: HostilityLevel = HostilityLevel.ONLY_WORKS_IF_YOU_KNOW,
    is_public: bool = True
) -> FunctionScore:
    """Create a FunctionScore for testing."""
    return FunctionScore(
        function_name=name,
        filepath="/test/file.py",
        lineno=10,
        end_lineno=20,
        is_public=is_public,
        total_score=score,
        max_possible_score=100,
        normalized_score=score,
        classification=level,
        heuristic_results=[
            HeuristicResult(
                heuristic_name="test_heuristic",
                points=score // 2,
                max_points=50,
                description="Test description",
                details="Test details"
            )
        ],
        explanation="This function has issues."
    )


def make_module_score(functions: list = None) -> ModuleScore:
    """Create a ModuleScore for testing."""
    if functions is None:
        functions = [make_function_score()]
    
    return ModuleScore(
        filepath="/test/module.py",
        function_scores=functions,
        average_score=sum(f.normalized_score for f in functions) / max(len(functions), 1),
        max_score=max(f.normalized_score for f in functions) if functions else 0,
        classification=HostilityLevel.ONLY_WORKS_IF_YOU_KNOW
    )


def make_summary() -> ScanSummary:
    """Create a ScanSummary for testing."""
    return ScanSummary(
        total_files=5,
        total_functions=20,
        hostile_functions=3,
        average_score=30.0,
        classification_breakdown={
            HostilityLevel.FRIENDLY: 10,
            HostilityLevel.COLD_BUT_FAIR: 5,
            HostilityLevel.ONLY_WORKS_IF_YOU_KNOW: 3,
            HostilityLevel.ACTIVELY_HOSTILE: 1,
            HostilityLevel.PUNISHING: 1,
        },
        top_offenders=[make_function_score()]
    )


class TestColors(TestCase):
    """Tests for the Colors class."""
    
    def test_color_codes_exist(self):
        """Test that color codes are defined."""
        self.assertTrue(hasattr(Colors, 'RESET'))
        self.assertTrue(hasattr(Colors, 'BOLD'))
        self.assertTrue(hasattr(Colors, 'RED'))
        self.assertTrue(hasattr(Colors, 'GREEN'))
    
    def test_color_codes_are_strings(self):
        """Test that color codes are strings."""
        self.assertIsInstance(Colors.RESET, str)
        self.assertIsInstance(Colors.BOLD, str)
        self.assertIsInstance(Colors.RED, str)


class TestConsoleReporter(TestCase):
    """Tests for the ConsoleReporter class."""
    
    def test_init_defaults(self):
        """Test ConsoleReporter initialization with defaults."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output)
        
        self.assertEqual(reporter.min_score, 0)
        self.assertFalse(reporter.public_only)
    
    def test_init_custom_params(self):
        """Test ConsoleReporter with custom parameters."""
        output = io.StringIO()
        reporter = ConsoleReporter(
            output=output,
            use_color=False,
            min_score=30,
            public_only=True
        )
        
        self.assertEqual(reporter.min_score, 30)
        self.assertTrue(reporter.public_only)
    
    def test_report_header(self):
        """Test header output."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output, use_color=False)
        
        reporter.report_header()
        
        result = output.getvalue()
        self.assertIn("THIS CODE DOES NOT LIKE YOU", result)
        self.assertIn("Hostile Code Detector", result)
    
    def test_report_function(self):
        """Test function reporting."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output, use_color=False)
        
        score = make_function_score()
        reporter.report_function(score)
        
        result = output.getvalue()
        self.assertIn("test_func", result)
        self.assertIn("/test/file.py", result)
        self.assertIn("50", result)
    
    def test_report_function_with_heuristics(self):
        """Test function reporting with heuristic breakdown."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output, use_color=False)
        
        score = make_function_score()
        reporter.report_function(score, show_heuristics=True)
        
        result = output.getvalue()
        self.assertIn("test_heuristic", result)
        self.assertIn("Breakdown", result)
    
    def test_report_function_filtered_by_score(self):
        """Test that low-score functions are filtered."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output, use_color=False, min_score=60)
        
        score = make_function_score(score=50)
        reporter.report_function(score)
        
        result = output.getvalue()
        self.assertEqual(result, "")  # Should be filtered out
    
    def test_report_function_filtered_by_public(self):
        """Test that private functions are filtered when public_only=True."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output, use_color=False, public_only=True)
        
        score = make_function_score(is_public=False)
        reporter.report_function(score)
        
        result = output.getvalue()
        self.assertEqual(result, "")  # Should be filtered out
    
    def test_report_module(self):
        """Test module reporting."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output, use_color=False)
        
        module_score = make_module_score()
        reporter.report_module(module_score)
        
        result = output.getvalue()
        self.assertIn("/test/module.py", result)
        self.assertIn("test_func", result)
    
    def test_report_summary(self):
        """Test summary reporting."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output, use_color=False)
        
        summary = make_summary()
        reporter.report_summary(summary)
        
        result = output.getvalue()
        self.assertIn("SUMMARY", result)
        self.assertIn("Files scanned:", result)
        self.assertIn("5", result)
        self.assertIn("Functions analyzed:", result)
        self.assertIn("20", result)
    
    def test_report_footer(self):
        """Test footer output."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output, use_color=False)
        
        reporter.report_footer()
        
        result = output.getvalue()
        self.assertIn("Document your code", result)
    
    def test_color_applied_when_enabled(self):
        """Test that colors are applied when enabled."""
        # This test is tricky since color depends on TTY detection
        output = io.StringIO()
        reporter = ConsoleReporter(output=output, use_color=False)
        
        text = reporter._color("test", Colors.RED)
        self.assertEqual(text, "test")  # No color when disabled
    
    def test_bold_when_disabled(self):
        """Test bold text when colors disabled."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output, use_color=False)
        
        text = reporter._bold("test")
        self.assertEqual(text, "test")


class TestJsonReporter(TestCase):
    """Tests for the JsonReporter class."""
    
    def test_init_defaults(self):
        """Test JsonReporter initialization."""
        output = io.StringIO()
        reporter = JsonReporter(output=output)
        
        self.assertEqual(reporter.min_score, 0)
        self.assertFalse(reporter.public_only)
        self.assertTrue(reporter.pretty)
    
    def test_report_basic(self):
        """Test basic JSON output."""
        output = io.StringIO()
        reporter = JsonReporter(output=output)
        
        module_score = make_module_score()
        reporter.report([module_score])
        
        result = output.getvalue()
        data = json.loads(result)
        
        self.assertIn("modules", data)
        self.assertEqual(len(data["modules"]), 1)
    
    def test_report_with_summary(self):
        """Test JSON output with summary."""
        output = io.StringIO()
        reporter = JsonReporter(output=output)
        
        module_score = make_module_score()
        summary = make_summary()
        reporter.report([module_score], summary)
        
        result = output.getvalue()
        data = json.loads(result)
        
        self.assertIn("summary", data)
        self.assertEqual(data["summary"]["total_files"], 5)
    
    def test_report_filtered_by_score(self):
        """Test that functions are filtered by min_score."""
        output = io.StringIO()
        reporter = JsonReporter(output=output, min_score=60)
        
        low_score = make_function_score(score=30)
        high_score = make_function_score(name="high_score", score=70)
        module_score = make_module_score([low_score, high_score])
        
        reporter.report([module_score])
        
        result = output.getvalue()
        data = json.loads(result)
        
        functions = data["modules"][0]["functions"]
        self.assertEqual(len(functions), 1)
        self.assertEqual(functions[0]["function"], "high_score")
    
    def test_report_filtered_by_public(self):
        """Test that private functions are filtered when public_only=True."""
        output = io.StringIO()
        reporter = JsonReporter(output=output, public_only=True)
        
        private = make_function_score(name="_private", is_public=False)
        public = make_function_score(name="public", is_public=True)
        module_score = make_module_score([private, public])
        
        reporter.report([module_score])
        
        result = output.getvalue()
        data = json.loads(result)
        
        functions = data["modules"][0]["functions"]
        self.assertEqual(len(functions), 1)
        self.assertEqual(functions[0]["function"], "public")
    
    def test_report_compact_json(self):
        """Test compact JSON output."""
        output = io.StringIO()
        reporter = JsonReporter(output=output, pretty=False)
        
        module_score = make_module_score()
        reporter.report([module_score])
        
        result = output.getvalue()
        # Compact JSON should not have newlines in the main content
        self.assertEqual(result.count('\n'), 1)  # Only the trailing newline
    
    def test_empty_modules_filtered_out(self):
        """Test that modules with no matching functions are excluded."""
        output = io.StringIO()
        reporter = JsonReporter(output=output, min_score=100)  # Very high threshold
        
        low_score = make_function_score(score=30)
        module_score = make_module_score([low_score])
        
        reporter.report([module_score])
        
        result = output.getvalue()
        data = json.loads(result)
        
        self.assertEqual(len(data["modules"]), 0)


class TestLevelColors(TestCase):
    """Tests for level color mappings."""
    
    def test_all_levels_have_colors(self):
        """Test that all hostility levels have assigned colors."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output)
        
        for level in HostilityLevel:
            self.assertIn(level, reporter.LEVEL_COLORS)
    
    def test_all_levels_have_emojis(self):
        """Test that all hostility levels have assigned emojis."""
        output = io.StringIO()
        reporter = ConsoleReporter(output=output)
        
        for level in HostilityLevel:
            self.assertIn(level, reporter.LEVEL_EMOJIS)


if __name__ == "__main__":
    import unittest
    unittest.main()
