"""
Heuristics module - Defines hostility detection rules.

Each heuristic analyzes a specific pattern that indicates hostile or unwelcoming code.
"""

import ast
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional

from .scanner import FunctionInfo


@dataclass
class HeuristicResult:
    """Result of applying a heuristic to a function."""
    heuristic_name: str
    points: int
    max_points: int
    description: str
    details: Optional[str] = None


class BaseHeuristic(ABC):
    """Base class for all hostility heuristics."""
    
    name: str = "base"
    max_points: int = 10
    
    @abstractmethod
    def evaluate(self, func: FunctionInfo) -> HeuristicResult:
        """
        Evaluate a function against this heuristic.
        
        Args:
            func: Function information to analyze.
            
        Returns:
            HeuristicResult with points and description.
        """
        pass


class NoDocstringWithException(BaseHeuristic):
    """
    Detects functions that raise exceptions but have no docstring.
    
    This is hostile because callers have no way to know what might go wrong.
    """
    
    name = "no_docstring_with_exception"
    max_points = 20
    
    def evaluate(self, func: FunctionInfo) -> HeuristicResult:
        """Evaluate if a function raises exceptions without documentation.

        Args:
            func: Function information to analyze.

        Returns:
            HeuristicResult with points based on undocumented exception usage.
        """
        if not func.docstring and func.raises:
            exception_types = ', '.join(func.raises[:3])
            return HeuristicResult(
                heuristic_name=self.name,
                points=self.max_points,
                max_points=self.max_points,
                description="Raises exceptions without documenting what could go wrong",
                details=f"Raises: {exception_types}"
            )
        elif not func.docstring and func.asserts > 0:
            return HeuristicResult(
                heuristic_name=self.name,
                points=15,
                max_points=self.max_points,
                description="Uses asserts without explaining preconditions",
                details=f"Assert count: {func.asserts}"
            )
        return HeuristicResult(
            heuristic_name=self.name,
            points=0,
            max_points=self.max_points,
            description="Has documentation or doesn't raise exceptions"
        )


class BareRaiseOrAssert(BaseHeuristic):
    """
    Detects bare raise statements or asserts used for validation.
    
    These provide minimal information to the caller about what went wrong.
    """
    
    name = "bare_raise_or_assert"
    max_points = 15
    
    def evaluate(self, func: FunctionInfo) -> HeuristicResult:
        """Evaluate if a function uses bare raise or assert statements.

        Args:
            func: Function information to analyze.

        Returns:
            HeuristicResult with points based on bare raise/assert usage.
        """
        points = 0
        details = []
        
        if "bare_raise" in func.raises:
            points += 10
            details.append("bare raise without exception type")
        
        if "Exception" in func.raises:
            points += 8
            details.append("raises generic Exception")
        
        if func.asserts > 2:
            points += min(7, func.asserts * 2)
            details.append(f"{func.asserts} assert statements used for validation")
        elif func.asserts > 0:
            points += func.asserts * 2
            details.append(f"{func.asserts} assert statement(s)")
        
        return HeuristicResult(
            heuristic_name=self.name,
            points=min(points, self.max_points),
            max_points=self.max_points,
            description="Uses bare raise or assert for runtime validation",
            details="; ".join(details) if details else None
        )


class ShortErrorMessages(BaseHeuristic):
    """
    Detects exceptions raised with very short error messages.
    
    Short error messages leave users confused about what happened.
    """
    
    name = "short_error_messages"
    max_points = 15
    MIN_MESSAGE_LENGTH = 20
    
    def evaluate(self, func: FunctionInfo) -> HeuristicResult:
        """Evaluate if a function has unhelpfully short error messages.

        Args:
            func: Function information to analyze.

        Returns:
            HeuristicResult with points based on error message quality.
        """
        short_messages = []
        
        for node in ast.walk(func.ast_node):
            if isinstance(node, ast.Raise) and node.exc:
                if isinstance(node.exc, ast.Call) and node.exc.args:
                    for arg in node.exc.args:
                        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                            if len(arg.value) < self.MIN_MESSAGE_LENGTH:
                                short_messages.append(arg.value)
        
        if short_messages:
            points = min(len(short_messages) * 5, self.max_points)
            return HeuristicResult(
                heuristic_name=self.name,
                points=points,
                max_points=self.max_points,
                description="Error messages are too short to be helpful",
                details=f"Short messages: {short_messages[:3]}"
            )
        
        return HeuristicResult(
            heuristic_name=self.name,
            points=0,
            max_points=self.max_points,
            description="Error messages are adequately descriptive"
        )


