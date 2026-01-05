"""
Reporter module - Formats and outputs scan results.

Supports both console (human-readable) and JSON output formats.
"""

import json
import sys
from typing import List, Optional, TextIO

from .scorer import FunctionScore, ModuleScore, ScanSummary, HostilityLevel


class Colors:
    """ANSI color codes for terminal output."""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    
    # Hostility level colors
    GREEN = "\033[32m"      # Friendly
    CYAN = "\033[36m"       # Cold but fair
    YELLOW = "\033[33m"     # Only works if you know
    RED = "\033[31m"        # Actively hostile
    MAGENTA = "\033[35m"    # Punishing
    
    # Other colors
    BLUE = "\033[34m"
    WHITE = "\033[37m"


class ConsoleReporter:
    """
    Formats scan results for console output.
    
    Uses colors and formatting to make results readable and humorous.
    """
    
    LEVEL_COLORS = {
        HostilityLevel.FRIENDLY: Colors.GREEN,
        HostilityLevel.COLD_BUT_FAIR: Colors.CYAN,
        HostilityLevel.ONLY_WORKS_IF_YOU_KNOW: Colors.YELLOW,
        HostilityLevel.ACTIVELY_HOSTILE: Colors.RED,
        HostilityLevel.PUNISHING: Colors.MAGENTA,
    }
    
    LEVEL_EMOJIS = {
        HostilityLevel.FRIENDLY: "✓",
        HostilityLevel.COLD_BUT_FAIR: "→",
        HostilityLevel.ONLY_WORKS_IF_YOU_KNOW: "?",
        HostilityLevel.ACTIVELY_HOSTILE: "✗",
        HostilityLevel.PUNISHING: "☠",
    }
    
    LEVEL_EMOJIS_ASCII = {
        HostilityLevel.FRIENDLY: "+",
        HostilityLevel.COLD_BUT_FAIR: "-",
        HostilityLevel.ONLY_WORKS_IF_YOU_KNOW: "?",
        HostilityLevel.ACTIVELY_HOSTILE: "x",
        HostilityLevel.PUNISHING: "!",
    }
    
    def __init__(
        self, 
        output: TextIO = sys.stdout, 
        use_color: bool = True,
        min_score: int = 0,
        public_only: bool = False
    ):
        """
        Initialize the console reporter.
        
        Args:
            output: Output stream (defaults to stdout).
            use_color: Whether to use ANSI colors.
            min_score: Minimum score to display.
            public_only: Only show public functions.
        """
        self.output = output
        self.use_color = use_color and hasattr(output, 'isatty') and output.isatty()
        self.min_score = min_score
        self.public_only = public_only
    
    def _get_emoji(self, level: HostilityLevel) -> str:
        """Get emoji for level, using ASCII fallback when colors disabled.

        Args:
            level: The hostility level to get an emoji for.

        Returns:
            The emoji character or ASCII equivalent for the hostility level.
        """
        if self.use_color:
            return self.LEVEL_EMOJIS.get(level, "?")
        return self.LEVEL_EMOJIS_ASCII.get(level, "?")
    
    def _color(self, text: str, color: str) -> str:
        """Apply color to text if colors are enabled.

        Args:
            text: The text to colorize.
            color: The ANSI color code to apply.

        Returns:
            The text wrapped with ANSI color codes, or unmodified text if
            colors are disabled.
        """
        if self.use_color:
            return f"{color}{text}{Colors.RESET}"
        return text
    
    def _bold(self, text: str) -> str:
        """Make text bold if colors are enabled.

        Args:
            text: The text to make bold.

        Returns:
            The text wrapped with ANSI bold codes, or unmodified text if
            colors are disabled.
        """
        if self.use_color:
            return f"{Colors.BOLD}{text}{Colors.RESET}"
        return text
    
    def report_header(self):
        """Print the report header.

        Outputs a decorative banner with the tool name and version to the
        configured output stream.
        """
        if self.use_color:
            banner = """
╔════════════════════════════════════════════════════════════════╗
║           THIS CODE DOES NOT LIKE YOU                          ║
║           Hostile Code Detector v1.0                           ║
╚════════════════════════════════════════════════════════════════╝
"""
        else:
            banner = """
================================================================
           THIS CODE DOES NOT LIKE YOU
           Hostile Code Detector v1.0
================================================================
"""
        self.output.write(self._color(banner, Colors.CYAN))
        self.output.write("\n")
    
    def report_function(self, score: FunctionScore, show_heuristics: bool = False):
        """
        Report a single function's score.
        
        Args:
            score: Function score to report.
            show_heuristics: Whether to show detailed heuristic breakdown.
        """
        if score.normalized_score < self.min_score:
            return
        if self.public_only and not score.is_public:
            return
        
        color = self.LEVEL_COLORS.get(score.classification, Colors.WHITE)
        emoji = self._get_emoji(score.classification)
        
        # Function header
        self.output.write(
            f"\n{self._color(emoji, color)} "
            f"{self._bold(score.function_name)} "
            f"[{self._color(str(score.normalized_score), color)}/100]\n"
        )
        
        # Location
        self.output.write(
            f"  {Colors.DIM if self.use_color else ''}"
            f"{score.filepath}:{score.lineno}"
            f"{Colors.RESET if self.use_color else ''}\n"
        )
        
        # Classification and explanation
        self.output.write(
            f"  {self._color(score.classification.value, color)}: "
            f"{score.explanation}\n"
        )
        
        # Heuristic breakdown if requested
        if show_heuristics:
            self.output.write("\n  Breakdown:\n")
            bullet = "o" if not self.use_color else "•"
            for hr in score.heuristic_results:
                if hr.points > 0:
                    self.output.write(
                        f"    {bullet} {hr.heuristic_name}: {hr.points}/{hr.max_points}\n"
                    )
                    if hr.details:
                        self.output.write(f"      {Colors.DIM if self.use_color else ''}{hr.details}{Colors.RESET if self.use_color else ''}\n")
    
    def report_module(self, module_score: ModuleScore, show_heuristics: bool = False):
        """
        Report all functions in a module.
        
        Args:
            module_score: Module score to report.
            show_heuristics: Whether to show detailed heuristic breakdown.
        """
        # Filter functions
        functions = [
            fs for fs in module_score.function_scores
            if fs.normalized_score >= self.min_score
            and (not self.public_only or fs.is_public)
        ]
        
        if not functions:
            return
        
        # Module header
        file_icon = "[F] " if not self.use_color else "📁 "
        sep = "=" * 60
        self.output.write(
            f"\n{self._bold(sep)}\n"
            f"{self._color(file_icon, Colors.BLUE)}{module_score.filepath}\n"
            f"Average: {module_score.average_score:.1f}/100 | "
            f"Max: {module_score.max_score}/100 | "
            f"Functions: {len(functions)}\n"
        )
        
        # Sort by score descending
        for fs in sorted(functions, key=lambda x: x.normalized_score, reverse=True):
            self.report_function(fs, show_heuristics)
    
    def report_summary(self, summary: ScanSummary):
        """
        Report summary statistics.
        
        Args:
            summary: Scan summary to report.
        """
        sep = "=" * 60
        self.output.write(f"\n\n{self._bold(sep)}\n")
        self.output.write(f"{self._bold('SUMMARY')}\n")
        self.output.write(f"{sep}\n\n")
        
        self.output.write(f"  Files scanned:      {summary.total_files}\n")
        self.output.write(f"  Functions analyzed: {summary.total_functions}\n")
        self.output.write(f"  Hostile functions:  {summary.hostile_functions}\n")
        self.output.write(f"  Average score:      {summary.average_score:.1f}/100\n\n")
        
        self.output.write(f"  {self._bold('Classification Breakdown:')}\n")
        bar_char = "#" if not self.use_color else "█"
        for level in HostilityLevel:
            count = summary.classification_breakdown.get(level, 0)
            color = self.LEVEL_COLORS.get(level, Colors.WHITE)
            emoji = self._get_emoji(level)
            bar_length = int((count / max(summary.total_functions, 1)) * 30)
            bar = bar_char * bar_length
            self.output.write(
                f"    {self._color(emoji, color)} {level.value:30} "
                f"{self._color(bar, color)} {count}\n"
            )
        
        if summary.top_offenders:
            self.output.write(f"\n  {self._bold('Top Offenders:')}\n")
            for i, fs in enumerate(summary.top_offenders[:5], 1):
                color = self.LEVEL_COLORS.get(fs.classification, Colors.WHITE)
                self.output.write(
                    f"    {i}. {self._color(fs.function_name, color)} "
                    f"[{fs.normalized_score}] - {fs.explanation[:50]}...\n"
                )
        
        self.output.write("\n")
    
    def report_footer(self):
        """Print the report footer.

        Outputs a closing message reminding users that the tool detects
        patterns rather than intent.
        """
        if self.use_color:
            footer = """
────────────────────────────────────────────────────────────────
Remember: This tool detects patterns, not intent. 
Sometimes hostile-looking code is just under-documented.
Be kind to your fellow developers. Document your code.
────────────────────────────────────────────────────────────────
"""
        else:
            footer = """
----------------------------------------------------------------
Remember: This tool detects patterns, not intent. 
Sometimes hostile-looking code is just under-documented.
Be kind to your fellow developers. Document your code.
----------------------------------------------------------------
"""
        self.output.write(self._color(footer, Colors.DIM))


