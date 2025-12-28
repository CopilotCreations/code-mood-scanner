# Usage Guide

## Installation

No installation required! This tool uses only Python standard library modules.

```bash
# Clone or download the project
git clone <repository-url>
cd code-mood-scanner

# Run directly
python run.py /path/to/code
# Or use the named script
python this_code_does_not_like_you.py /path/to/code
```

## Basic Usage

### Scan a Directory

```bash
python run.py /path/to/your/project
```

### Scan a Single File

```bash
python run.py /path/to/your/file.py
```

## Command Line Options

| Flag | Description |
|------|-------------|
| `--min-score N` | Only show functions with hostility score >= N (0-100) |
| `--public-only` | Only analyze public functions (exclude `_private` and `__dunder`) |
| `--json` | Output results as JSON for programmatic processing |
| `--summary` | Show only summary statistics, not individual functions |
| `--no-color` | Disable colored output |
| `-v, --verbose` | Show detailed heuristic breakdown for each function |
| `--version` | Show version number |
| `--help` | Show help message |

## Examples

### Find Only Hostile Code

```bash
# Show only functions with score >= 50
python run.py src/ --min-score 50
```

### Analyze Public API Only

```bash
# Focus on public-facing functions
python run.py src/ --public-only --min-score 30
```

### JSON Output for CI/CD

```bash
# Get structured output for automation
python run.py src/ --json > report.json
```

### Quick Summary

```bash
# Get a high-level overview
python run.py src/ --summary
```

### Detailed Analysis

```bash
# See exactly which heuristics flagged each function
python run.py src/ --verbose --min-score 20
```

## Understanding the Output

### Console Output

```
✗ validate_user [72/100]
  /path/to/auth.py:45
  Actively hostile: This function will throw an error and refuse to explain why.
```

**Elements:**
- `✗` - Classification emoji (see below)
- `validate_user` - Function name
- `[72/100]` - Hostility score
- File path and line number
- Classification and explanation

### Classification Emojis

| Emoji | Classification | Score Range |
|-------|---------------|-------------|
| ✓ | Friendly | 0-10 |
| → | Cold but fair | 11-30 |
| ? | Only works if you already know | 31-50 |
| ✗ | Actively hostile | 51-75 |
| ☠ | Punishing | 76-100 |

### JSON Output Structure

```json
{
  "modules": [
    {
      "file": "/path/to/module.py",
      "average_score": 35.5,
      "max_score": 72,
      "classification": "Only works if you already know",
      "functions": [
        {
          "function": "validate_user",
          "file": "/path/to/module.py",
          "line": 45,
          "end_line": 60,
          "is_public": true,
          "score": 72,
          "classification": "Actively hostile",
          "explanation": "This function will throw an error...",
          "heuristics": [
            {
              "name": "no_docstring_with_exception",
              "points": 20,
              "max_points": 20,
              "description": "Raises exceptions without documenting...",
              "details": "Raises: ValueError, KeyError"
            }
          ]
        }
      ]
    }
  ],
  "summary": {
    "total_files": 15,
    "total_functions": 87,
    "hostile_functions": 5,
    "average_score": 22.3,
    "classification_breakdown": {
      "Friendly": 45,
      "Cold but fair": 30,
      "Only works if you already know": 7,
      "Actively hostile": 4,
      "Punishing": 1
    },
    "top_offenders": [...]
  }
}
```

## CI/CD Integration

### GitHub Actions

```yaml
- name: Check for hostile code
  run: |
    python run.py src/ --min-score 50 --json > hostility-report.json
    # Fail if any actively hostile code found
    python -c "import json; data=json.load(open('hostility-report.json')); exit(1 if data['summary']['hostile_functions'] > 0 else 0)"
```

### Pre-commit Hook

```bash
#!/bin/bash
# .git/hooks/pre-commit

python run.py . --min-score 70 --summary --no-color
if [ $? -eq 2 ]; then
    echo "⚠️  Hostile code detected! Please review before committing."
    exit 1
fi
```

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success, no hostile code found |
| 1 | Error (invalid path, etc.) |
| 2 | Success, but hostile code detected |

## Best Practices

1. **Start with `--summary`** to get an overview before diving into details
2. **Use `--min-score 30`** to focus on meaningful issues
3. **Add `--public-only`** when reviewing API design
4. **Use `--json`** for CI/CD integration and tracking trends over time
5. **Use `--verbose`** when you want to understand why something was flagged

## Interpreting Results

### What Makes Code "Hostile"?

Code is considered hostile when it:
- Raises exceptions without explanation
- Uses cryptic error messages
- Has implicit preconditions
- Requires insider knowledge to use correctly
- Fails fast without guidance

### What This Tool Doesn't Do

- It doesn't evaluate code correctness
- It doesn't execute any code
- It doesn't modify any files
- It doesn't shame developers (just identifies patterns)

### False Positives

Some patterns flagged as hostile may be intentional:
- Assert statements in test code
- Internal helper functions
- Performance-critical code with minimal validation

Use `--public-only` and `--min-score` to focus on what matters most.
