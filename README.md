# Documentation Scraper

A Python CLI tool for downloading documentation from websites and converting it to markdown format.

## Features

- Downloads HTML content from specified URLs
- Converts HTML to markdown automatically
- Supports glob patterns in URLs (e.g., `https://example.com/docs/*.html`)
- Organizes output by domain and path structure
- Respects robots.txt (basic implementation)

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

1. Create a YAML configuration file (see `config.example.yaml` for reference):
```yaml
urls:
  - https://example.com/docs/page1.html
  - https://example.com/docs/*.html
  - https://docs.example.com/api/**/*.html
```

2. Run the scraper:
```bash
python scraper.py config.yaml
```

3. Specify a custom output directory:
```bash
python scraper.py config.yaml -o my_output
```

## Configuration File Format

The YAML config file must contain a `urls` key with a list of URLs:

```yaml
urls:
  - https://example.com/page1.html
  - https://example.com/page2.html
  - https://example.com/docs/*.html  # Glob pattern
```

### Glob Patterns

The scraper supports glob patterns in URLs:
- `*` matches any characters except `/` in a single path segment
- `**` matches any characters including `/` across multiple path segments

Examples:
- `https://example.com/docs/*.html` - matches all HTML files in the docs directory
- `https://example.com/docs/**/*.html` - matches all HTML files in docs and subdirectories

## Output

The scraper creates an output directory structure that mirrors the URL structure:
```
output/
  example.com/
    page1.html.md
    docs/
      page2.html.md
```

## Testing

Run the test suite using pytest:

```bash
# Install dev dependencies (includes pytest)
uv sync --group dev

# Run all tests
uv run pytest

# Run with verbose output
uv run pytest -v

# Run a specific test file
uv run pytest tests/test_scraper.py
```

The test suite includes:
- Unit tests for the `DocumentationScraper` class
- Tests for glob pattern expansion
- Tests for HTML to markdown conversion
- Tests for error handling
- CLI interface tests

All tests use mocking to avoid actual network requests.

## Requirements

- Python 3.12+
- beautifulsoup4
- pyyaml
- markdownify
- requests

