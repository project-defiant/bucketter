# Bucketter

A CLI tool to summarize parquet files in Google Cloud Storage buckets by directory.

## Features

- Lists all `.parquet` files in a GCS bucket
- Groups files by directory
- Calculates total size and file count per directory
- Outputs results in multiple formats: TSV, JSON, or YAML (auto-detected from file extension)
- Includes comprehensive metadata: query datetime, elapsed time, total size, and datasets path
- Supports flexible bucket and prefix specification
- Human-readable size formatting (binary units: KiB, MiB, GiB, TiB)

## Installation

This project uses [uv](https://github.com/astral-sh/uv) for dependency management.

```bash
# Install dependencies
uv sync

# Run the tool
uv run python main.py --help
```

## Authentication

This tool uses the Google Cloud Storage API and requires authentication. Make sure you have:

1. The `gcloud` CLI installed and authenticated:
   ```bash
   gcloud auth application-default login
   ```

2. Or set the `GOOGLE_APPLICATION_CREDENTIALS` environment variable:
   ```bash
   export GOOGLE_APPLICATION_CREDENTIALS="/path/to/service-account-key.json"
   ```

## Usage

### Basic usage

```bash
# Analyze entire bucket
uv run python main.py gs://my_bucket

# Or without gs:// prefix
uv run python main.py my_bucket
```

### With prefix

```bash
# Analyze files under a specific prefix
uv run python main.py gs://my_bucket --prefix datasets

# Or combine in the bucket path
uv run python main.py gs://my_bucket/datasets
```

### Custom output file

```bash
# TSV format (default)
uv run python main.py gs://my_bucket --output results.tsv

# JSON format
uv run python main.py gs://my_bucket --output results.json

# YAML format
uv run python main.py gs://my_bucket --output results.yaml
```

### Verbose mode

```bash
uv run python main.py gs://my_bucket --verbose
```

### Complete example

```bash
uv run python main.py gs://my_bucket --prefix datasets/prod --output summary.tsv --verbose
```

## Output Format

The tool automatically detects the output format based on the file extension:
- `.tsv` - Tab-separated values with metadata as comments (default)
- `.json` - JSON format with structured metadata and datasets
- `.yaml` or `.yml` - YAML format with structured metadata and datasets

### Metadata

All output formats include comprehensive metadata:
- **Query DateTime**: ISO format timestamp of when the query was executed
- **Datasets Path**: Full GCS bucket path that was analyzed
- **Total Parquet Files**: Total count of all parquet files found
- **Total Size (bytes)**: Total size of all files in bytes
- **Total Size (human)**: Human-readable total size (e.g., "5.00 GiB")
- **Query Elapsed Time**: Time taken to complete the query in seconds

### Dataset Fields

Each dataset entry contains:
- `dataset_name` - Name of the dataset (last directory component)
- `directory_path` - Full GCS path to the directory
- `file_count` - Number of parquet files in the directory
- `total_size_bytes` - Total size in bytes
- `total_size_human` - Human-readable size (e.g., "1.50 GiB")

### Example Outputs

Given a bucket structure:
```
gs://my_bucket/datasets/AA/1.parquet
gs://my_bucket/datasets/AA/2.parquet
gs://my_bucket/datasets/BB/1.parquet
```

#### TSV Format
```tsv
# Metadata
# Query DateTime: 2026-02-05T10:30:15.123456
# Datasets Path: gs://my_bucket/datasets
# Total Parquet Files: 3
# Total Size (bytes): 3072576
# Total Size (human): 3.00 MiB
# Query Elapsed Time: 2.34 seconds
#
dataset_name	directory_path              	file_count	total_size_bytes	total_size_human
AA          	gs://my_bucket/datasets/AA  	2         	2048576         	2.00 MiB
BB          	gs://my_bucket/datasets/BB  	1         	1024000         	1000.00 KiB
```

#### JSON Format
```json
{
  "metadata": {
    "query_datetime": "2026-02-05T10:30:15.123456",
    "datasets_path": "gs://my_bucket/datasets",
    "total_files": 3,
    "total_size_bytes": 3072576,
    "total_size_human": "3.00 MiB",
    "elapsed_time_seconds": 2.34
  },
  "datasets": [
    {
      "dataset_name": "AA",
      "directory_path": "gs://my_bucket/datasets/AA",
      "file_count": 2,
      "total_size_bytes": 2048576,
      "total_size_human": "2.00 MiB"
    },
    {
      "dataset_name": "BB",
      "directory_path": "gs://my_bucket/datasets/BB",
      "file_count": 1,
      "total_size_bytes": 1024000,
      "total_size_human": "1000.00 KiB"
    }
  ]
}
```

#### YAML Format
```yaml
metadata:
  query_datetime: '2026-02-05T10:30:15.123456'
  datasets_path: gs://my_bucket/datasets
  total_files: 3
  total_size_bytes: 3072576
  total_size_human: 3.00 MiB
  elapsed_time_seconds: 2.34
datasets:
- dataset_name: AA
  directory_path: gs://my_bucket/datasets/AA
  file_count: 2
  total_size_bytes: 2048576
  total_size_human: 2.00 MiB
- dataset_name: BB
  directory_path: gs://my_bucket/datasets/BB
  file_count: 1
  total_size_bytes: 1024000
  total_size_human: 1000.00 KiB
```

## Options

```
Arguments:
  bucket_name  GCS bucket name (e.g., my_bucket or gs://my_bucket)

Options:
  -p, --prefix TEXT    Prefix path within the bucket (e.g., datasets)
  -o, --output TEXT    Output TSV file path [default: summary.tsv]
  -v, --verbose        Show verbose output
  --help              Show this message and exit
```

## Example Use Cases

### 1. Audit entire bucket
```bash
uv run python main.py gs://data-lake --output audit.tsv
```

### 2. Check specific dataset hierarchy
```bash
uv run python main.py gs://data-lake --prefix datasets/production
```

### 3. Monitor data growth
```bash
# Run periodically and compare results
uv run python main.py gs://data-lake --output "summary_$(date +%Y%m%d).tsv"
```

## Development

### Project Structure

```text
bucketter/
├── main.py           # Main CLI application
├── test_main.py      # Test suite
├── pyproject.toml    # Project dependencies
└── README.md         # This file
```

### Dependencies

**Production:**
- `typer>=0.12.0` - CLI framework
- `google-cloud-storage>=2.14.0` - GCS client library
- `pyyaml>=6.0.0` - YAML parsing and generation

**Development:**
- `pytest>=8.0.0` - Testing framework
- `pytest-mock>=3.12.0` - Mocking library for pytest
- `ruff>=0.8.0` - Fast Python linter and formatter

### Linting and Formatting

```bash
# Run ruff linting
uv run ruff check .

# Auto-fix linting issues
uv run ruff check --fix .

# Format code
uv run ruff format .

# Check formatting without making changes
uv run ruff format --check .
```

### Running Tests

```bash
# Install dev dependencies
uv sync --dev

# Run all tests
uv run pytest

# Run with verbose output
uv run pytest -v

# Run specific test file
uv run pytest test_main.py -v

# Run with coverage
uv run pytest --cov=main --cov-report=term-missing
```

The test suite includes:
- Unit tests for bucket path parsing
- Tests for human-readable size formatting (binary units)
- Mocked GCS integration tests
- Tests for directory grouping and statistics

## License

MIT
