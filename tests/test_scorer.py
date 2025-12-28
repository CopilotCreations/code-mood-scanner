"""
Tests for the scorer module.
"""

import ast
from pathlib import Path
from unittest import TestCase

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.scanner import FunctionInfo, ModuleInfo, ClassInfo
from src.scorer import (
    Scorer,
    FunctionScore,
    ModuleScore,
    ScanSummary,
    HostilityLevel,
)


def make_simple_function(
    name: str = "test_func",
    docstring: str = None,
    is_public: bool = True,
    raises: list = None,
    asserts: int = 0
) -> FunctionInfo:
    """Create a simple FunctionInfo for testing."""
    code = f"def {name}(): pass"
    node = ast.parse(code).body[0]
    
    info = FunctionInfo(
        name=name,
        filepath="/test.py",
        lineno=1,
        end_lineno=2,
        docstring=docstring,
        is_public=is_public,
        ast_node=node
    )
    
    if raises:
        info.raises = raises
    if asserts:
        info.asserts = asserts
    
    return info


class TestHostilityLevel(TestCase):
    """Tests for HostilityLevel enum."""
    
    def test_all_levels_exist(self):
        """Test that all expected levels exist."""
        levels = [
            HostilityLevel.FRIENDLY,
            HostilityLevel.COLD_BUT_FAIR,
            HostilityLevel.ONLY_WORKS_IF_YOU_KNOW,
            HostilityLevel.ACTIVELY_HOSTILE,
            HostilityLevel.PUNISHING,
        ]
        self.assertEqual(len(levels), 5)
    
    def test_level_values(self):
        """Test that levels have correct string values."""
        self.assertEqual(HostilityLevel.FRIENDLY.value, "Friendly")
        self.assertEqual(HostilityLevel.PUNISHING.value, "Punishing")


class TestScorer(TestCase):
    """Tests for the Scorer class."""
    
    def test_init_default_heuristics(self):
        """Test scorer initialization with default heuristics."""
        scorer = Scorer()
        self.assertGreater(len(scorer.heuristics), 0)
        self.assertGreater(scorer.max_possible, 0)
    
    def test_score_function_friendly(self):
        """Test scoring a friendly function."""
        func = make_simple_function(
            docstring="A well-documented function.",
            is_public=True
        )
        
        scorer = Scorer()
        score = scorer.score_function(func)
        
        self.assertIsInstance(score, FunctionScore)
        self.assertLessEqual(score.normalized_score, 30)
    
    def test_score_function_hostile(self):
        """Test scoring a hostile function."""
        func = make_simple_function(
            docstring=None,
            is_public=True,
            raises=["Exception", "ValueError"],
            asserts=5
        )
        
        scorer = Scorer()
        score = scorer.score_function(func)
        
        self.assertGreater(score.normalized_score, 0)
    
    def test_classification_friendly(self):
        """Test that low scores get FRIENDLY classification."""
        scorer = Scorer()
        level = scorer._classify(5)
        self.assertEqual(level, HostilityLevel.FRIENDLY)
    
    def test_classification_cold_but_fair(self):
        """Test that moderate scores get COLD_BUT_FAIR classification."""
        scorer = Scorer()
        level = scorer._classify(20)
        self.assertEqual(level, HostilityLevel.COLD_BUT_FAIR)
    
    def test_classification_only_works_if_you_know(self):
        """Test mid-range classification."""
        scorer = Scorer()
        level = scorer._classify(40)
        self.assertEqual(level, HostilityLevel.ONLY_WORKS_IF_YOU_KNOW)
    
    def test_classification_actively_hostile(self):
        """Test high score classification."""
        scorer = Scorer()
        level = scorer._classify(60)
        self.assertEqual(level, HostilityLevel.ACTIVELY_HOSTILE)
    
    def test_classification_punishing(self):
        """Test very high score classification."""
        scorer = Scorer()
        level = scorer._classify(80)
        self.assertEqual(level, HostilityLevel.PUNISHING)
    
    def test_score_module(self):
        """Test scoring a module."""
        func1 = make_simple_function("func1", docstring="Good function")
        func2 = make_simple_function("func2", raises=["Exception"])
        
        module = ModuleInfo(
            filepath="/test.py",
            functions=[func1, func2],
            classes=[],
            module_docstring="Test module",
            source_lines=["# test"]
        )
        
        scorer = Scorer()
        module_score = scorer.score_module(module)
        
        self.assertIsInstance(module_score, ModuleScore)
        self.assertEqual(len(module_score.function_scores), 2)
        self.assertGreaterEqual(module_score.average_score, 0)
    
    def test_score_module_with_class(self):
        """Test scoring a module with a class."""
        method = make_simple_function("method", docstring="A method")
        cls = ClassInfo(
            name="TestClass",
            filepath="/test.py",
            lineno=1,
            methods=[method],
            docstring="A test class",
            is_public=True
        )
        
        module = ModuleInfo(
            filepath="/test.py",
            functions=[],
            classes=[cls],
            module_docstring="Test module",
            source_lines=["# test"]
        )
        
        scorer = Scorer()
        module_score = scorer.score_module(module)
        
        self.assertEqual(len(module_score.function_scores), 1)
        self.assertEqual(module_score.function_scores[0].function_name, "TestClass.method")
    
    def test_generate_summary(self):
        """Test summary generation."""
        func1 = make_simple_function("func1")
        func2 = make_simple_function("func2", raises=["Exception"])
        
        module = ModuleInfo(
            filepath="/test.py",
            functions=[func1, func2],
            classes=[],
            module_docstring=None,
            source_lines=[]
        )
        
        scorer = Scorer()
        module_score = scorer.score_module(module)
        summary = scorer.generate_summary([module_score])
        
        self.assertIsInstance(summary, ScanSummary)
        self.assertEqual(summary.total_files, 1)
        self.assertEqual(summary.total_functions, 2)
    
    def test_generate_summary_with_min_score(self):
        """Test summary generation with minimum score filter."""
        func = make_simple_function("func", docstring="Good function")
        
        module = ModuleInfo(
            filepath="/test.py",
            functions=[func],
            classes=[],
            module_docstring=None,
            source_lines=[]
        )
        
        scorer = Scorer()
        module_score = scorer.score_module(module)
        summary = scorer.generate_summary([module_score], min_score=50)
        
        # Friendly function should not be in top offenders with high min_score
        self.assertEqual(len(summary.top_offenders), 0)
    
    def test_explanation_generated(self):
        """Test that explanations are generated."""
        func = make_simple_function("test")
        
        scorer = Scorer()
        score = scorer.score_function(func)
        
        self.assertIsInstance(score.explanation, str)
        self.assertGreater(len(score.explanation), 0)


