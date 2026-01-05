"""
Scorer module - Calculates hostility scores and classifications.

This module combines heuristic results into a final hostility assessment.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from .heuristics import BaseHeuristic, HeuristicResult, get_all_heuristics
from .scanner import FunctionInfo, ClassInfo, ModuleInfo


class HostilityLevel(Enum):
    """Classification levels for code hostility."""
    FRIENDLY = "Friendly"
    COLD_BUT_FAIR = "Cold but fair"
    ONLY_WORKS_IF_YOU_KNOW = "Only works if you already know"
    ACTIVELY_HOSTILE = "Actively hostile"
    PUNISHING = "Punishing"


@dataclass
class FunctionScore:
    """Complete hostility assessment for a function."""
    function_name: str
    filepath: str
    lineno: int
    end_lineno: int
    is_public: bool
    total_score: int
    max_possible_score: int
    normalized_score: int  # 0-100 scale
    classification: HostilityLevel
    heuristic_results: List[HeuristicResult]
    explanation: str
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON output.

        Returns:
            dict: Dictionary representation of the function score with all
                heuristic results that contributed points.
        """
        return {
            "function": self.function_name,
            "file": self.filepath,
            "line": self.lineno,
            "end_line": self.end_lineno,
            "is_public": self.is_public,
            "score": self.normalized_score,
            "classification": self.classification.value,
            "explanation": self.explanation,
            "heuristics": [
                {
                    "name": hr.heuristic_name,
                    "points": hr.points,
                    "max_points": hr.max_points,
                    "description": hr.description,
                    "details": hr.details
                }
                for hr in self.heuristic_results
                if hr.points > 0
            ]
        }


@dataclass
class ModuleScore:
    """Aggregate hostility assessment for a module."""
    filepath: str
    function_scores: List[FunctionScore]
    average_score: float
    max_score: int
    classification: HostilityLevel
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON output.

        Returns:
            dict: Dictionary representation of the module score including
                all function scores.
        """
        return {
            "file": self.filepath,
            "average_score": round(self.average_score, 1),
            "max_score": self.max_score,
            "classification": self.classification.value,
            "functions": [fs.to_dict() for fs in self.function_scores]
        }


@dataclass
class ScanSummary:
    """Summary statistics for a complete scan."""
    total_files: int
    total_functions: int
    hostile_functions: int
    average_score: float
    classification_breakdown: dict
    top_offenders: List[FunctionScore]
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON output.

        Returns:
            dict: Dictionary representation of the scan summary including
                classification breakdown and top offenders.
        """
        return {
            "total_files": self.total_files,
            "total_functions": self.total_functions,
            "hostile_functions": self.hostile_functions,
            "average_score": round(self.average_score, 1),
            "classification_breakdown": {
                level.value: count 
                for level, count in self.classification_breakdown.items()
            },
            "top_offenders": [fs.to_dict() for fs in self.top_offenders[:10]]
        }


