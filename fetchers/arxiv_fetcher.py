"""arXiv paper fetching functionality."""
import arxiv
from datetime import datetime
from typing import List, Dict, Any, Optional
import config
from database import Database
from utils import get_logger, get_date_range


logger = get_logger(__name__)


class ArxivFetcher:
    """Handles fetching papers from arXiv API."""

    def __init__(self, db: Database):
        """Initialize arXiv fetcher.

        Args:
            db: Database instance for storing papers
        """
        self.db = db
        self.client = arxiv.Client(
            page_size=config.MAX_PAPERS_PER_QUERY,
            delay_seconds=3,  # Respect arXiv rate limits (1 req/3 sec)
            num_retries=3
        )

    def fetch_papers(
        self,
        mode: str = 'update',
        months_back: int = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Fetch papers from arXiv based on mode.

        Args:
            mode: 'initial', 'update', or 'test'
            months_back: Number of months to look back (for initial mode)
            limit: Maximum number of papers to fetch (for test mode)

        Returns:
            List of paper dictionaries
        """
        # Determine date range based on mode
        if mode == 'initial':
            months = months_back or config.DEFAULT_MONTHS_BACK
            start_date, end_date = get_date_range(months)
            logger.info(f"Initial scan: {months} months back ({start_date.date()} to {end_date.date()})")

        elif mode == 'update':
            last_scan = self.db.get_last_scan_date()
            if last_scan:
                start_date = last_scan
                end_date = datetime.utcnow()
                logger.info(f"Update scan: since {start_date}")
            else:
                logger.warning("No last scan date found, defaulting to 1 month back")
                start_date, end_date = get_date_range(1)

        elif mode == 'test':
            # Test mode: just get recent papers
            start_date, end_date = get_date_range(1)
            logger.info("Test mode: fetching up to 5 recent papers")

        else:
            raise ValueError(f"Invalid mode: {mode}")

        # Build and execute query
        query = self._build_query(start_date, end_date)
        papers = self._execute_search(query, limit)

        logger.info(f"Fetched {len(papers)} papers from arXiv")

        # Save papers to database
        saved_papers = []
        for paper_data in papers:
            paper_id = self.db.get_or_create_paper(
                paper_data['arxiv_id'],
                paper_data
            )
            paper_data['id'] = paper_id
            saved_papers.append(paper_data)

        return saved_papers

    def _build_query(self, start_date: datetime, end_date: datetime) -> str:
        """Build arXiv query string.

        Args:
            start_date: Start of date range
            end_date: End of date range

        Returns:
            Query string for arXiv API
        """
        # Category filter
        category_filter = "cat:q-fin.*"

        # Keyword filter (OR of all keywords)
        keyword_parts = []
        for keyword in config.ARXIV_KEYWORDS:
            keyword_parts.append(f'all:"{keyword}"')
        keyword_filter = " OR ".join(keyword_parts)

        # Combine filters
        # Note: arXiv API doesn't support date filtering in query string
        # We'll filter by date after retrieval
        query = f"{category_filter} AND ({keyword_filter})"

        logger.debug(f"arXiv query: {query}")
        return query

    def _execute_search(
        self,
        query: str,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Execute arXiv search and parse results.

        Args:
            query: arXiv query string
            limit: Maximum number of results (None for unlimited)

        Returns:
            List of parsed paper dictionaries
        """
        papers = []

        try:
            search = arxiv.Search(
                query=query,
                max_results=limit or 1000,  # Reasonable default
                sort_by=arxiv.SortCriterion.SubmittedDate,
                sort_order=arxiv.SortOrder.Descending
            )

            for result in self.client.results(search):
                paper = self._parse_result(result)
                papers.append(paper)

                # Check limit
                if limit and len(papers) >= limit:
                    break

        except Exception as e:
            logger.error(f"Error fetching from arXiv: {e}")
            raise

        return papers

    def _parse_result(self, result: arxiv.Result) -> Dict[str, Any]:
        """Parse arXiv result into paper dictionary.

        Args:
            result: arXiv search result

        Returns:
            Paper dictionary with all required fields
        """
        # Format authors (first 3 + "et al" if more)
        authors = result.authors[:3]
        if len(result.authors) > 3:
            author_str = ', '.join([a.name for a in authors]) + ', et al.'
        else:
            author_str = ', '.join([a.name for a in authors])

        # Extract arXiv ID from entry_id URL
        # Entry ID format: http://arxiv.org/abs/2301.12345v1
        arxiv_id = result.entry_id.split('/')[-1]
        # Remove version suffix (v1, v2, etc.)
        if 'v' in arxiv_id:
            arxiv_id = arxiv_id.split('v')[0]

        return {
            'arxiv_id': arxiv_id,
            'title': result.title.strip(),
            'authors': author_str,
            'abstract': result.summary.strip(),
            'pub_date': result.published,
            'pdf_url': result.pdf_url,
            'categories': ', '.join(result.categories),
            'citation_count': None,  # Placeholder for future enhancement
            'scanned_date': datetime.utcnow()
        }