class JsonReporter:
    """
    Formats scan results as JSON output.
    
    Provides structured data for programmatic processing.
    """
    
    def __init__(
        self, 
        output: TextIO = sys.stdout,
        min_score: int = 0,
        public_only: bool = False,
        pretty: bool = True
    ):
        """
        Initialize the JSON reporter.
        
        Args:
            output: Output stream (defaults to stdout).
            min_score: Minimum score to include.
            public_only: Only include public functions.
            pretty: Pretty-print JSON output.
        """
        self.output = output
        self.min_score = min_score
        self.public_only = public_only
        self.pretty = pretty
    
    def report(
        self, 
        module_scores: List[ModuleScore], 
        summary: Optional[ScanSummary] = None
    ):
        """
        Output complete scan results as JSON.
        
        Args:
            module_scores: List of module scores.
            summary: Optional scan summary.
        """
        result = {
            "modules": []
        }
        
        for ms in module_scores:
            # Filter functions
            filtered_functions = [
                fs for fs in ms.function_scores
                if fs.normalized_score >= self.min_score
                and (not self.public_only or fs.is_public)
            ]
            
            if filtered_functions:
                module_data = ms.to_dict()
                module_data["functions"] = [fs.to_dict() for fs in filtered_functions]
                result["modules"].append(module_data)
        
        if summary:
            result["summary"] = summary.to_dict()
        
        if self.pretty:
            json.dump(result, self.output, indent=2)
        else:
            json.dump(result, self.output)
        
        self.output.write("\n")
