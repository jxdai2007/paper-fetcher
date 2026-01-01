"""Configuration settings for the paper scanner."""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ============================================================================
# API Settings
# ============================================================================
ANTHROPIC_API_KEY = os.getenv('ANTHROPIC_API_KEY')
MODEL = 'claude-haiku-4-5-20251001'
MAX_RETRIES = 3
RETRY_BASE_DELAY = 1  # seconds
RETRY_MAX_DELAY = 60  # seconds

# ============================================================================
# Database and Output Paths
# ============================================================================
DATABASE_PATH = os.getenv('DATABASE_PATH', './papers.db')
EXCEL_OUTPUT = os.getenv('EXCEL_OUTPUT', './qualifying_papers.xlsx')

# ============================================================================
# Scoring Weights (Base Score)
# ============================================================================
WEIGHTS = {
    'data_requirements': 0.25,
    'implementation_difficulty': 0.20,  # Will be inverted (easier = better)
    'reproducibility': 0.25,
    'learning_value': 0.15,
    'resume_impact': 0.10,
    'novelty': 0.05
}

# ============================================================================
# Bonuses and Penalties
# ============================================================================
BONUS_HAS_CODE = 10
BONUS_TOP_VENUE = 5
BONUS_HIGH_CITATIONS_OLD = 5  # >100 citations for pre-2023 papers
BONUS_HIGH_CITATIONS_NEW = 5  # >20 citations for 2023-2024 papers
BONUS_STRATEGY_DIVERSITY = 3
PENALTY_RED_FLAGS = -10
PENALTY_PROPRIETARY_SOFTWARE = -5

# ============================================================================
# Thresholds
# ============================================================================
MIN_SCORE_TO_QUALIFY = 65

# ============================================================================
# arXiv Settings
# ============================================================================
ARXIV_CATEGORIES = ['q-fin.*']
ARXIV_KEYWORDS = [
    'machine learning',
    'deep learning',
    'trading',
    'algorithmic trading',
    'portfolio',
    'alpha',
    'strategy'
]
DEFAULT_MONTHS_BACK = 24
MAX_PAPERS_PER_QUERY = 100  # arXiv API limit

# ============================================================================
# Analysis Prompt Template
# ============================================================================
ANALYSIS_PROMPT_TEMPLATE = """You are evaluating a quantitative finance research paper for a student's trading platform project.

Paper Title: {title}
Publication Date: {pub_date}
Abstract: {abstract}

Evaluate this paper across 6 dimensions for project fit. Respond with ONLY valid JSON (no markdown, no code blocks):

{{
  "data_requirements": {{
    "score": 1-10,
    "category": "free|paid_cheap|paid_expensive|exotic|unclear",
    "specific_data": "what data sources are needed",
    "reasoning": "why this score"
  }},
  "implementation_difficulty": {{
    "score": 1-10,
    "estimated_hours": "10h|50h|200h|500h+",
    "key_challenges": "main implementation challenges",
    "reasoning": "why this score"
  }},
  "reproducibility": {{
    "score": 1-10,
    "has_code": "yes|no|partial|unclear",
    "methodology_clarity": "clear|moderate|vague",
    "missing_details": "what's unclear or missing",
    "reasoning": "why this score"
  }},
  "learning_value": {{
    "score": 1-10,
    "key_concepts": "what you'd learn implementing this",
    "transferability": "how applicable to other strategies",
    "reasoning": "why this score"
  }},
  "resume_impact": {{
    "score": 1-10,
    "venue_prestige": "top_tier|good|moderate|unknown",
    "industry_relevance": "high|medium|low",
    "reasoning": "why this score"
  }},
  "novelty": {{
    "score": 1-10,
    "category": "novel_2023_2024|established_2015_2020|incremental|speculative",
    "innovation": "what's new or established about this",
    "reasoning": "why this score"
  }},
  "strategy_type": "momentum|mean_reversion|ml_prediction|sentiment|microstructure|portfolio_optimization|risk_management|ensemble|other",
  "red_flags": ["list any concerns: overfitting, unrealistic claims, etc"],
  "one_sentence_summary": "the core trading strategy/alpha in plain English"
}}

Scoring guidelines:
- Data: 10=free public data (Yahoo Finance, FRED), 1=impossible to obtain
- Difficulty: 10=undergrad level (basic regression), 1=PhD required (novel architecture)
- Reproducibility: 10=can replicate exactly with all details, 1=impossible to reproduce
- Learning: 10=teaches fundamental concepts applicable broadly, 1=trivial or overly narrow
- Resume: 10=impressive to top quant firms (novel, rigorous), 1=won't help career
- Novelty: 10=perfect balance of new+proven, 1=too old/obvious or too speculative"""

# ============================================================================
# Version Tracking
# ============================================================================
SCORING_VERSION = 1  # Increment when scoring criteria change

# ============================================================================
# Validation
# ============================================================================
def validate_config():
    """Validate configuration on import."""
    errors = []

    # Check API key
    if not ANTHROPIC_API_KEY:
        errors.append("ANTHROPIC_API_KEY not set in environment")

    # Check weights sum to 1.0
    weight_sum = sum(WEIGHTS.values())
    if abs(weight_sum - 1.0) > 0.001:
        errors.append(f"Weights must sum to 1.0 (current sum: {weight_sum})")

    # Check database path is writable
    db_dir = os.path.dirname(DATABASE_PATH) or '.'
    if not os.path.exists(db_dir):
        errors.append(f"Database directory does not exist: {db_dir}")
    elif not os.access(db_dir, os.W_OK):
        errors.append(f"Database directory is not writable: {db_dir}")

    if errors:
        raise ValueError("Configuration errors:\n" + "\n".join(f"  - {e}" for e in errors))

# Validate on import (only if not in test mode)
if os.getenv('SKIP_CONFIG_VALIDATION') != '1':
    try:
        validate_config()
    except ValueError:
        # Don't fail on import if API key missing (allow --help, etc.)
        pass