class Scorer:
    """
    Calculates hostility scores for code elements.
    
    Uses heuristics to evaluate functions and modules, then classifies
    them based on their aggregate hostility.
    """
    
    # Thresholds for classification (on 0-100 scale)
    THRESHOLDS = {
        HostilityLevel.FRIENDLY: (0, 10),
        HostilityLevel.COLD_BUT_FAIR: (11, 30),
        HostilityLevel.ONLY_WORKS_IF_YOU_KNOW: (31, 50),
        HostilityLevel.ACTIVELY_HOSTILE: (51, 75),
        HostilityLevel.PUNISHING: (76, 100),
    }
    
    EXPLANATIONS = {
        HostilityLevel.FRIENDLY: [
            "This code respects your time and intelligence.",
            "A rare gem of user-friendly design.",
            "This function actually wants you to succeed.",
        ],
        HostilityLevel.COLD_BUT_FAIR: [
            "This code won't hold your hand, but it plays by the rules.",
            "Professional indifference. Could be worse.",
            "It does its job without small talk.",
        ],
        HostilityLevel.ONLY_WORKS_IF_YOU_KNOW: [
            "This function assumes you've read its mind.",
            "Works great if you already know how it works.",
            "The secret handshake is implied, not documented.",
            "This code was written for people who already understand it.",
        ],
        HostilityLevel.ACTIVELY_HOSTILE: [
            "This function will throw an error and refuse to explain why.",
            "Approach with caution and a debugger.",
            "This code actively discourages curiosity.",
            "It's not you, it's... no, actually it's definitely the code.",
        ],
        HostilityLevel.PUNISHING: [
            "This code will punish you for trying.",
            "Abandon hope, all ye who call this function.",
            "This was written by someone who wanted to watch the world burn.",
            "The error messages are intentionally unhelpful.",
            "This code is a trap disguised as an API.",
        ],
    }
    
    def __init__(self, heuristics: Optional[List[BaseHeuristic]] = None):
        """
        Initialize the scorer.
        
        Args:
            heuristics: List of heuristics to use. Uses all heuristics if not provided.
        """
        self.heuristics = heuristics or get_all_heuristics()
        self.max_possible = sum(h.max_points for h in self.heuristics)
    
    def score_function(self, func: FunctionInfo) -> FunctionScore:
        """
        Calculate hostility score for a single function.
        
        Args:
            func: Function information to score.
            
        Returns:
            Complete FunctionScore assessment.
        """
        results = [h.evaluate(func) for h in self.heuristics]
        total_score = sum(r.points for r in results)
        
        # Normalize to 0-100 scale
        normalized = int((total_score / self.max_possible) * 100) if self.max_possible > 0 else 0
        normalized = min(100, max(0, normalized))
        
        classification = self._classify(normalized)
        explanation = self._generate_explanation(classification, results)
        
        return FunctionScore(
            function_name=func.name,
            filepath=func.filepath,
            lineno=func.lineno,
            end_lineno=func.end_lineno,
            is_public=func.is_public,
            total_score=total_score,
            max_possible_score=self.max_possible,
            normalized_score=normalized,
            classification=classification,
            heuristic_results=results,
            explanation=explanation
        )
    
    def score_module(self, module: ModuleInfo) -> ModuleScore:
        """
        Calculate hostility scores for all functions in a module.
        
        Args:
            module: Module information to score.
            
        Returns:
            ModuleScore with all function scores.
        """
        function_scores = []
        
        # Score top-level functions
        for func in module.functions:
            function_scores.append(self.score_function(func))
        
        # Score class methods
        for cls in module.classes:
            for method in cls.methods:
                score = self.score_function(method)
                # Update function name to include class
                score.function_name = f"{cls.name}.{method.name}"
                function_scores.append(score)
        
        if function_scores:
            avg_score = sum(fs.normalized_score for fs in function_scores) / len(function_scores)
            max_score = max(fs.normalized_score for fs in function_scores)
        else:
            avg_score = 0
            max_score = 0
        
        classification = self._classify(int(avg_score))
        
        return ModuleScore(
            filepath=module.filepath,
            function_scores=function_scores,
            average_score=avg_score,
            max_score=max_score,
            classification=classification
        )
    
    def generate_summary(self, module_scores: List[ModuleScore], min_score: int = 0) -> ScanSummary:
        """
        Generate summary statistics for a complete scan.
        
        Args:
            module_scores: List of module scores from scanning.
            min_score: Minimum score to include in summary.
            
        Returns:
            ScanSummary with aggregate statistics.
        """
        all_functions = []
        for ms in module_scores:
            all_functions.extend(ms.function_scores)
        
        # Filter by minimum score
        filtered = [fs for fs in all_functions if fs.normalized_score >= min_score]
        
        # Calculate breakdown
        breakdown = {level: 0 for level in HostilityLevel}
        for fs in all_functions:
            breakdown[fs.classification] += 1
        
        # Get average
        avg_score = (
            sum(fs.normalized_score for fs in all_functions) / len(all_functions)
            if all_functions else 0
        )
        
        # Get top offenders
        top_offenders = sorted(
            filtered, 
            key=lambda x: x.normalized_score, 
            reverse=True
        )[:10]
        
        hostile_count = sum(
            1 for fs in all_functions 
            if fs.classification in (
                HostilityLevel.ACTIVELY_HOSTILE, 
                HostilityLevel.PUNISHING
            )
        )
        
        return ScanSummary(
            total_files=len(module_scores),
            total_functions=len(all_functions),
            hostile_functions=hostile_count,
            average_score=avg_score,
            classification_breakdown=breakdown,
            top_offenders=top_offenders
        )
    
    def _classify(self, score: int) -> HostilityLevel:
        """Classify a normalized score into a hostility level.

        Args:
            score: Normalized score on 0-100 scale.

        Returns:
            HostilityLevel: The classification level based on threshold ranges.
        """
        for level, (low, high) in self.THRESHOLDS.items():
            if low <= score <= high:
                return level
        return HostilityLevel.PUNISHING
    
    def _generate_explanation(
        self, 
        classification: HostilityLevel, 
        results: List[HeuristicResult]
    ) -> str:
        """Generate a humorous explanation based on the classification and results.

        Args:
            classification: The hostility level classification.
            results: List of heuristic results from evaluation.

        Returns:
            str: A witty explanation string, with top issues appended for
                hostile classifications.
        """
        import random
        
        base_explanation = random.choice(self.EXPLANATIONS[classification])
        
        # Add specific details for higher hostility levels
        if classification in (HostilityLevel.ACTIVELY_HOSTILE, HostilityLevel.PUNISHING):
            top_issues = sorted(results, key=lambda r: r.points, reverse=True)[:2]
            issue_descriptions = [r.description for r in top_issues if r.points > 0]
            if issue_descriptions:
                base_explanation += f" ({'; '.join(issue_descriptions)})"
        
        return base_explanation
