# Quantitative Finance Paper Scanner

An automated tool for discovering, analyzing, and ranking arXiv quantitative finance research papers using Claude AI. Built to help find the best papers to implement for your quantitative trading platform.

## Features

- **Automated Paper Fetching**: Fetches papers from arXiv q-fin.* categories based on keywords
- **AI-Powered Analysis**: Uses Claude Haiku to analyze papers across 6 dimensions
- **Multi-Criteria Scoring**: Scores based on data requirements, implementation difficulty, reproducibility, learning value, resume impact, and novelty
- **Incremental Scanning**: Only fetches and analyzes new papers since last run
- **Excel Reports**: Generates formatted Excel spreadsheets with 5 worksheets
- **Resumable**: Interrupt-safe design allows resuming interrupted scans
- **Cost Efficient**: Uses Claude Haiku (~$0.003 per paper)

## Scoring Methodology

Papers are scored on a 0-120 scale based on:

### Base Score Components (0-100)
- **Data Requirements (25%)**: 10 = free public data, 1 = impossible to obtain
- **Implementation Difficulty (20%)**: 10 = undergrad level, 1 = PhD required (inverted: easier is better)
- **Reproducibility (25%)**: 10 = can replicate exactly, 1 = impossible
- **Learning Value (15%)**: 10 = teaches fundamental concepts, 1 = trivial/narrow
- **Resume Impact (10%)**: 10 = impressive to top firms, 1 = won't help
- **Novelty (5%)**: 10 = perfect balance of new+proven, 1 = too old or too speculative

### Bonuses and Penalties
- **+10**: Code available
- **+5**: Top-tier venue (Journal of Finance, NeurIPS, etc.)
- **+3**: Diversity bonus (first paper of its strategy type among qualifying papers)
- **-10**: Red flags (overfitting, unrealistic claims, data snooping)
- **-5**: Proprietary software required

### Qualification Threshold
Papers scoring **≥65** are considered "qualifying" and appear in the top candidates sheets.

## Installation

1. **Clone or download this repository**

2. **Install dependencies**:
```bash
pip install -r requirements.txt
```

3. **Set up your API key**:
```bash
# Create .env file from template
cp .env.template .env

# Edit .env and add your Anthropic API key
# ANTHROPIC_API_KEY=your-key-here
```

Or set environment variable directly:
```bash
export ANTHROPIC_API_KEY='your-key-here'
```

## Usage

### Test Mode
Test the setup with 5 papers:
```bash
python main.py --test
```

### Initial Scan
Fetch and analyze papers from the last 24 months:
```bash
python main.py --initial --months-back 24
```

This will:
- Fetch ~500 papers from arXiv (q-fin.* with ML/trading keywords)
- Analyze each with Claude (~8-10 minutes)
- Calculate scores and apply bonuses
- Export to `qualifying_papers.xlsx`
- Cost: ~$1.50

### Update Scan
Fetch only new papers since last scan (run this weekly):
```bash
python main.py --update
```

With high-score notifications:
```bash
python main.py --update --notify-if-score-above 80
```

### Rescore Papers
Recalculate scores after changing weights in `config.py`:
```bash
python main.py --rescore
```

### Force Re-analyze
Re-analyze all papers (useful if you update the analysis prompt):
```bash
python main.py --force-reanalyze
```

### Resume Interrupted Scan
If a scan is interrupted (Ctrl+C), resume with:
```bash
python main.py --resume
```

### Verbose Output
Show detailed progress and debug information:
```bash
python main.py --test --verbose
```

## Output

The tool generates `qualifying_papers.xlsx` with 5 worksheets:

1. **Top Candidates**: All papers scoring ≥65, sorted by score
2. **Established Papers**: 2015-2020 papers scoring ≥65
3. **Novel Papers**: 2023-2024 papers scoring ≥65
4. **All Scanned Papers**: Complete list including low-scoring papers
5. **Scan Statistics**: Summary metrics and breakdowns

### Excel Features
- Color-coded scores (green for 90+, light green for 75-89, yellow for 65-74)
- Clickable paper titles (link directly to arXiv PDF)
- Frozen headers and auto-sized columns
- Filterable columns
- One-sentence summaries of each paper's strategy

## Configuration

Edit `config.py` to customize:

### Scoring Weights
```python
WEIGHTS = {
    'data_requirements': 0.25,
    'implementation_difficulty': 0.20,
    'reproducibility': 0.25,
    'learning_value': 0.15,
    'resume_impact': 0.10,
    'novelty': 0.05
}
```

### Bonuses and Penalties
```python
BONUS_HAS_CODE = 10
BONUS_TOP_VENUE = 5
BONUS_STRATEGY_DIVERSITY = 3
PENALTY_RED_FLAGS = -10
PENALTY_PROPRIETARY_SOFTWARE = -5
```

