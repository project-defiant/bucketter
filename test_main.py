"""Tests for the bucketter CLI tool."""

from unittest.mock import Mock

import pytest

from main import format_size, get_directory_stats, parse_bucket_path


class TestParseBucketPath:
    """Test the parse_bucket_path function."""

    def test_bucket_only(self):
        """Test parsing bucket name without prefix."""
        bucket_name, prefix = parse_bucket_path("gs://my_bucket")
        assert bucket_name == "my_bucket"
        assert prefix == ""

    def test_bucket_with_prefix(self):
        """Test parsing bucket name with single-level prefix."""
        bucket_name, prefix = parse_bucket_path("gs://my_bucket/datasets")
        assert bucket_name == "my_bucket"
        assert prefix == "datasets"

    def test_bucket_with_nested_prefix(self):
        """Test parsing bucket name with multi-level prefix."""
        bucket_name, prefix = parse_bucket_path("gs://my_bucket/datasets/production")
        assert bucket_name == "my_bucket"
        assert prefix == "datasets/production"

    def test_invalid_path_without_gs_prefix(self):
        """Test that invalid paths raise ValueError."""
        with pytest.raises(ValueError, match="must start with 'gs://'"):
            parse_bucket_path("my_bucket/datasets")


class TestFormatSize:
    """Test the format_size function."""

    def test_bytes(self):
        """Test formatting bytes."""
        assert format_size(500) == "500.00 B"

    def test_kibibytes(self):
        """Test formatting KiB."""
        assert format_size(1024) == "1.00 KiB"
        assert format_size(1536) == "1.50 KiB"

    def test_mebibytes(self):
        """Test formatting MiB."""
        assert format_size(1024 * 1024) == "1.00 MiB"
        assert format_size(1024 * 1024 * 2.5) == "2.50 MiB"

    def test_gibibytes(self):
        """Test formatting GiB."""
        assert format_size(1024 * 1024 * 1024) == "1.00 GiB"
        assert format_size(1024 * 1024 * 1024 * 5.25) == "5.25 GiB"

    def test_tebibytes(self):
        """Test formatting TiB."""
        assert format_size(1024 * 1024 * 1024 * 1024) == "1.00 TiB"

    def test_pebibytes(self):
        """Test formatting PiB."""
        assert format_size(1024 * 1024 * 1024 * 1024 * 1024) == "1.00 PiB"

    def test_zero(self):
        """Test formatting zero bytes."""
        assert format_size(0) == "0.00 B"