class PublicFunctionNoValidation(BaseHeuristic):
    """
    Detects public functions that take arguments but don't validate them.
    
    These functions assume callers will always provide correct input.
    """
    
    name = "public_no_validation"
    max_points = 15
    
    def evaluate(self, func: FunctionInfo) -> HeuristicResult:
        """Evaluate if a public function lacks input validation.

        Args:
            func: Function information to analyze.

        Returns:
            HeuristicResult with points based on missing validation.
        """
        if not func.is_public:
            return HeuristicResult(
                heuristic_name=self.name,
                points=0,
                max_points=self.max_points,
                description="Private function - validation is optional"
            )
        
        # Count meaningful arguments (excluding self, cls, *args, **kwargs)
        args = func.ast_node.args
        meaningful_args = (
            len(args.args) + len(args.posonlyargs) + len(args.kwonlyargs)
        )
        
        # Subtract 'self' or 'cls' for methods
        if args.args and args.args[0].arg in ('self', 'cls'):
            meaningful_args -= 1
        
        if meaningful_args > 0 and not func.has_validation:
            points = min(meaningful_args * 4, self.max_points)
            return HeuristicResult(
                heuristic_name=self.name,
                points=points,
                max_points=self.max_points,
                description="Public function with arguments but no input validation",
                details=f"Arguments without validation: {meaningful_args}"
            )
        
        return HeuristicResult(
            heuristic_name=self.name,
            points=0,
            max_points=self.max_points,
            description="Function validates its inputs or has no arguments"
        )


class MultipleExitPaths(BaseHeuristic):
    """
    Detects functions with many different return statements.
    
    Multiple exit paths can make error behavior unpredictable.
    """
    
    name = "multiple_exit_paths"
    max_points = 10
    
    def evaluate(self, func: FunctionInfo) -> HeuristicResult:
        """Evaluate if a function has too many exit paths.

        Args:
            func: Function information to analyze.

        Returns:
            HeuristicResult with points based on exit path complexity.
        """
        # Count distinct exit paths (returns + raises)
        exit_paths = func.return_count + len(func.raises)
        
        if exit_paths > 5:
            return HeuristicResult(
                heuristic_name=self.name,
                points=self.max_points,
                max_points=self.max_points,
                description="Too many exit paths - behavior is hard to predict",
                details=f"Exit paths: {exit_paths} ({func.return_count} returns, {len(func.raises)} raises)"
            )
        elif exit_paths > 3:
            points = (exit_paths - 3) * 3
            return HeuristicResult(
                heuristic_name=self.name,
                points=min(points, self.max_points),
                max_points=self.max_points,
                description="Multiple exit paths may confuse callers",
                details=f"Exit paths: {exit_paths}"
            )
        
        return HeuristicResult(
            heuristic_name=self.name,
            points=0,
            max_points=self.max_points,
            description="Function has a manageable number of exit paths"
        )


class HostileComments(BaseHeuristic):
    """
    Detects comments that indicate hostile code patterns.
    
    Comments like "you should never reach here" or "don't touch this" are red flags.
    """
    
    name = "hostile_comments"
    max_points = 15
    
    HOSTILE_PATTERNS = [
        (r"should\s*(never|n[o']?t)\s*(be\s+)?reach", "unreachable code warning"),
        (r"don['\s]?t\s+touch", "warning against modification"),
        (r"(good\s+luck|have\s+fun)", "sarcastic comment"),
        (r"(wtf|what\s+the\s+f)", "frustration indicator"),
        (r"this\s+(is\s+)?hack", "acknowledged hack"),
        (r"(magic|black\s*magic)", "undocumented magic"),
        (r"(fixme|xxx|hack):", "unresolved issue"),
        (r"trust\s+me", "opaque reasoning"),
        (r"(nobody|no\s*one)\s+(knows?|understands?)", "tribal knowledge"),
        (r"legacy|deprecated.*but.*still", "unmaintained code"),
    ]
    
    def evaluate(self, func: FunctionInfo) -> HeuristicResult:
        """Evaluate if a function contains hostile or confusing comments.

        Args:
            func: Function information to analyze.

        Returns:
            HeuristicResult with points based on hostile comment patterns.
        """
        found_patterns = []
        
        for comment in func.comments:
            comment_lower = comment.lower()
            for pattern, description in self.HOSTILE_PATTERNS:
                if re.search(pattern, comment_lower):
                    found_patterns.append(description)
                    break
        
        if found_patterns:
            points = min(len(found_patterns) * 5, self.max_points)
            return HeuristicResult(
                heuristic_name=self.name,
                points=points,
                max_points=self.max_points,
                description="Contains comments indicating hostility or confusion",
                details="; ".join(found_patterns[:3])
            )
        
        return HeuristicResult(
            heuristic_name=self.name,
            points=0,
            max_points=self.max_points,
            description="No hostile comment patterns detected"
        )


