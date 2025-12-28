# This Code Does Not Like You

A static analysis tool that detects hostile, unwelcoming, or punishing code patterns in Python projects.

> *"This function will throw an error and refuse to explain why."*

## What is "Hostile Code"?

Code is hostile when it:
- Raises exceptions without explanation
- Uses cryptic error messages
- Has implicit preconditions that callers must guess
- Requires insider knowledge to use correctly
- Fails fast without guidance

This tool helps identify these patterns so you can make your code more welcoming.

## Quick Start

```bash
# Scan a project
python run.py /path/to/your/project

# Scan with JSON output
python run.py /path/to/project --json

# Focus on serious issues only
python run.py /path/to/project --min-score 50 --public-only
```

## Features

- **Static Analysis Only**: Uses AST and token analysis, never executes code
- **Deterministic**: Same input always produces the same output
- **No Dependencies**: Python standard library only
- **Humorous Output**: Funny but respectful descriptions
- **Multiple Output Formats**: Console (with colors) and JSON
- **Filtering**: By score, visibility, and more

## Classification Levels

| Level | Score | Description |
|-------|-------|-------------|
| ✓ Friendly | 0-10 | Well-documented, user-friendly |
| → Cold but fair | 11-30 | Professional but not welcoming |
| ? Only works if you know | 31-50 | Requires insider knowledge |
| ✗ Actively hostile | 51-75 | Discourages usage |
| ☠ Punishing | 76-100 | Actively harmful to callers |

## Heuristics

The tool checks for:
- Functions that raise exceptions but have no docstring
- Bare `raise` or `assert` statements used for validation
- Error messages shorter than 20 characters
- Public functions with no input validation
- Many exit paths with unpredictable behavior
- Comments like "you should never reach here" or "don't touch this"
- Magic constants that gate behavior
- Silent reliance on global state
- Complex functions with undocumented preconditions

## Command Line Options

```
usage: this_code_does_not_like_you [-h] [--min-score N] [--public-only]
                                    [--json] [--summary] [--no-color]
                                    [-v] [--version]
                                    path

Options:
  --min-score N    Only show functions with score >= N (0-100)
  --public-only    Only analyze public functions
  --json           Output as JSON
  --summary        Show only summary statistics
  --no-color       Disable colored output
  -v, --verbose    Show heuristic breakdown
  --version        Show version
```

## Example Output

```
╔════════════════════════════════════════════════════════════════╗
║           THIS CODE DOES NOT LIKE YOU                          ║
║           Hostile Code Detector v1.0                           ║
╚════════════════════════════════════════════════════════════════╝

════════════════════════════════════════════════════════════
📁 /path/to/auth.py
Average: 45.2/100 | Max: 72/100 | Functions: 5

✗ validate_user [72/100]
  /path/to/auth.py:45
  Actively hostile: This function will throw an error and refuse to explain why.

? parse_token [38/100]
  /path/to/auth.py:12
  Only works if you already know: Works great if you already know how it works.

════════════════════════════════════════════════════════════
SUMMARY
════════════════════════════════════════════════════════════

  Files scanned:      15
  Functions analyzed: 87
  Hostile functions:  5
  Average score:      22.3/100
```

## Project Structure

```
code-mood-scanner/
├── run.py                    # Application entry point
├── this_code_does_not_like_you.py  # Alias entry point
├── requirements.txt          # Dependencies (stdlib only)
├── requirements-dev.txt      # Development dependencies
├── .gitignore
├── .github/workflows/        # CI/CD pipeline
│   └── ci.yml
├── src/                      # Source code
│   ├── __init__.py
│   ├── scanner.py           # File discovery and AST parsing
│   ├── heuristics.py        # Hostility detection rules
│   ├── scorer.py            # Score calculation and classification
│   └── reporter.py          # Output formatting
├── tests/                    # Test suite
│   ├── test_scanner.py
│   ├── test_heuristics.py
│   ├── test_scorer.py
│   ├── test_reporter.py
│   └── test_integration.py
└── docs/                     # Documentation
    ├── ARCHITECTURE.md       # Technical architecture
    ├── USAGE.md              # User guide
    └── SUGGESTIONS.md        # Future improvements
```

## Running Tests

```bash
# Install test dependencies
pip install -r requirements-dev.txt

# Run tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=src --cov-report=term-missing
```

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success, no hostile code |
| 1 | Error (invalid path, etc.) |
| 2 | Success, hostile code found |

## Philosophy

This tool is designed to be:
- **Funny**: The output should make you smile
- **Accurate**: Patterns should be truly indicative of hostility
- **Relatable**: Every developer has encountered this kind of code
- **Not Shaming**: We identify patterns, not developers

Remember: Sometimes hostile-looking code is just under-documented. Be kind to your fellow developers.

## License

MIT

## Contributing

Contributions welcome! See `docs/SUGGESTIONS.md` for ideas.

---

*"Document your code. Be kind to future developers."*
