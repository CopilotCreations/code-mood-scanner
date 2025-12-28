# Suggestions for Future Improvements

This document outlines potential enhancements and features that could be added to improve the hostile code detector.

## High Priority Enhancements

### 1. Language Support Expansion

**Current State:** Python-only
**Suggestion:** Add support for other languages

- JavaScript/TypeScript (similar AST-based approach)
- Java (using tree-sitter or similar)
- Go, Rust, C#

**Implementation Notes:**
- Create language-specific scanners implementing a common interface
- Adapt heuristics for language-specific patterns
- Consider using tree-sitter for multi-language parsing

### 2. Configuration File Support

**Current State:** CLI flags only
**Suggestion:** Add `.hostilityrc.json` or `pyproject.toml` configuration

```json
{
  "min_score": 30,
  "public_only": true,
  "ignore_patterns": ["**/tests/**", "**/migrations/**"],
  "heuristics": {
    "magic_constants": {"enabled": true, "max_points": 5},
    "bare_raise_or_assert": {"enabled": true}
  }
}
```

### 3. Inline Suppression Comments

**Current State:** No way to suppress warnings
**Suggestion:** Add support for suppression comments

```python
def intentionally_terse():  # noqa: hostility
    raise Exception("x")  # Expected for protocol reasons

def specific_suppress():  # noqa: hostility[magic_constants]
    return 42
```

### 4. Watch Mode

**Current State:** Single-run analysis
**Suggestion:** Add `--watch` flag for continuous analysis

```bash
python run.py src/ --watch --min-score 50
```

Would re-analyze on file changes, useful during development.

## Medium Priority Enhancements

### 5. IDE Integration

**Suggestion:** Create plugins for popular editors

- **VS Code Extension**: Show inline hostility indicators
- **PyCharm Plugin**: Integrate with inspection system
- **Language Server Protocol**: Universal IDE support

### 6. Historical Tracking

**Suggestion:** Track hostility over time

```bash
python run.py src/ --track --database hostility.db
python run.py --trend-report
```

Would enable:
- Hostility trends over commits
- Identification of improving/degrading areas
- Team metrics and dashboards

### 7. Custom Heuristics Plugin System

**Current State:** Heuristics are hardcoded
**Suggestion:** Allow custom heuristic loading

```python
# .hostility/my_heuristic.py
from src.heuristics import BaseHeuristic

class MyCompanyHeuristic(BaseHeuristic):
    name = "company_specific"
    # ...
```

```bash
python run.py src/ --plugins .hostility/
```

### 8. Diff Mode

**Suggestion:** Analyze only changed files

```bash
python run.py --diff HEAD~1  # Changes since last commit
python run.py --diff main    # Changes from main branch
```

### 9. Auto-Fix Suggestions

**Current State:** Read-only analysis
**Suggestion:** Provide actionable fix suggestions

```
✗ validate_user [72/100]
  Suggested fixes:
  - Add docstring explaining exceptions
  - Improve error message: "bad" → "Invalid user ID format"
  - Add isinstance() validation for parameters
```

Would still be read-only but provide guidance.

## Lower Priority Enhancements

### 10. Machine Learning Classification

**Suggestion:** Train a model on labeled hostile/friendly code

Would enable:
- More nuanced pattern detection
- Learning from project-specific patterns
- Reduced false positives over time

### 11. Documentation Generation

**Suggestion:** Generate documentation from analysis

```bash
python run.py src/ --generate-docs docs/api-warnings.md
```

Would create Markdown documenting all functions with their hostility assessments and improvement suggestions.

### 12. Parallel Processing

**Current State:** Single-threaded
**Suggestion:** Add `--parallel` for large codebases

```bash
python run.py large-monorepo/ --parallel --workers 8
```

### 13. Remote Repository Scanning

**Suggestion:** Scan GitHub/GitLab repos directly

```bash
python run.py --github user/repo
python run.py --gitlab group/project
```

### 14. Team Leaderboard Mode

**Suggestion:** Gamify code quality

```bash
python run.py src/ --by-author --leaderboard
```

Would show which authors have the most/least hostile code (for friendly competition, not shaming).

### 15. API Service Mode

**Suggestion:** Run as a REST API

```bash
python run.py --serve --port 8080
```

```bash
curl -X POST http://localhost:8080/analyze \
  -H "Content-Type: application/json" \
  -d '{"code": "def foo(): raise Exception(\"x\")"}'
```

## Performance Improvements

### 16. Incremental Analysis

**Current State:** Full re-analysis each run
**Suggestion:** Cache analysis results

- Hash files and skip unchanged
- Store in `.hostility-cache/`
- Invalidate on heuristic changes

### 17. Memory Optimization

**Suggestion:** Streaming analysis for very large codebases

- Process files one at a time
- Write results incrementally
- Support pagination in output

## Community Features

### 18. Shared Rule Sets

**Suggestion:** Community-contributed heuristic packs

```bash
pip install hostility-django-rules
python run.py src/ --ruleset django
```

### 19. Integration with Code Review Tools

**Suggestion:** Post comments on PRs

- GitHub Actions integration
- GitLab CI integration
- Gerrit plugin

### 20. Benchmark Suite

**Suggestion:** Test against known hostile codebases

- Curated examples of hostile code
- Regression testing for heuristics
- Accuracy metrics

## Implementation Roadmap

### Phase 1 (Near-term)
1. Configuration file support
2. Inline suppression comments
3. Watch mode

### Phase 2 (Medium-term)
4. VS Code extension
5. Diff mode
6. Auto-fix suggestions

### Phase 3 (Long-term)
7. Multi-language support
8. Historical tracking
9. ML classification

---

## Contributing

If you'd like to implement any of these suggestions:

1. Open an issue to discuss the approach
2. Reference this document
3. Submit a PR with tests

All contributions welcome! Remember: make code that likes its users.
