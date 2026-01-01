"""Database operations for paper storage and retrieval."""
import sqlite3
import json
from datetime import datetime
from contextlib import contextmanager
from typing import Optional, List, Dict, Any
import config


class Database:
    """Handles all SQLite database operations."""

    def __init__(self, db_path: str = None):
        """Initialize database connection.

        Args:
            db_path: Path to SQLite database file (defaults to config.DATABASE_PATH)
        """
        self.db_path = db_path or config.DATABASE_PATH

    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Return dict-like rows
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self):
        """Create database schema if it doesn't exist."""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Papers table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS papers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    arxiv_id TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    authors TEXT,
                    abstract TEXT,
                    pub_date DATETIME,
                    pdf_url TEXT,
                    categories TEXT,
                    citation_count INTEGER,
                    scanned_date DATETIME,
                    last_updated DATETIME
                )
            """)

            # Analyses table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS analyses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    paper_id INTEGER NOT NULL,
                    data_requirements_score INTEGER,
                    data_category TEXT,
                    specific_data_sources TEXT,
                    implementation_difficulty_score INTEGER,
                    estimated_hours TEXT,
                    key_challenges TEXT,
                    reproducibility_score INTEGER,
                    has_code TEXT,
                    methodology_clarity TEXT,
                    missing_details TEXT,
                    learning_value_score INTEGER,
                    key_concepts TEXT,
                    transferability TEXT,
                    resume_impact_score INTEGER,
                    venue_prestige TEXT,
                    industry_relevance TEXT,
                    novelty_score INTEGER,
                    novelty_category TEXT,
                    innovation_description TEXT,
                    strategy_type TEXT,
                    red_flags TEXT,
                    one_sentence_summary TEXT,
                    project_fit_score REAL,
                    meets_threshold INTEGER DEFAULT 0,
                    bonus_breakdown TEXT,
                    analysis_status TEXT DEFAULT 'pending',
                    created_date DATETIME,
                    version INTEGER DEFAULT 1,
                    FOREIGN KEY (paper_id) REFERENCES papers(id)
                )
            """)

            # Metadata table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT,
                    updated_at DATETIME
                )
            """)

            # Create indexes for performance
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_arxiv_id ON papers(arxiv_id)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_pub_date ON papers(pub_date)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_score
                ON analyses(project_fit_score DESC)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_threshold
                ON analyses(meets_threshold, project_fit_score DESC)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_strategy
                ON analyses(strategy_type)
            """)

    def get_or_create_paper(self, arxiv_id: str, paper_data: Dict[str, Any]) -> int:
        """Get existing paper or create new one. Returns paper ID.

        Args:
            arxiv_id: Unique arXiv identifier
            paper_data: Dictionary with paper fields

        Returns:
            Paper ID (primary key)
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Try to get existing paper
            cursor.execute("SELECT id FROM papers WHERE arxiv_id = ?", (arxiv_id,))
            row = cursor.fetchone()

            if row:
                # Update existing paper
                paper_id = row['id']
                cursor.execute("""
                    UPDATE papers
                    SET title = ?, authors = ?, abstract = ?, pub_date = ?,
                        pdf_url = ?, categories = ?, citation_count = ?,
                        last_updated = ?
                    WHERE id = ?
                """, (
                    paper_data.get('title'),
                    paper_data.get('authors'),
                    paper_data.get('abstract'),
                    paper_data.get('pub_date'),
                    paper_data.get('pdf_url'),
                    paper_data.get('categories'),
                    paper_data.get('citation_count'),
                    datetime.utcnow(),
                    paper_id
                ))
            else:
                # Create new paper
                cursor.execute("""
                    INSERT INTO papers (
                        arxiv_id, title, authors, abstract, pub_date,
                        pdf_url, categories, citation_count, scanned_date, last_updated
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    arxiv_id,
                    paper_data.get('title'),
                    paper_data.get('authors'),
                    paper_data.get('abstract'),
                    paper_data.get('pub_date'),
                    paper_data.get('pdf_url'),
                    paper_data.get('categories'),
                    paper_data.get('citation_count'),
                    paper_data.get('scanned_date', datetime.utcnow()),
                    datetime.utcnow()
                ))
                paper_id = cursor.lastrowid

            return paper_id

    def save_analysis(self, paper_id: int, analysis_data: Dict[str, Any]):
        """Save or update analysis for a paper.

        Args:
            paper_id: Paper ID (foreign key)
            analysis_data: Dictionary with all analysis fields
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Check if analysis exists
            cursor.execute(
                "SELECT id FROM analyses WHERE paper_id = ?",
                (paper_id,)
            )
            row = cursor.fetchone()

            # Extract nested fields from analysis JSON structure
            data_req = analysis_data.get('data_requirements', {})
            impl_diff = analysis_data.get('implementation_difficulty', {})
            repro = analysis_data.get('reproducibility', {})
            learning = analysis_data.get('learning_value', {})
            resume = analysis_data.get('resume_impact', {})
            novelty = analysis_data.get('novelty', {})

            values = (
                data_req.get('score'),
                data_req.get('category'),
                data_req.get('specific_data'),
                impl_diff.get('score'),
                impl_diff.get('estimated_hours'),
                impl_diff.get('key_challenges'),
                repro.get('score'),
                repro.get('has_code'),
                repro.get('methodology_clarity'),
                repro.get('missing_details'),
                learning.get('score'),
                learning.get('key_concepts'),
                learning.get('transferability'),
                resume.get('score'),
                resume.get('venue_prestige'),
                resume.get('industry_relevance'),
                novelty.get('score'),
                novelty.get('category'),
                novelty.get('innovation'),
                analysis_data.get('strategy_type'),
                json.dumps(analysis_data.get('red_flags', [])),
                analysis_data.get('one_sentence_summary'),
                analysis_data.get('project_fit_score'),
                analysis_data.get('meets_threshold', 0),
                json.dumps(analysis_data.get('bonus_breakdown', {})),
                analysis_data.get('analysis_status', 'success'),
                datetime.utcnow(),
                analysis_data.get('version', config.SCORING_VERSION)
            )

            if row:
                # Update existing analysis
                cursor.execute("""
                    UPDATE analyses SET
                        data_requirements_score = ?,
                        data_category = ?,
                        specific_data_sources = ?,
                        implementation_difficulty_score = ?,
                        estimated_hours = ?,
                        key_challenges = ?,
                        reproducibility_score = ?,
                        has_code = ?,
                        methodology_clarity = ?,
                        missing_details = ?,
                        learning_value_score = ?,
                        key_concepts = ?,
                        transferability = ?,
                        resume_impact_score = ?,
                        venue_prestige = ?,
                        industry_relevance = ?,
                        novelty_score = ?,
                        novelty_category = ?,
                        innovation_description = ?,
                        strategy_type = ?,
                        red_flags = ?,
                        one_sentence_summary = ?,
                        project_fit_score = ?,
                        meets_threshold = ?,
                        bonus_breakdown = ?,
                        analysis_status = ?,
                        created_date = ?,
                        version = ?
                    WHERE paper_id = ?
                """, values + (paper_id,))
            else:
                # Insert new analysis
                cursor.execute("""
                    INSERT INTO analyses (
                        paper_id,
                        data_requirements_score, data_category, specific_data_sources,
                        implementation_difficulty_score, estimated_hours, key_challenges,
                        reproducibility_score, has_code, methodology_clarity, missing_details,
                        learning_value_score, key_concepts, transferability,
                        resume_impact_score, venue_prestige, industry_relevance,
                        novelty_score, novelty_category, innovation_description,
                        strategy_type, red_flags, one_sentence_summary,
                        project_fit_score, meets_threshold, bonus_breakdown,
                        analysis_status, created_date, version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (paper_id,) + values)

    def get_papers_needing_analysis(self) -> List[Dict[str, Any]]:
        """Get papers that need analysis (no analysis or failed).

        Returns:
            List of paper dictionaries with all fields
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT p.* FROM papers p
                LEFT JOIN analyses a ON p.id = a.paper_id
                WHERE a.id IS NULL OR a.analysis_status = 'failed'
                ORDER BY p.pub_date DESC
            """)
            return [dict(row) for row in cursor.fetchall()]

    def get_last_scan_date(self) -> Optional[datetime]:
        """Get the last scan date from metadata.

        Returns:
            Last scan datetime or None if never scanned
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT value FROM metadata WHERE key = 'last_scan_date'"
            )
            row = cursor.fetchone()
            if row and row['value']:
                return datetime.fromisoformat(row['value'])
            return None

    def update_last_scan_date(self, scan_date: datetime):
        """Update the last scan date in metadata.

        Args:
            scan_date: Datetime of the scan
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO metadata (key, value, updated_at)
                VALUES ('last_scan_date', ?, ?)
            """, (scan_date.isoformat(), datetime.utcnow()))

    def get_qualifying_papers(self, min_score: int = None) -> List[Dict[str, Any]]:
        """Get papers meeting the threshold score.

        Args:
            min_score: Minimum score threshold (defaults to config.MIN_SCORE_TO_QUALIFY)

        Returns:
            List of paper+analysis dictionaries
        """
        min_score = min_score or config.MIN_SCORE_TO_QUALIFY

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT p.*, a.* FROM papers p
                JOIN analyses a ON p.id = a.paper_id
                WHERE a.project_fit_score >= ? AND a.analysis_status = 'success'
                ORDER BY a.project_fit_score DESC
            """, (min_score,))
            return [dict(row) for row in cursor.fetchall()]

    def get_papers_by_date_range(
        self,
        start_date: datetime,
        end_date: datetime,
        min_score: int = None
    ) -> List[Dict[str, Any]]:
        """Get papers published within date range.

        Args:
            start_date: Start of date range (inclusive)
            end_date: End of date range (inclusive)
            min_score: Optional minimum score filter

        Returns:
            List of paper+analysis dictionaries
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            if min_score is not None:
                cursor.execute("""
                    SELECT p.*, a.* FROM papers p
                    JOIN analyses a ON p.id = a.paper_id
                    WHERE p.pub_date >= ? AND p.pub_date <= ?
                      AND a.project_fit_score >= ?
                      AND a.analysis_status = 'success'
                    ORDER BY a.project_fit_score DESC
                """, (start_date, end_date, min_score))
            else:
                cursor.execute("""
                    SELECT p.*, a.* FROM papers p
                    JOIN analyses a ON p.id = a.paper_id
                    WHERE p.pub_date >= ? AND p.pub_date <= ?
                      AND a.analysis_status = 'success'
                    ORDER BY a.project_fit_score DESC
                """, (start_date, end_date))

            return [dict(row) for row in cursor.fetchall()]

    def update_score(self, paper_id: int, new_score: float):
        """Update project fit score and meets_threshold flag.

        Args:
            paper_id: Paper ID to update
            new_score: New score value (0-120)
        """
        meets_threshold = 1 if new_score >= config.MIN_SCORE_TO_QUALIFY else 0

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE analyses
                SET project_fit_score = ?, meets_threshold = ?
                WHERE paper_id = ?
            """, (new_score, meets_threshold, paper_id))

    def mark_analysis_failed(self, paper_id: int):
        """Mark analysis as failed for a paper.

        Args:
            paper_id: Paper ID to mark as failed
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO analyses (
                    paper_id, analysis_status, created_date, version
                ) VALUES (?, 'failed', ?, ?)
            """, (paper_id, datetime.utcnow(), config.SCORING_VERSION))

    def get_strategy_type_counts(self, qualifying_only: bool = True) -> Dict[str, int]:
        """Get count of papers by strategy type.

        Args:
            qualifying_only: If True, only count papers meeting threshold

        Returns:
            Dictionary mapping strategy_type to count
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            if qualifying_only:
                cursor.execute("""
                    SELECT strategy_type, COUNT(*) as count
                    FROM analyses
                    WHERE project_fit_score >= ? AND analysis_status = 'success'
                    GROUP BY strategy_type
                """, (config.MIN_SCORE_TO_QUALIFY,))
            else:
                cursor.execute("""
                    SELECT strategy_type, COUNT(*) as count
                    FROM analyses
                    WHERE analysis_status = 'success'
                    GROUP BY strategy_type
                """)

            return {row['strategy_type']: row['count'] for row in cursor.fetchall()}

    def get_all_papers(self) -> List[Dict[str, Any]]:
        """Get all papers with their analyses.

        Returns:
            List of paper+analysis dictionaries
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT p.*, a.* FROM papers p
                LEFT JOIN analyses a ON p.id = a.paper_id
                ORDER BY a.project_fit_score DESC NULLS LAST
            """)
            return [dict(row) for row in cursor.fetchall()]

    def get_all_analyzed_papers(self) -> List[Dict[str, Any]]:
        """Get all papers with successful analyses.

        Returns:
            List of paper+analysis dictionaries
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT p.*, a.* FROM papers p
                JOIN analyses a ON p.id = a.paper_id
                WHERE a.analysis_status = 'success'
                ORDER BY a.project_fit_score DESC
            """)
            return [dict(row) for row in cursor.fetchall()]

    def get_paper_count(self) -> int:
        """Get total number of papers in database."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as count FROM papers")
            return cursor.fetchone()['count']

    def get_analyzed_count(self) -> int:
        """Get number of successfully analyzed papers."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*) as count FROM analyses
                WHERE analysis_status = 'success'
            """)
            return cursor.fetchone()['count']

    def get_failed_count(self) -> int:
        """Get number of failed analyses."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*) as count FROM analyses
                WHERE analysis_status = 'failed'
            """)
            return cursor.fetchone()['count']

    def get_qualifying_count(self) -> int:
        """Get number of papers meeting threshold."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*) as count FROM analyses
                WHERE meets_threshold = 1 AND analysis_status = 'success'
            """)
            return cursor.fetchone()['count']

    def get_average_score(self) -> float:
        """Get average project fit score across all analyzed papers."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT AVG(project_fit_score) as avg_score FROM analyses
                WHERE analysis_status = 'success'
            """)
            result = cursor.fetchone()['avg_score']
            return result if result is not None else 0.0

    def get_score_distribution(self) -> Dict[str, int]:
        """Get distribution of scores across buckets.

        Returns:
            Dictionary with score ranges as keys and counts as values
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT
                    CASE
                        WHEN project_fit_score < 50 THEN '0-50'
                        WHEN project_fit_score < 65 THEN '50-65'
                        WHEN project_fit_score < 75 THEN '65-75'
                        WHEN project_fit_score < 90 THEN '75-90'
                        ELSE '90-120'
                    END as bucket,
                    COUNT(*) as count
                FROM analyses
                WHERE analysis_status = 'success'
                GROUP BY bucket
                ORDER BY bucket
            """)
            return {row['bucket']: row['count'] for row in cursor.fetchall()}

    def get_papers_above_score(self, threshold: int) -> List[Dict[str, Any]]:
        """Get papers scoring above a specific threshold.

        Args:
            threshold: Score threshold

        Returns:
            List of paper+analysis dictionaries
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT p.*, a.* FROM papers p
                JOIN analyses a ON p.id = a.paper_id
                WHERE a.project_fit_score >= ? AND a.analysis_status = 'success'
                ORDER BY a.project_fit_score DESC
            """, (threshold,))
            return [dict(row) for row in cursor.fetchall()]

    def get_paper(self, paper_id: int) -> Optional[Dict[str, Any]]:
        """Get a single paper by ID.

        Args:
            paper_id: Paper ID

        Returns:
            Paper dictionary or None
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM papers WHERE id = ?", (paper_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_analysis(self, paper_id: int) -> Optional[Dict[str, Any]]:
        """Get analysis for a paper.

        Args:
            paper_id: Paper ID

        Returns:
            Analysis dictionary or None
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM analyses WHERE paper_id = ?",
                (paper_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def reset_all_analyses(self):
        """Mark all analyses as pending (for force re-analyze)."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE analyses SET analysis_status = 'pending'")
