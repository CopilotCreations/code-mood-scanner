#!/usr/bin/env python3
"""
This Code Does Not Like You - A hostile code detector.

Detects code that is hostile, unwelcoming, or punishing to users and developers.
This includes APIs that assume insider knowledge, fail loudly, or punish incorrect usage.

Usage:
    python run.py /path/to/repo [options]
    python this_code_does_not_like_you.py /path/to/repo [options]
"""

import argparse
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from src.scanner import Scanner
from src.scorer import Scorer
from src.reporter import ConsoleReporter, JsonReporter


def parse_args():
    """Parse command line arguments.

    Configures and parses command line arguments for the hostile code detector,
    including options for filtering, output format, and verbosity.

    Returns:
        argparse.Namespace: Parsed command line arguments with the following attributes:
            - path (str): Path to file or directory to scan.
            - min_score (int): Minimum hostility score threshold (0-100).
            - public_only (bool): Whether to analyze only public functions.
            - json (bool): Whether to output results as JSON.
            - summary (bool): Whether to show only summary statistics.
            - no_color (bool): Whether to disable colored output.
            - verbose (bool): Whether to show detailed heuristic breakdown.
    """
    parser = argparse.ArgumentParser(
        prog="this_code_does_not_like_you",
        description="Detect hostile, unwelcoming, or punishing code patterns.",
        epilog="Remember: Document your code. Be kind to future developers.",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "path",
        help="Path to file or directory to scan"
    )
    
    parser.add_argument(
        "--min-score",
        type=int,
        default=0,
        metavar="N",
        help="Only show functions with hostility score >= N (0-100)"
    )
    
    parser.add_argument(
        "--public-only",
        action="store_true",
        help="Only analyze public functions (exclude _private and __dunder)"
    )
    
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON"
    )
    
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Show only summary statistics"
    )
    
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable colored output"
    )
    
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Show detailed heuristic breakdown for each function"
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0"
    )
    
    return parser.parse_args()


def main():
    """Main entry point for the hostile code detector.

    Orchestrates the scanning, scoring, and reporting of hostile code patterns.
    Scans the specified path, scores each module for hostility, and outputs
    results via the configured reporter.

    Raises:
        SystemExit: Exits with code 1 if the path doesn't exist or scanning fails,
            code 2 if hostile functions are found, or code 0 on success.
    """
    args = parse_args()
    
    # Validate path
    path = Path(args.path)
    if not path.exists():
        print(f"Error: Path '{args.path}' does not exist.", file=sys.stderr)
        sys.exit(1)
    
    # Initialize components
    try:
        scanner = Scanner(args.path)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    
    scorer = Scorer()
    
    # Scan and score all modules
    module_scores = []
    for module_info in scanner.scan():
        module_score = scorer.score_module(module_info)
        module_scores.append(module_score)
    
    # Generate summary
    summary = scorer.generate_summary(module_scores, min_score=args.min_score)
    
    # Output results
    if args.json:
        reporter = JsonReporter(
            min_score=args.min_score,
            public_only=args.public_only
        )
        if args.summary:
            reporter.report([], summary)
        else:
            reporter.report(module_scores, summary)
    else:
        reporter = ConsoleReporter(
            use_color=not args.no_color,
            min_score=args.min_score,
            public_only=args.public_only
        )
        
        reporter.report_header()
        
        if not args.summary:
            for module_score in sorted(
                module_scores, 
                key=lambda x: x.max_score, 
                reverse=True
            ):
                reporter.report_module(module_score, show_heuristics=args.verbose)
        
        reporter.report_summary(summary)
        reporter.report_footer()
    
    # Exit with non-zero if hostile code found
    if summary.hostile_functions > 0:
        sys.exit(2)
    
    sys.exit(0)


if __name__ == "__main__":
    main()
