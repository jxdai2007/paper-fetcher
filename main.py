#!/usr/bin/env python3
"""Main CLI entry point for the paper scanner."""
import sys
import argparse
from datetime import datetime
import config
from database import Database
from fetchers.arxiv_fetcher import ArxivFetcher
from analyzer import ClaudeAnalyzer
from scorer import Scorer
from exporter import ExcelExporter
from utils import setup_logging, get_logger, ProgressTracker, format_cost


class PaperScanner:
    """Main orchestrator for paper scanning pipeline."""

    def __init__(self, verbose: bool = False):
        """Initialize scanner.

        Args:
            verbose: Enable verbose logging
        """
        self.verbose = verbose
        setup_logging(verbose)
        self.logger = get_logger(__name__)

        # Initialize components
        self.db = Database(config.DATABASE_PATH)
        self.db.init_schema()

        self.fetcher = ArxivFetcher(self.db)
        self.analyzer = ClaudeAnalyzer(self.db)
        self.scorer = Scorer(self.db)
        self.exporter = ExcelExporter(self.db)

    def run_initial_scan(self, months_back: int = 24):
        """Execute initial scan of arXiv papers.

        Args:
            months_back: Number of months to look back
        """
        self.logger.info("="*80)
        self.logger.info(f"INITIAL SCAN: {months_back} months back")
        self.logger.info("="*80)

        # Fetch papers
        self.logger.info("Fetching papers from arXiv...")
        papers = self.fetcher.fetch_papers(mode='initial', months_back=months_back)

        if not papers:
            self.logger.warning("No papers found")
            return

        self.logger.info(f"Fetched {len(papers)} papers")

        # Analyze papers
        self._analyze_papers(papers)

        # Score and export
        self._score_and_export()

        # Update last scan date
        self.db.update_last_scan_date(datetime.utcnow())

        # Print summary
        self._print_summary()

    def run_update_scan(self, notify_threshold: int = None):
        """Execute incremental scan for new papers.

        Args:
            notify_threshold: Optional score threshold for console notifications
        """
        last_scan = self.db.get_last_scan_date()

        self.logger.info("="*80)
        if last_scan:
            self.logger.info(f"UPDATE SCAN: since {last_scan.strftime('%Y-%m-%d %H:%M')}")
        else:
            self.logger.info("UPDATE SCAN: no previous scan found, defaulting to 1 month")
        self.logger.info("="*80)

        # Fetch new papers
        self.logger.info("Fetching new papers from arXiv...")
        papers = self.fetcher.fetch_papers(mode='update')

        if not papers:
            self.logger.info("No new papers found")
            return

        self.logger.info(f"Found {len(papers)} new papers")

        # Analyze new papers
        self._analyze_papers(papers)

        # Score and export
        self._score_and_export()

        # Notify high scores if threshold set
        if notify_threshold:
            self._notify_high_scores(notify_threshold)

        # Update last scan date
        self.db.update_last_scan_date(datetime.utcnow())

        # Print summary
        self._print_summary()

    def run_test_mode(self):
        """Execute test mode with limited papers."""
        self.logger.info("="*80)
        self.logger.info("TEST MODE: Processing 5 papers")
        self.logger.info("="*80)

        # Fetch limited papers
        papers = self.fetcher.fetch_papers(mode='test', limit=5)

        if not papers:
            self.logger.warning("No papers found for testing")
            return

        self.logger.info(f"Fetched {len(papers)} papers for testing")

        # Analyze papers
        self._analyze_papers(papers)

        # Score and export
        self._score_and_export()

        # Print summary
        self._print_summary()

    def run_rescore(self):
        """Recalculate scores with current weights."""
        self.logger.info("="*80)
        self.logger.info("RESCORE MODE: Recalculating all scores")
        self.logger.info("="*80)

        # Rescore all papers
        self.scorer.rescore_all()

        # Export
        self._export()

        self.logger.info("Rescore complete")

    def run_force_reanalyze(self):
        """Force re-analysis of all papers."""
        self.logger.info("="*80)
        self.logger.info("FORCE REANALYZE: Re-analyzing all papers")
        self.logger.info("="*80)

        # Reset analyses
        self.db.reset_all_analyses()

        # Get all papers
        papers = self.db.get_papers_needing_analysis()

        if not papers:
            self.logger.info("No papers to reanalyze")
            return

        self.logger.info(f"Re-analyzing {len(papers)} papers")

        # Analyze papers
        self._analyze_papers(papers)

        # Score and export
        self._score_and_export()

        # Print summary
        self._print_summary()

    def resume_scan(self):
        """Resume interrupted scan."""
        self.logger.info("="*80)
        self.logger.info("RESUME MODE: Continuing interrupted scan")
        self.logger.info("="*80)

        # Find papers needing analysis
        papers = self.db.get_papers_needing_analysis()

        if not papers:
            self.logger.info("No papers pending analysis")
            self._score_and_export()
            return

        self.logger.info(f"Resuming analysis for {len(papers)} papers")

        # Analyze papers
        self._analyze_papers(papers)

        # Score and export
        self._score_and_export()

        # Print summary
        self._print_summary()

    def _analyze_papers(self, papers: list):
        """Analyze papers with progress tracking.

        Args:
            papers: List of paper dictionaries
        """
        if not papers:
            return

        self.logger.info(f"Analyzing {len(papers)} papers with Claude...")

        with ProgressTracker(len(papers), "Analyzing papers") as progress:
            def update_progress(title: str):
                progress.set_postfix(paper=title)
                progress.update(1)

            successful, failed = self.analyzer.analyze_batch(
                papers,
                progress_callback=update_progress
            )

        self.logger.info(
            f"Analysis complete: {len(successful)} successful, {len(failed)} failed"
        )

        if failed and self.verbose:
            self.logger.warning(f"Failed paper IDs: {failed}")

    def _score_and_export(self):
        """Score all analyzed papers and export to Excel."""
        self.logger.info("Scoring papers...")

        # Score all analyzed papers
        papers = self.db.get_all_analyzed_papers()

        for paper in papers:
            self.scorer.score_paper(paper['id'])

        # Apply diversity bonus
        diversity_count = self.scorer.apply_diversity_bonus()
        self.logger.info(f"Applied diversity bonus to {diversity_count} papers")

        # Export
        self._export()

    def _export(self):
        """Export to Excel."""
        self.logger.info("Exporting to Excel...")
        self.exporter.export(config.EXCEL_OUTPUT)
        self.logger.info(f"Export complete: {config.EXCEL_OUTPUT}")

    def _notify_high_scores(self, threshold: int):
        """Print high-scoring papers to console.

        Args:
            threshold: Score threshold
        """
        high_scorers = self.db.get_papers_above_score(threshold)

        if high_scorers:
            print("\n" + "="*80)
            print(f"HIGH SCORE ALERT: {len(high_scorers)} papers scored above {threshold}")
            print("="*80)

            for paper in high_scorers[:10]:  # Show top 10
                print(f"\nScore: {paper.get('project_fit_score', 'N/A')}")
                print(f"Title: {paper.get('title', 'N/A')}")
                print(f"Strategy: {paper.get('strategy_type', 'N/A')}")
                print(f"Summary: {paper.get('one_sentence_summary', 'N/A')}")
                print(f"URL: {paper.get('pdf_url', 'N/A')}")
                print("-" * 80)

    def _print_summary(self):
        """Print scan summary."""
        total_papers = self.db.get_paper_count()
        analyzed = self.db.get_analyzed_count()
        failed = self.db.get_failed_count()
        qualifying = self.db.get_qualifying_count()
        avg_score = self.db.get_average_score()

        # Get top 3 papers
        top_papers = self.db.get_qualifying_papers()[:3]

        # Calculate estimated cost
        cost = self.analyzer.get_estimated_cost()

        print("\n" + "="*80)
        print("SCAN COMPLETE!")
        print("="*80)
        print(f"Papers scanned: {total_papers} total")
        print(f"Successfully analyzed: {analyzed}")
        print(f"Failed analysis: {failed}")
        print(f"Meeting threshold (≥{config.MIN_SCORE_TO_QUALIFY}): {qualifying}")
        print(f"Average score: {avg_score:.2f}")

        if top_papers:
            print(f"\nTop {len(top_papers)} papers:")
            for i, paper in enumerate(top_papers, 1):
                score = paper.get('project_fit_score', 0)
                title = paper.get('title', 'N/A')[:60]
                strategy = paper.get('strategy_type', 'N/A')
                print(f"  {i}. [Score: {score:.1f}] {title}... ({strategy})")

        # Strategy diversity
        strategy_counts = self.db.get_strategy_type_counts(qualifying_only=True)
        if strategy_counts:
            print("\nStrategy diversity:")
            for strategy, count in sorted(strategy_counts.items(), key=lambda x: x[1], reverse=True):
                print(f"  {strategy}: {count} papers")

        print(f"\nResults exported to: {config.EXCEL_OUTPUT}")
        print(f"Estimated API cost: {format_cost(cost)}")
        print("="*80)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='Quantitative Finance Paper Scanner',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Test mode (5 papers)
  %(prog)s --test

  # Initial scan (24 months)
  %(prog)s --initial --months-back 24

  # Update scan (new papers only)
  %(prog)s --update

  # Update with notifications
  %(prog)s --update --notify-if-score-above 80

  # Rescore with new weights
  %(prog)s --rescore

  # Resume interrupted scan
  %(prog)s --resume
        """
    )

    # Mode selection (mutually exclusive)
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        '--test',
        action='store_true',
        help='Test mode: Process only 5 papers'
    )
    mode_group.add_argument(
        '--initial',
        action='store_true',
        help='Initial scan: Fetch papers from last N months'
    )
    mode_group.add_argument(
        '--update',
        action='store_true',
        help='Incremental scan: Only new papers since last scan'
    )
    mode_group.add_argument(
        '--rescore',
        action='store_true',
        help='Recalculate scores with current weights'
    )
    mode_group.add_argument(
        '--force-reanalyze',
        action='store_true',
        help='Re-analyze all papers (ignores existing analyses)'
    )
    mode_group.add_argument(
        '--resume',
        action='store_true',
        help='Resume interrupted scan'
    )

    # Options
    parser.add_argument(
        '--months-back',
        type=int,
        default=24,
        help='Months to look back for initial scan (default: 24)'
    )
    parser.add_argument(
        '--notify-if-score-above',
        type=int,
        help='Highlight papers scoring above threshold in console'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Show detailed progress and debug info'
    )

    args = parser.parse_args()

    # Validate config
    try:
        config.validate_config()
    except ValueError as e:
        print(f"Configuration Error:\n{e}", file=sys.stderr)
        if not config.ANTHROPIC_API_KEY:
            print("\nPlease set ANTHROPIC_API_KEY in your environment:", file=sys.stderr)
            print("  export ANTHROPIC_API_KEY='your-key-here'", file=sys.stderr)
            print("\nOr create a .env file with:", file=sys.stderr)
            print("  ANTHROPIC_API_KEY=your-key-here", file=sys.stderr)
        sys.exit(1)

    # Create scanner
    scanner = PaperScanner(verbose=args.verbose)

    # Execute based on mode
    try:
        if args.test:
            scanner.run_test_mode()
        elif args.initial:
            scanner.run_initial_scan(months_back=args.months_back)
        elif args.update:
            scanner.run_update_scan(notify_threshold=args.notify_if_score_above)
        elif args.rescore:
            scanner.run_rescore()
        elif args.force_reanalyze:
            scanner.run_force_reanalyze()
        elif args.resume:
            scanner.resume_scan()

        print("\n✓ Pipeline completed successfully")
        sys.exit(0)

    except KeyboardInterrupt:
        print("\n\nInterrupted by user. Progress saved to database.")
        print("Run with --resume to continue.")
        sys.exit(0)

    except Exception as e:
        logger = get_logger(__name__)
        logger.exception(f"Fatal error: {e}")
        print(f"\nERROR: {e}", file=sys.stderr)
        print("Check logs for details. Run with --resume to retry.", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