class TestGetDirectoryStats:
    """Test the get_directory_stats function with mocked GCS."""

    def test_no_parquet_files(self, mocker):
        """Test when bucket has no parquet files."""
        # Mock the storage client
        mock_client = mocker.patch("main.storage.Client")
        mock_bucket = Mock()
        mock_client.return_value.bucket.return_value = mock_bucket

        # Mock empty blob list
        mock_bucket.list_blobs.return_value = []

        stats = get_directory_stats("test_bucket", "")

        assert len(stats) == 0
        mock_client.return_value.bucket.assert_called_once_with("test_bucket")
        mock_bucket.list_blobs.assert_called_once_with(prefix="")

    def test_single_directory_with_parquet_files(self, mocker):
        """Test single directory with multiple parquet files."""
        # Mock the storage client
        mock_client = mocker.patch("main.storage.Client")
        mock_bucket = Mock()
        mock_client.return_value.bucket.return_value = mock_bucket

        # Create mock blobs
        blob1 = Mock()
        blob1.name = "datasets/AA/1.parquet"
        blob1.size = 1024

        blob2 = Mock()
        blob2.name = "datasets/AA/2.parquet"
        blob2.size = 2048

        mock_bucket.list_blobs.return_value = [blob1, blob2]

        stats = get_directory_stats("test_bucket", "datasets")

        assert len(stats) == 1
        assert "datasets/AA" in stats
        assert stats["datasets/AA"]["count"] == 2
        assert stats["datasets/AA"]["total_size"] == 3072
        assert "1.parquet" in stats["datasets/AA"]["files"][0]
        assert "2.parquet" in stats["datasets/AA"]["files"][1]

    def test_multiple_directories(self, mocker):
        """Test multiple directories with parquet files."""
        # Mock the storage client
        mock_client = mocker.patch("main.storage.Client")
        mock_bucket = Mock()
        mock_client.return_value.bucket.return_value = mock_bucket

        # Create mock blobs
        blob1 = Mock()
        blob1.name = "datasets/AA/1.parquet"
        blob1.size = 1000

        blob2 = Mock()
        blob2.name = "datasets/AA/2.parquet"
        blob2.size = 2000

        blob3 = Mock()
        blob3.name = "datasets/BB/1.parquet"
        blob3.size = 1500

        blob4 = Mock()
        blob4.name = "datasets/CC/1.parquet"
        blob4.size = 3000

        mock_bucket.list_blobs.return_value = [blob1, blob2, blob3, blob4]

        stats = get_directory_stats("test_bucket", "datasets")

        assert len(stats) == 3
        assert stats["datasets/AA"]["count"] == 2
        assert stats["datasets/AA"]["total_size"] == 3000
        assert stats["datasets/BB"]["count"] == 1
        assert stats["datasets/BB"]["total_size"] == 1500
        assert stats["datasets/CC"]["count"] == 1
        assert stats["datasets/CC"]["total_size"] == 3000

    def test_ignores_non_parquet_files(self, mocker):
        """Test that non-parquet files are ignored."""
        # Mock the storage client
        mock_client = mocker.patch("main.storage.Client")
        mock_bucket = Mock()
        mock_client.return_value.bucket.return_value = mock_bucket

        # Create mock blobs with various file types
        blob1 = Mock()
        blob1.name = "datasets/AA/1.parquet"
        blob1.size = 1000

        blob2 = Mock()
        blob2.name = "datasets/AA/data.csv"
        blob2.size = 2000

        blob3 = Mock()
        blob3.name = "datasets/AA/README.md"
        blob3.size = 500

        blob4 = Mock()
        blob4.name = "datasets/BB/2.parquet"
        blob4.size = 1500

        mock_bucket.list_blobs.return_value = [blob1, blob2, blob3, blob4]

        stats = get_directory_stats("test_bucket", "datasets")

        assert len(stats) == 2
        assert stats["datasets/AA"]["count"] == 1
        assert stats["datasets/AA"]["total_size"] == 1000
        assert stats["datasets/BB"]["count"] == 1
        assert stats["datasets/BB"]["total_size"] == 1500

    def test_nested_directories(self, mocker):
        """Test deeply nested directory structures."""
        # Mock the storage client
        mock_client = mocker.patch("main.storage.Client")
        mock_bucket = Mock()
        mock_client.return_value.bucket.return_value = mock_bucket

        # Create mock blobs with nested paths
        blob1 = Mock()
        blob1.name = "data/prod/2024/01/dataset1.parquet"
        blob1.size = 1000

        blob2 = Mock()
        blob2.name = "data/prod/2024/01/dataset2.parquet"
        blob2.size = 2000

        blob3 = Mock()
        blob3.name = "data/prod/2024/02/dataset1.parquet"
        blob3.size = 1500

        mock_bucket.list_blobs.return_value = [blob1, blob2, blob3]

        stats = get_directory_stats("test_bucket", "data/prod")

        assert len(stats) == 2
        assert stats["data/prod/2024/01"]["count"] == 2
        assert stats["data/prod/2024/01"]["total_size"] == 3000
        assert stats["data/prod/2024/02"]["count"] == 1
        assert stats["data/prod/2024/02"]["total_size"] == 1500

    def test_with_prefix(self, mocker):
        """Test that prefix is correctly passed to list_blobs."""
        # Mock the storage client
        mock_client = mocker.patch("main.storage.Client")
        mock_bucket = Mock()
        mock_client.return_value.bucket.return_value = mock_bucket
        mock_bucket.list_blobs.return_value = []

        get_directory_stats("test_bucket", "datasets/production")

        mock_bucket.list_blobs.assert_called_once_with(prefix="datasets/production")
