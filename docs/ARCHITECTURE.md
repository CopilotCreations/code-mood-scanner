# Architecture Documentation

## Overview

**This Code Does Not Like You** is a static analysis tool that detects hostile, unwelcoming, or punishing code patterns in Python projects. The tool is designed to be read-only, deterministic, and modular.

## Design Principles

1. **Read-Only**: The tool never modifies any files it analyzes
2. **Deterministic**: Same input always produces the same output
3. **Modular**: Clear separation of concerns between components
4. **Stdlib Only**: No external dependencies for core functionality
5. **Humorous but Respectful**: Output is entertaining but not shaming

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                           CLI Entry Point                        │
│                         (run.py / main)                          │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                           Scanner                                │
│                        (scanner.py)                              │
│  • File discovery                                                │
│  • AST parsing                                                   │
│  • Token extraction                                              │
│  • FunctionInfo / ModuleInfo / ClassInfo creation                │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                          Heuristics                              │
│                       (heuristics.py)                            │
│  • Individual detection rules                                    │
│  • Point assignment                                              │
│  • Pattern matching                                              │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                           Scorer                                 │
│                         (scorer.py)                              │
│  • Aggregate heuristic results                                   │
│  • Normalize scores (0-100)                                      │
│  • Classify hostility levels                                     │
│  • Generate explanations                                         │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                          Reporter                                │
│                        (reporter.py)                             │
│  • Console output (colored, formatted)                           │
│  • JSON output (structured data)                                 │
│  • Filtering and summarization                                   │
└─────────────────────────────────────────────────────────────────┘
```

## Component Details

### Scanner (`src/scanner.py`)

The scanner is responsible for discovering Python files and extracting structured information using Python's `ast` and `tokenize` modules.

**Key Classes:**
- `Scanner`: Main scanning orchestrator
- `FunctionInfo`: Data class for function metadata
- `ModuleInfo`: Data class for module-level information
- `ClassInfo`: Data class for class information

**Key Features:**
- Recursive directory traversal with smart filtering
- Ignores common non-source directories (venv, __pycache__, etc.)
- Extracts docstrings, raise statements, asserts, returns
- Tracks validation patterns and magic constants
- Handles syntax errors gracefully

### Heuristics (`src/heuristics.py`)

Each heuristic encapsulates a specific pattern that indicates hostile code. Heuristics are independent and composable.

**Base Class:** `BaseHeuristic`
- `name`: Unique identifier
- `max_points`: Maximum points this heuristic can assign
- `evaluate(func)`: Returns a `HeuristicResult`

**Implemented Heuristics:**

| Heuristic | Max Points | Description |
|-----------|------------|-------------|
| `NoDocstringWithException` | 20 | Raises exceptions without documentation |
| `BareRaiseOrAssert` | 15 | Uses bare raise or generic Exception |
| `ShortErrorMessages` | 15 | Error messages < 20 characters |
| `PublicFunctionNoValidation` | 15 | Public API without input validation |
| `MultipleExitPaths` | 10 | Many return/raise exit points |
| `HostileComments` | 15 | "don't touch", "magic", etc. |
| `MagicConstants` | 10 | Unexplained magic numbers |
| `GlobalStateDependency` | 15 | Silent reliance on global state |
| `ImplicitPreconditions` | 15 | Complex functions with undocumented requirements |

### Scorer (`src/scorer.py`)

The scorer aggregates heuristic results and classifies functions.

**Classification Levels:**

| Level | Score Range | Description |
|-------|-------------|-------------|
| Friendly | 0-10 | Well-documented, user-friendly |
| Cold but fair | 11-30 | Professional but not welcoming |
| Only works if you know | 31-50 | Requires insider knowledge |
| Actively hostile | 51-75 | Discourages usage |
| Punishing | 76-100 | Actively harmful to callers |

**Key Features:**
- Normalizes raw scores to 0-100 scale
- Generates humorous but respectful explanations
- Produces module-level and summary statistics

### Reporter (`src/reporter.py`)

Handles all output formatting for both console and JSON modes.

**Console Reporter:**
- Color-coded output based on hostility level
- Progress indicators and emojis
- Heuristic breakdown (verbose mode)
- Summary statistics with visual bars

**JSON Reporter:**
- Structured output for programmatic processing
- Includes heuristic breakdown
- Supports filtering by score and visibility

## Data Flow

```
1. CLI parses arguments
2. Scanner discovers files → yields ModuleInfo
3. For each module:
   a. For each function/method:
      i. Each heuristic evaluates → HeuristicResult
      ii. Scorer aggregates → FunctionScore
   b. Scorer aggregates → ModuleScore
4. Scorer generates → ScanSummary
5. Reporter formats output
```

## Extension Points

### Adding a New Heuristic

1. Create a new class in `heuristics.py` extending `BaseHeuristic`
2. Implement the `evaluate(func)` method
3. Add to `get_all_heuristics()` list
4. Add tests in `tests/test_heuristics.py`

Example:
```python
class MyNewHeuristic(BaseHeuristic):
    name = "my_new_heuristic"
    max_points = 10
    
    def evaluate(self, func: FunctionInfo) -> HeuristicResult:
        points = 0
        # Detection logic here
        return HeuristicResult(
            heuristic_name=self.name,
            points=points,
            max_points=self.max_points,
            description="What this heuristic detects"
        )
```

### Adding a New Output Format

1. Create a new reporter class in `reporter.py`
2. Implement the reporting methods
3. Add CLI flag in `run.py`

## Thread Safety

The tool is designed for single-threaded operation. Each component maintains no shared mutable state between analyses, making it safe for sequential processing but not concurrent.

## Error Handling

- Syntax errors in scanned files are caught and logged; the file is skipped
- Unicode errors are handled gracefully
- Invalid paths produce clear error messages with guidance

## Performance Considerations

- Lazy file discovery using generators
- Single-pass AST analysis
- Minimal memory footprint (processes one module at a time)
- O(n) complexity where n is total lines of code