### Qualification Threshold
```python
MIN_SCORE_TO_QUALIFY = 65  # Adjust based on your standards
```

### arXiv Keywords
```python
ARXIV_KEYWORDS = [
    'machine learning',
    'deep learning',
    'trading',
    'algorithmic trading',
    'portfolio',
    'alpha',
    'strategy'
]
```

## Database

Papers and analyses are stored in `papers.db` (SQLite). The database tracks:
- All fetched papers (title, authors, abstract, arXiv ID, etc.)
- Claude's analysis for each paper
- Calculated scores and bonuses
- Last scan date (for incremental updates)

**Never delete `papers.db`** unless you want to start fresh. The database prevents re-analyzing papers you've already processed.

## Strategy Types

Papers are classified into strategy types:
- `momentum`: Trend-following strategies
- `mean_reversion`: Mean reversion strategies
- `ml_prediction`: Machine learning prediction models
- `sentiment`: Sentiment analysis strategies
- `microstructure`: Market microstructure strategies
- `portfolio_optimization`: Portfolio optimization techniques
- `risk_management`: Risk management approaches
- `ensemble`: Ensemble or multi-strategy approaches
- `other`: Doesn't fit standard categories

The diversity bonus encourages variety across strategy types in your shortlist.

## Typical Workflow

1. **Initial Setup** (one-time):
   ```bash
   pip install -r requirements.txt
   cp .env.template .env
   # Add your ANTHROPIC_API_KEY to .env
   ```

2. **Initial Scan** (one-time):
   ```bash
   python main.py --initial --months-back 24
   # Takes 30-60 min, costs ~$1.50
   ```

3. **Review Results**:
   - Open `qualifying_papers.xlsx`
   - Sort by "Score" column
   - Review "Top Candidates" sheet
   - Pick top 2 established + top 2 novel papers

4. **Weekly Updates**:
   ```bash
   python main.py --update
   # Takes 2-3 min, costs ~$0.10
   ```

5. **Adjust Weights** (optional):
   - Edit `config.py` to change scoring weights
   - Run `python main.py --rescore`

6. **Check for High Scores**:
   ```bash
   python main.py --update --notify-if-score-above 80
   # Highlights exceptional papers
   ```

## Troubleshooting

### "ANTHROPIC_API_KEY not set"
Set your API key in `.env` file or environment variable:
```bash
export ANTHROPIC_API_KEY='your-key-here'
```

### "No papers found"
- Check your internet connection
- Verify arXiv is accessible
- Try with `--verbose` to see detailed logs
- Check `paper_scanner.log` for errors

### Analysis failures
- Claude API may occasionally fail (timeout, rate limit)
- Failed papers are marked in database and skipped
- Run `--resume` to retry failed papers
- Check logs for specific error messages

### Empty Excel file
- Run `--rescore` to recalculate scores
- Check that papers were successfully analyzed in database:
  ```bash
  sqlite3 papers.db "SELECT COUNT(*) FROM analyses WHERE analysis_status='success';"
  ```

### "Weights must sum to 1.0"
If you modify weights in `config.py`, ensure they sum to exactly 1.0:
```python
# Example: 0.25 + 0.20 + 0.25 + 0.15 + 0.10 + 0.05 = 1.0
```

## Cost Estimates

Using Claude Haiku (claude-haiku-4-5-20251001):
- **Per paper**: ~$0.003 (1000 input + 2000 output tokens)
- **Initial scan (500 papers)**: ~$1.50
- **Daily update (~5 papers)**: ~$0.015
- **Weekly update (~30 papers)**: ~$0.10

Costs are minimal and scale linearly with the number of papers analyzed.

## Project Structure

```
paper-fetcher/
├── config.py              # Configuration settings
├── database.py            # SQLite database operations
├── utils.py               # Utility functions
├── analyzer.py            # Claude API integration
├── scorer.py              # Scoring logic
├── exporter.py            # Excel export
├── main.py                # CLI entry point
├── fetchers/
│   └── arxiv_fetcher.py   # arXiv API integration
├── requirements.txt       # Dependencies
├── README.md              # This file
├── .env.template          # Environment variable template
└── .gitignore             # Git ignore rules
```

## Future Enhancements

Potential features to add:
- [ ] Citation tracking via Semantic Scholar API
- [ ] Email notifications for high-scoring papers
- [ ] Web dashboard for browsing papers
- [ ] PDF download and local storage
- [ ] Paper clustering using embeddings
- [ ] Custom scoring profiles
- [ ] Multi-category support (beyond q-fin)

## License

This project is provided as-is for personal use. Modify and extend as needed for your quantitative trading research.

## Credits

Built with:
- [arXiv API](https://arxiv.org/help/api) for paper metadata
- [Claude API](https://www.anthropic.com/api) for intelligent analysis
- [pandas](https://pandas.pydata.org/) and [openpyxl](https://openpyxl.readthedocs.io/) for Excel export
