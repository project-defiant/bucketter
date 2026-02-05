"""CLI tool to summarize parquet files in GCS buckets by directory."""

from collections import defaultdict
from pathlib import Path

import typer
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
        # Get directory statistics
        stats = get_directory_stats(bucket_name, prefix or "")

        if not stats:
            typer.echo("No parquet files found in the specified bucket path.")
            return

        # Prepare output data
        lines = ["dataset_name\tdirectory_path\tfile_count\ttotal_size_bytes\ttotal_size_human\n"]

        for directory, data in sorted(stats.items()):
            # Extract dataset name (last part of directory)
            dataset_name = Path(directory).name

            # Create full GCS path
            full_path = f"gs://{bucket_name}/{directory}"

            lines.append(
                f"{dataset_name}\t{full_path}\t{data['count']}\t"
                f"{data['total_size']}\t{format_size(data['total_size'])}\n"
            )

            if verbose:
                typer.echo(
                    f"  {dataset_name}: {data['count']} files, {format_size(data['total_size'])}"
                )

        # Write to file
        with open(output, "w") as f:
            f.writelines(lines)

        typer.echo(f"\nSummary written to: {output}")
        typer.echo(f"Total directories: {len(stats)}")
        typer.echo(f"Total parquet files: {sum(s['count'] for s in stats.values())}")
        typer.echo(f"Total size: {format_size(sum(s['total_size'] for s in stats.values()))}")

    except Exception as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(1) from e


def main():
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