class MagicConstants(BaseHeuristic):
    """
    Detects magic constants that gate behavior without explanation.
    
    Magic numbers make code impossible to understand without insider knowledge.
    """
    
    name = "magic_constants"
    max_points = 10
    
    def evaluate(self, func: FunctionInfo) -> HeuristicResult:
        """Evaluate if a function uses unexplained magic constants.

        Args:
            func: Function information to analyze.

        Returns:
            HeuristicResult with points based on magic constant usage.
        """
        if func.magic_constants:
            count = len(func.magic_constants)
            points = min(count * 3, self.max_points)
            values = [str(v) for _, v in func.magic_constants[:5]]
            return HeuristicResult(
                heuristic_name=self.name,
                points=points,
                max_points=self.max_points,
                description="Uses magic constants without explanation",
                details=f"Magic values: {', '.join(values)}"
            )
        
        return HeuristicResult(
            heuristic_name=self.name,
            points=0,
            max_points=self.max_points,
            description="No unexplained magic constants"
        )


class GlobalStateDependency(BaseHeuristic):
    """
    Detects functions that silently depend on global state.
    
    This makes functions unpredictable and order-dependent.
    """
    
    name = "global_state_dependency"
    max_points = 15
    
    def evaluate(self, func: FunctionInfo) -> HeuristicResult:
        """Evaluate if a function silently depends on global state.

        Args:
            func: Function information to analyze.

        Returns:
            HeuristicResult with points based on global state dependencies.
        """
        if func.global_refs:
            unique_refs = list(set(func.global_refs))
            points = min(len(unique_refs) * 4, self.max_points)
            return HeuristicResult(
                heuristic_name=self.name,
                points=points,
                max_points=self.max_points,
                description="Silently depends on global state",
                details=f"Global references: {', '.join(unique_refs[:5])}"
            )
        
        return HeuristicResult(
            heuristic_name=self.name,
            points=0,
            max_points=self.max_points,
            description="No global state dependencies detected"
        )


class ImplicitPreconditions(BaseHeuristic):
    """
    Detects functions with many parameters and complex logic but no validation.
    
    These functions have implicit contracts that callers must guess.
    """
    
    name = "implicit_preconditions"
    max_points = 15
    
    def evaluate(self, func: FunctionInfo) -> HeuristicResult:
        """Evaluate if a function has implicit preconditions callers must guess.

        Args:
            func: Function information to analyze.

        Returns:
            HeuristicResult with points based on implicit contract complexity.
        """
        args = func.ast_node.args
        total_args = (
            len(args.args) + len(args.posonlyargs) + 
            len(args.kwonlyargs)
        )
        
        # Subtract self/cls
        if args.args and args.args[0].arg in ('self', 'cls'):
            total_args -= 1
        
        # Complex function = many args + raises + no validation + no docstring
        complexity_score = 0
        
        if total_args >= 4:
            complexity_score += 5
        elif total_args >= 2:
            complexity_score += 2
        
        if func.raises and not func.docstring:
            complexity_score += 5
        
        if not func.has_validation and total_args > 0:
            complexity_score += 5
        
        if func.asserts > 0 and not func.docstring:
            complexity_score += 3
        
        if complexity_score > 0:
            return HeuristicResult(
                heuristic_name=self.name,
                points=min(complexity_score, self.max_points),
                max_points=self.max_points,
                description="Has implicit preconditions that callers must guess",
                details=f"Args: {total_args}, Raises: {len(func.raises)}, Documented: {bool(func.docstring)}"
            )
        
        return HeuristicResult(
            heuristic_name=self.name,
            points=0,
            max_points=self.max_points,
            description="Preconditions are explicit or function is simple"
        )


def get_all_heuristics() -> List[BaseHeuristic]:
    """
    Get all available heuristics.
    
    Returns:
        List of heuristic instances.
    """
    return [
        NoDocstringWithException(),
        BareRaiseOrAssert(),
        ShortErrorMessages(),
        PublicFunctionNoValidation(),
        MultipleExitPaths(),
        HostileComments(),
        MagicConstants(),
        GlobalStateDependency(),
        ImplicitPreconditions(),
    ]
