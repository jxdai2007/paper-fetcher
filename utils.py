"""Utility functions for logging, progress tracking, and error handling."""
import time
import logging
from datetime import datetime, timedelta
from functools import wraps
from typing import Callable, Any
from tqdm import tqdm


# ============================================================================
# Logging Setup
# ============================================================================

def setup_logging(verbose: bool = False):
    """Configure logging for the application.

    Args:
        verbose: If True, set DEBUG level; otherwise INFO
    """
    level = logging.DEBUG if verbose else logging.INFO

    # Configure root logger
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Create file handler for persistent logs
    file_handler = logging.FileHandler('paper_scanner.log')
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    file_handler.setFormatter(file_formatter)

    # Add file handler to root logger
    logging.getLogger().addHandler(file_handler)


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance.

    Args:
        name: Logger name (usually __name__)

    Returns:
        Logger instance
    """
    return logging.getLogger(name)


# ============================================================================
# Retry Decorator
# ============================================================================

def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exceptions: tuple = (Exception,)
):
    """Decorator for retrying functions with exponential backoff.

    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        exceptions: Tuple of exceptions to catch and retry

    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            logger = get_logger(func.__module__)

            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    if attempt == max_retries - 1:
                        logger.error(f"{func.__name__} failed after {max_retries} attempts: {e}")
                        raise

                    delay = min(base_delay * (2 ** attempt), max_delay)
                    logger.warning(
                        f"{func.__name__} failed (attempt {attempt + 1}/{max_retries}): {e}. "
                        f"Retrying in {delay:.1f}s..."
                    )
                    time.sleep(delay)

            return None  # Should never reach here

        return wrapper
    return decorator


# ============================================================================
# Progress Tracking
# ============================================================================

class ProgressTracker:
    """Wrapper around tqdm for consistent progress tracking."""

    def __init__(self, total: int, description: str = "Processing"):
        """Initialize progress tracker.

        Args:
            total: Total number of items to process
            description: Description to display
        """
        self.total = total
        self.description = description
        self.pbar = tqdm(
            total=total,
            desc=description,
            unit="papers",
            ncols=100
        )

    def update(self, n: int = 1):
        """Update progress by n steps.

        Args:
            n: Number of steps to advance
        """
        self.pbar.update(n)

    def set_postfix(self, **kwargs):
        """Update postfix information (e.g., current paper title).

        Args:
            **kwargs: Key-value pairs to display
        """
        self.pbar.set_postfix(**kwargs)

    def close(self):
        """Close the progress bar."""
        self.pbar.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


# ============================================================================
# Date Helpers
# ============================================================================

def parse_arxiv_date(date_str: str) -> datetime:
    """Parse arXiv date string to datetime.

    Args:
        date_str: Date string from arXiv

    Returns:
        Parsed datetime object
    """
    # arXiv dates are typically in ISO format
    try:
        return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
    except (ValueError, AttributeError):
        # Fallback to current time if parsing fails
        logger = get_logger(__name__)
        logger.warning(f"Failed to parse date: {date_str}, using current time")
        return datetime.utcnow()


def get_date_range(months_back: int) -> tuple[datetime, datetime]:
    """Calculate date range for arXiv query.

    Args:
        months_back: Number of months to look back

    Returns:
        Tuple of (start_date, end_date)
    """
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=months_back * 30)  # Approximate
    return start_date, end_date


def is_novel_paper(pub_date: datetime) -> bool:
    """Check if paper is novel (2023-2024).

    Args:
        pub_date: Publication date

    Returns:
        True if published in 2023-2024
    """
    if isinstance(pub_date, str):
        pub_date = parse_arxiv_date(pub_date)
    return pub_date.year in [2023, 2024, 2025]


def is_established_paper(pub_date: datetime) -> bool:
    """Check if paper is established (2015-2020).

    Args:
        pub_date: Publication date

    Returns:
        True if published in 2015-2020
    """
    if isinstance(pub_date, str):
        pub_date = parse_arxiv_date(pub_date)
    return 2015 <= pub_date.year <= 2020


# ============================================================================
# JSON Validation
# ============================================================================

def validate_analysis_json(data: dict) -> bool:
    """Validate that analysis JSON has all required fields.

    Args:
        data: Analysis data dictionary

    Returns:
        True if valid, False otherwise
    """
    required_top_level = [
        'data_requirements',
        'implementation_difficulty',
        'reproducibility',
        'learning_value',
        'resume_impact',
        'novelty',
        'strategy_type',
        'one_sentence_summary'
    ]

    # Check top-level fields
    for field in required_top_level:
        if field not in data:
            return False

    # Check nested score fields
    score_fields = [
        'data_requirements',
        'implementation_difficulty',
        'reproducibility',
        'learning_value',
        'resume_impact',
        'novelty'
    ]

    for field in score_fields:
        if not isinstance(data[field], dict):
            return False
        if 'score' not in data[field]:
            return False
        # Validate score is 1-10
        try:
            score = int(data[field]['score'])
            if score < 1 or score > 10:
                return False
        except (ValueError, TypeError):
            return False

    return True


# ============================================================================
# Formatting Helpers
# ============================================================================

def truncate_text(text: str, max_length: int = 50) -> str:
    """Truncate text to maximum length with ellipsis.

    Args:
        text: Text to truncate
        max_length: Maximum length

    Returns:
        Truncated text
    """
    if not text:
        return ""
    if len(text) <= max_length:
        return text
    return text[:max_length - 3] + "..."


def format_duration(seconds: float) -> str:
    """Format duration in seconds to human-readable string.

    Args:
        seconds: Duration in seconds

    Returns:
        Formatted string (e.g., "2m 30s")
    """
    if seconds < 60:
        return f"{seconds:.0f}s"
    elif seconds < 3600:
        minutes = seconds // 60
        secs = seconds % 60
        return f"{minutes:.0f}m {secs:.0f}s"
    else:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours:.0f}h {minutes:.0f}m"


def format_cost(cost: float) -> str:
    """Format API cost in dollars.

    Args:
        cost: Cost in dollars

    Returns:
        Formatted string (e.g., "$0.34")
    """
    return f"${cost:.2f}"
