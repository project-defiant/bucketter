"""CLI tool to summarize parquet files in GCS buckets by directory."""

import json
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import typer
import yaml
from google.cloud import storage

app = typer.Typer(help="Summarize parquet files in GCS buckets by directory")


def parse_bucket_path(bucket_path: str) -> tuple[str, str]:
    """Parse GCS bucket path into bucket name and prefix.

    Args:
        bucket_path: GCS path like 'gs://my_bucket' or 'gs://my_bucket/datasets'

    Returns:
        Tuple of (bucket_name, prefix)
    """
    if not bucket_path.startswith("gs://"):
        raise ValueError("Bucket path must start with 'gs://'")

    path = bucket_path.removeprefix("gs://")
    parts = path.split("/", 1)
    bucket_name = parts[0]
    prefix = parts[1] if len(parts) > 1 else ""

    return bucket_name, prefix


def get_directory_stats(bucket_name: str, prefix: str = "") -> dict[str, dict]:
    """List parquet files in bucket and calculate directory statistics.

    Args:
        bucket_name: GCS bucket name (without gs:// prefix)
        prefix: Optional prefix path within the bucket

    Returns:
        Dictionary mapping directory paths to stats (count, total_size)
    """
    # Initialize GCS client
    client = storage.Client()
    bucket = client.bucket(bucket_name)

    # List all blobs with the prefix
    blobs = bucket.list_blobs(prefix=prefix)

    # Group by directory
    directory_stats = defaultdict(lambda: {"count": 0, "total_size": 0, "files": []})

    for blob in blobs:
        # Only process .parquet files
        if not blob.name.endswith(".parquet"):
            continue

        # Get the directory (parent path)
        blob_path = Path(blob.name)
        directory = str(blob_path.parent)

        # Update stats
        directory_stats[directory]["count"] += 1
        directory_stats[directory]["total_size"] += blob.size
        directory_stats[directory]["files"].append(blob.name)

    return directory_stats


def format_size(size_bytes: int) -> str:
    """Format size in bytes to human-readable format using binary units.

    Args:
        size_bytes: Size in bytes

    Returns:
        Human-readable size string (e.g., "1.50 GiB")
    """
    for unit in ["B", "KiB", "MiB", "GiB", "TiB"]:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PiB"


def write_output(
    output_path: str,
    stats: dict,
    metadata: dict,
    bucket_name: str,
) -> None:
    """Write output in the appropriate format based on file extension.

    Args:
        output_path: Path to output file
        stats: Directory statistics
        metadata: Metadata dictionary with query info
        bucket_name: GCS bucket name
    """
    output_file = Path(output_path)
    extension = output_file.suffix.lower()

    # Prepare dataset entries
    datasets = []
    for directory, data in sorted(stats.items()):
        dataset_name = Path(directory).name
        full_path = f"gs://{bucket_name}/{directory}"
        datasets.append({
            "dataset_name": dataset_name,
            "directory_path": full_path,
            "file_count": data["count"],
            "total_size_bytes": data["total_size"],
            "total_size_human": format_size(data["total_size"]),
        })

    if extension == ".json":
        # Write as JSON
        output_data = {
            "metadata": metadata,
            "datasets": datasets,
        }
        with open(output_path, "w") as f:
            json.dump(output_data, f, indent=2)

    elif extension in [".yaml", ".yml"]:
        # Write as YAML
        output_data = {
            "metadata": metadata,
            "datasets": datasets,
        }
        with open(output_path, "w") as f:
            yaml.dump(output_data, f, default_flow_style=False, sort_keys=False)

    else:
        # Default to TSV format with metadata as comments
        lines = [
            "# Metadata\n",
            f"# Query DateTime: {metadata['query_datetime']}\n",
            f"# Datasets Path: {metadata['datasets_path']}\n",
            f"# Total Parquet Files: {metadata['total_files']}\n",
            f"# Total Size (bytes): {metadata['total_size_bytes']}\n",
            f"# Total Size (human): {metadata['total_size_human']}\n",
            f"# Query Elapsed Time: {metadata['elapsed_time_seconds']:.2f} seconds\n",
            "#\n",
            "dataset_name\tdirectory_path\tfile_count\ttotal_size_bytes\ttotal_size_human\n",
        ]

        for dataset in datasets:
            lines.append(
                f"{dataset['dataset_name']}\t{dataset['directory_path']}\t"
                f"{dataset['file_count']}\t{dataset['total_size_bytes']}\t"
                f"{dataset['total_size_human']}\n"
            )

        with open(output_path, "w") as f:
            f.writelines(lines)


@app.command()
def summarize(
    bucket_name: str = typer.Argument(
        ..., help="GCS bucket name (e.g., my_bucket or gs://my_bucket)"
    ),
    prefix: str | None = typer.Option(
        None, "--prefix", "-p", help="Prefix path within the bucket (e.g., datasets)"
    ),
    output: str | None = typer.Option("summary.tsv", "--output", "-o", help="Output TSV file path"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show verbose output"),
) -> None:
    """Summarize parquet files in GCS bucket by directory.

    Lists all parquet files in the specified GCS bucket and creates a TSV summary
    with dataset name, path, file count, and total size per directory.

    Examples:
        bucketter gs://my_bucket
        bucketter my_bucket --prefix datasets
        bucketter gs://my_bucket/datasets -o results.tsv
    """
    # Parse bucket name if gs:// prefix is provided
    if bucket_name.startswith("gs://"):
        parsed_bucket, parsed_prefix = parse_bucket_path(bucket_name)
        bucket_name = parsed_bucket
        # If prefix was in bucket_name, use it unless --prefix was explicitly set
        if parsed_prefix and prefix is None:
            prefix = parsed_prefix

    # Ensure prefix doesn't start or end with /
    if prefix:
        prefix = prefix.strip("/")

    bucket_path = f"gs://{bucket_name}/{prefix}" if prefix else f"gs://{bucket_name}"
    typer.echo(f"Analyzing bucket: {bucket_path}")

    try:
        # Record start time
        start_time = time.time()
        query_datetime = datetime.now()

        # Get directory statistics
        stats = get_directory_stats(bucket_name, prefix or "")

        # Calculate elapsed time
        elapsed_time = time.time() - start_time

        if not stats:
            typer.echo("No parquet files found in the specified bucket path.")
            return

        # Calculate total stats
        total_files = sum(s["count"] for s in stats.values())
        total_size = sum(s["total_size"] for s in stats.values())

        # Prepare metadata
        metadata = {
            "query_datetime": query_datetime.isoformat(),
            "datasets_path": bucket_path,
            "total_files": total_files,
            "total_size_bytes": total_size,
            "total_size_human": format_size(total_size),
            "elapsed_time_seconds": elapsed_time,
        }

        # Display verbose output if requested
        if verbose:
            for directory, data in sorted(stats.items()):
                dataset_name = Path(directory).name
                typer.echo(
                    f"  {dataset_name}: {data['count']} files, {format_size(data['total_size'])}"
                )

        # Write output in the appropriate format
        write_output(output, stats, metadata, bucket_name)

        typer.echo(f"\nSummary written to: {output}")
        typer.echo(f"Total directories: {len(stats)}")
        typer.echo(f"Total parquet files: {total_files}")
        typer.echo(f"Total size: {format_size(total_size)}")
        typer.echo(f"Query completed in {elapsed_time:.2f} seconds")

    except Exception as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(1) from e


def main():
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
