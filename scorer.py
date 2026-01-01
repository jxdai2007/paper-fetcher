"""Scoring and ranking logic for papers."""
import json
from typing import Dict, Any, Tuple
from datetime import datetime
import config
from database import Database
from utils import get_logger, is_novel_paper


logger = get_logger(__name__)


class Scorer:
    """Handles score calculation and bonuses/penalties."""

    def __init__(self, db: Database):
        """Initialize scorer.

        Args:
            db: Database instance
        """
        self.db = db

    def calculate_base_score(self, analysis: Dict[str, Any]) -> float:
        """Calculate base score from weighted components.

        Args:
            analysis: Analysis dictionary with all score fields

        Returns:
            Base score (0-100)
        """
        # Extract scores from nested structure
        data_score = analysis.get('data_requirements_score', 0)
        impl_score = analysis.get('implementation_difficulty_score', 0)
        repro_score = analysis.get('reproducibility_score', 0)
        learning_score = analysis.get('learning_value_score', 0)
        resume_score = analysis.get('resume_impact_score', 0)
        novelty_score = analysis.get('novelty_score', 0)

        # Calculate weighted sum
        # Note: Implementation difficulty is inverted (easier = better)
        base_score = (
            data_score * config.WEIGHTS['data_requirements'] +
            (11 - impl_score) * config.WEIGHTS['implementation_difficulty'] +
            repro_score * config.WEIGHTS['reproducibility'] +
            learning_score * config.WEIGHTS['learning_value'] +
            resume_score * config.WEIGHTS['resume_impact'] +
            novelty_score * config.WEIGHTS['novelty']
        ) * 10

        return round(base_score, 2)

    def calculate_bonuses(
        self,
        analysis: Dict[str, Any],
        paper: Dict[str, Any]
    ) -> Tuple[float, Dict[str, float]]:
        """Calculate all applicable bonuses and penalties.

        Args:
            analysis: Analysis dictionary
            paper: Paper dictionary

        Returns:
            Tuple of (total_bonus, breakdown_dict)
        """
        bonuses = {}

        # Code availability bonus
        has_code = analysis.get('has_code', '').lower()
        if has_code == 'yes':
            bonuses['has_code'] = config.BONUS_HAS_CODE

        # Venue prestige bonus
        venue_prestige = analysis.get('venue_prestige', '').lower()
        if venue_prestige == 'top_tier':
            bonuses['top_venue'] = config.BONUS_TOP_VENUE

        # Citation count bonus (skip for now since citations are NULL)
        citation_count = paper.get('citation_count')
        if citation_count:
            pub_date = paper.get('pub_date')
            if isinstance(pub_date, str):
                pub_date = datetime.fromisoformat(pub_date)

            if is_novel_paper(pub_date):
                if citation_count > 20:
                    bonuses['high_citations'] = config.BONUS_HIGH_CITATIONS_NEW
            else:
                if citation_count > 100:
                    bonuses['high_citations'] = config.BONUS_HIGH_CITATIONS_OLD

        # Red flags penalty
        red_flags = analysis.get('red_flags', [])
        if isinstance(red_flags, str):
            try:
                red_flags = json.loads(red_flags)
            except json.JSONDecodeError:
                red_flags = []

        if red_flags and len(red_flags) > 0:
            bonuses['red_flags'] = config.PENALTY_RED_FLAGS

        # Proprietary software penalty
        if self._has_proprietary_requirement(analysis):
            bonuses['proprietary_software'] = config.PENALTY_PROPRIETARY_SOFTWARE

        total = sum(bonuses.values())
        return total, bonuses

    def apply_diversity_bonus(self) -> int:
        """Apply diversity bonus to qualifying papers.

        CRITICAL: Only applies to papers with score >= MIN_SCORE_TO_QUALIFY

        Algorithm:
        1. Get all qualifying papers (score >= 65), sorted by score DESC
        2. Track seen strategy types
        3. For first occurrence of each strategy type, add +3 bonus
        4. Update scores in database

        Returns:
            Number of papers that received diversity bonus
        """
        # Get all qualifying papers
        qualifying_papers = self.db.get_qualifying_papers(
            min_score=config.MIN_SCORE_TO_QUALIFY
        )

        seen_strategies = set()
        updates = []

        for paper in qualifying_papers:
            strategy = paper.get('strategy_type')
            if not strategy:
                continue

            # Check if this is first occurrence of this strategy
            if strategy not in seen_strategies:
                seen_strategies.add(strategy)

                # Calculate new score with diversity bonus
                current_score = paper.get('project_fit_score', 0)
                new_score = current_score + config.BONUS_STRATEGY_DIVERSITY

                updates.append({
                    'paper_id': paper['id'],
                    'new_score': new_score,
                    'strategy': strategy
                })

        # Apply updates
        for update in updates:
            self.db.update_score(update['paper_id'], update['new_score'])
            logger.debug(
                f"Diversity bonus: +{config.BONUS_STRATEGY_DIVERSITY} for "
                f"strategy '{update['strategy']}' (paper_id: {update['paper_id']})"
            )

        logger.info(f"Applied diversity bonus to {len(updates)} papers")
        return len(updates)

    def score_paper(self, paper_id: int) -> Tuple[float, bool]:
        """Calculate complete score for a paper.

        Args:
            paper_id: Paper ID

        Returns:
            Tuple of (final_score, meets_threshold)
        """
        # Get paper and analysis
        paper = self.db.get_paper(paper_id)
        analysis = self.db.get_analysis(paper_id)

        if not paper or not analysis:
            logger.warning(f"Cannot score paper {paper_id}: missing data")
            return 0.0, False

        # Calculate base score
        base_score = self.calculate_base_score(analysis)

        # Calculate bonuses/penalties
        bonus_total, bonus_breakdown = self.calculate_bonuses(analysis, paper)

        # Final score (clamped to 0-120)
        final_score = max(0, min(120, base_score + bonus_total))
        meets_threshold = final_score >= config.MIN_SCORE_TO_QUALIFY

        # Update analysis with score
        analysis['project_fit_score'] = final_score
        analysis['meets_threshold'] = 1 if meets_threshold else 0
        analysis['bonus_breakdown'] = bonus_breakdown

        # Save updated analysis
        self.db.save_analysis(paper_id, analysis)

        logger.debug(
            f"Scored paper {paper_id}: base={base_score:.1f}, "
            f"bonus={bonus_total:.1f}, final={final_score:.1f}"
        )

        return final_score, meets_threshold

    def rescore_all(self):
        """Recalculate scores for all analyzed papers.

        Used when scoring weights or criteria change.
        """
        logger.info("Rescoring all analyzed papers...")

        # Get all papers with successful analyses
        papers = self.db.get_all_analyzed_papers()

        for paper in papers:
            self.score_paper(paper['id'])

        # Apply diversity bonus (second pass)
        diversity_count = self.apply_diversity_bonus()

        logger.info(
            f"Rescoring complete: {len(papers)} papers, "
            f"{diversity_count} diversity bonuses"
        )

    def _has_proprietary_requirement(self, analysis: Dict[str, Any]) -> bool:
        """Check if paper requires proprietary software.

        Args:
            analysis: Analysis dictionary

        Returns:
            True if proprietary software detected
        """
        proprietary_keywords = [
            'bloomberg',
            'matlab',
            'proprietary',
            'commercial license',
            'paid software'
        ]

        # Check key_challenges and missing_details fields
        key_challenges = (analysis.get('key_challenges') or '').lower()
        missing_details = (analysis.get('missing_details') or '').lower()
        text = key_challenges + ' ' + missing_details

        return any(keyword in text for keyword in proprietary_keywords)