class TestFunctionScore(TestCase):
    """Tests for FunctionScore dataclass."""
    
    def test_to_dict(self):
        """Test FunctionScore to_dict conversion."""
        from src.heuristics import HeuristicResult
        
        result = HeuristicResult(
            heuristic_name="test",
            points=5,
            max_points=10,
            description="Test",
            details=None
        )
        
        score = FunctionScore(
            function_name="test_func",
            filepath="/test.py",
            lineno=1,
            end_lineno=5,
            is_public=True,
            total_score=5,
            max_possible_score=100,
            normalized_score=5,
            classification=HostilityLevel.FRIENDLY,
            heuristic_results=[result],
            explanation="Test explanation"
        )
        
        d = score.to_dict()
        
        self.assertEqual(d["function"], "test_func")
        self.assertEqual(d["file"], "/test.py")
        self.assertEqual(d["line"], 1)
        self.assertEqual(d["score"], 5)
        self.assertEqual(d["classification"], "Friendly")


class TestModuleScore(TestCase):
    """Tests for ModuleScore dataclass."""
    
    def test_to_dict(self):
        """Test ModuleScore to_dict conversion."""
        module_score = ModuleScore(
            filepath="/test.py",
            function_scores=[],
            average_score=25.5,
            max_score=40,
            classification=HostilityLevel.COLD_BUT_FAIR
        )
        
        d = module_score.to_dict()
        
        self.assertEqual(d["file"], "/test.py")
        self.assertEqual(d["average_score"], 25.5)
        self.assertEqual(d["max_score"], 40)


class TestScanSummary(TestCase):
    """Tests for ScanSummary dataclass."""
    
    def test_to_dict(self):
        """Test ScanSummary to_dict conversion."""
        summary = ScanSummary(
            total_files=10,
            total_functions=50,
            hostile_functions=5,
            average_score=25.0,
            classification_breakdown={
                HostilityLevel.FRIENDLY: 30,
                HostilityLevel.COLD_BUT_FAIR: 15,
                HostilityLevel.ONLY_WORKS_IF_YOU_KNOW: 3,
                HostilityLevel.ACTIVELY_HOSTILE: 1,
                HostilityLevel.PUNISHING: 1,
            },
            top_offenders=[]
        )
        
        d = summary.to_dict()
        
        self.assertEqual(d["total_files"], 10)
        self.assertEqual(d["total_functions"], 50)
        self.assertEqual(d["hostile_functions"], 5)
        self.assertIn("Friendly", d["classification_breakdown"])


if __name__ == "__main__":
    import unittest
    unittest.main()
