"""Claude API integration for paper analysis."""
import json
import time
from typing import Dict, Any, List, Tuple, Optional, Callable
import anthropic
import config
from database import Database
from utils import get_logger, validate_analysis_json


logger = get_logger(__name__)


class ClaudeAnalyzer:
    """Handles paper analysis using Claude API."""

    def __init__(self, db: Database):
        """Initialize Claude analyzer.

        Args:
            db: Database instance for storing analyses
        """
        self.db = db
        self.client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        self.total_input_tokens = 0
        self.total_output_tokens = 0

    def analyze_paper(self, paper: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Analyze a single paper using Claude.

        Args:
            paper: Paper dictionary with title, abstract, etc.

        Returns:
            Analysis dictionary or None if failed
        """
        prompt = self._format_prompt(paper)

        for attempt in range(config.MAX_RETRIES):
            try:
                response = self._call_claude(prompt)
                analysis = self._parse_response(response)

                if analysis and validate_analysis_json(analysis):
                    return analysis
                else:
                    logger.warning(
                        f"Invalid analysis for {paper.get('arxiv_id', 'unknown')}, "
                        f"attempt {attempt + 1}/{config.MAX_RETRIES}"
                    )

            except anthropic.RateLimitError as e:
                wait_time = min(
                    config.RETRY_BASE_DELAY * (2 ** attempt),
                    config.RETRY_MAX_DELAY
                )
                logger.info(f"Rate limited, waiting {wait_time:.1f}s: {e}")
                time.sleep(wait_time)

            except anthropic.APIError as e:
                logger.error(f"API error on attempt {attempt + 1}: {e}")
                if attempt == config.MAX_RETRIES - 1:
                    return None
                time.sleep(config.RETRY_BASE_DELAY)

            except Exception as e:
                logger.error(f"Unexpected error analyzing paper: {e}")
                if attempt == config.MAX_RETRIES - 1:
                    return None
                time.sleep(config.RETRY_BASE_DELAY)

        return None  # All retries failed

    def analyze_batch(
        self,
        papers: List[Dict[str, Any]],
        progress_callback: Optional[Callable[[str], None]] = None
    ) -> Tuple[List[Dict[str, Any]], List[int]]:
        """Analyze multiple papers with progress tracking.

        Args:
            papers: List of paper dictionaries
            progress_callback: Optional callback for progress updates

        Returns:
            Tuple of (successful_analyses, failed_paper_ids)
        """
        successful = []
        failed = []

        for paper in papers:
            # Update progress callback
            if progress_callback:
                title = paper.get('title', 'Unknown')[:50]
                progress_callback(title)

            # Analyze paper
            analysis = self.analyze_paper(paper)

            if analysis:
                # Add metadata to analysis
                analysis['paper_id'] = paper['id']
                analysis['analysis_status'] = 'success'
                analysis['version'] = config.SCORING_VERSION

                # Save to database
                try:
                    self.db.save_analysis(paper['id'], analysis)
                    successful.append(analysis)
                    logger.debug(f"Analyzed: {paper.get('arxiv_id')}")
                except Exception as e:
                    logger.error(f"Error saving analysis for {paper.get('arxiv_id')}: {e}")
                    failed.append(paper['id'])
            else:
                # Mark as failed
                self.db.mark_analysis_failed(paper['id'])
                failed.append(paper['id'])
                logger.warning(f"Failed to analyze: {paper.get('arxiv_id')}")

        return successful, failed

    def _format_prompt(self, paper: Dict[str, Any]) -> str:
        """Format paper data into analysis prompt.

        Args:
            paper: Paper dictionary

        Returns:
            Formatted prompt string
        """
        return config.ANALYSIS_PROMPT_TEMPLATE.format(
            title=paper.get('title', 'Unknown'),
            pub_date=paper.get('pub_date', 'Unknown'),
            abstract=paper.get('abstract', 'No abstract available')
        )

    def _call_claude(self, prompt: str) -> str:
        """Make API call to Claude.

        Args:
            prompt: Formatted prompt string

        Returns:
            Response text from Claude
        """
        message = self.client.messages.create(
            model=config.MODEL,
            max_tokens=4096,
            messages=[{
                "role": "user",
                "content": prompt
            }]
        )

        # Track token usage
        self.total_input_tokens += message.usage.input_tokens
        self.total_output_tokens += message.usage.output_tokens

        return message.content[0].text

    def _parse_response(self, response: str) -> Optional[Dict[str, Any]]:
        """Parse Claude response into analysis dictionary.

        Args:
            response: Raw response text from Claude

        Returns:
            Parsed analysis dictionary or None if invalid
        """
        # Clean response (remove markdown code blocks if present)
        json_str = response.strip()

        # Handle markdown code blocks
        if json_str.startswith('```json'):
            json_str = json_str.split('```json')[1].split('```')[0]
        elif json_str.startswith('```'):
            json_str = json_str.split('```')[1].split('```')[0]

        # Remove any leading/trailing whitespace
        json_str = json_str.strip()

        # Parse JSON
        try:
            analysis = json.loads(json_str)
            return analysis
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {e}")
            logger.debug(f"Raw response: {response[:500]}...")
            return None

    def get_estimated_cost(self) -> float:
        """Calculate estimated API cost based on token usage.

        Returns:
            Estimated cost in dollars
        """
        # Haiku pricing (as of 2024)
        # Input: ~$0.25 per million tokens
        # Output: ~$1.25 per million tokens
        input_cost = (self.total_input_tokens / 1_000_000) * 0.25
        output_cost = (self.total_output_tokens / 1_000_000) * 1.25
        return input_cost + output_cost

    def reset_cost_tracking(self):
        """Reset token counters."""
        self.total_input_tokens = 0
        self.total_output_tokens = 0
