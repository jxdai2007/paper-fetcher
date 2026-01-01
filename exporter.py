"""Excel export functionality with formatting."""
import pandas as pd
import openpyxl
from openpyxl.styles import PatternFill, Font
from openpyxl.formatting.rule import CellIsRule
from datetime import datetime
from typing import List, Dict, Any
import config
from database import Database
from utils import get_logger


logger = get_logger(__name__)


class ExcelExporter:
    """Handles Excel export with formatting."""

    def __init__(self, db: Database):
        """Initialize exporter.

        Args:
            db: Database instance
        """
        self.db = db

    def export(self, output_path: str = None):
        """Generate complete Excel workbook with all sheets.

        Args:
            output_path: Path to output file (defaults to config.EXCEL_OUTPUT)
        """
        output_path = output_path or config.EXCEL_OUTPUT

        logger.info(f"Exporting to {output_path}...")

        # Create Excel writer
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            # Sheet 1: Top Candidates
            self._export_top_candidates(writer)

            # Sheet 2: Established Papers
            self._export_established_papers(writer)

            # Sheet 3: Novel Papers
            self._export_novel_papers(writer)

            # Sheet 4: All Scanned Papers
            self._export_all_papers(writer)

            # Sheet 5: Scan Statistics
            self._export_statistics(writer)

        # Apply advanced formatting
        self._apply_formatting(output_path)

        logger.info(f"Export complete: {output_path}")

    def _export_top_candidates(self, writer: pd.ExcelWriter):
        """Export top candidates sheet (score >= 65)."""
        papers = self.db.get_qualifying_papers(min_score=config.MIN_SCORE_TO_QUALIFY)
        df = self._papers_to_dataframe(papers)

        if not df.empty:
            df = df.sort_values('Score', ascending=False)

        df.to_excel(writer, sheet_name='Top Candidates', index=False)
        logger.debug(f"Exported {len(df)} top candidates")

    def _export_established_papers(self, writer: pd.ExcelWriter):
        """Export established papers (2015-2020, score >= 65)."""
        papers = self.db.get_papers_by_date_range(
            datetime(2015, 1, 1),
            datetime(2020, 12, 31),
            min_score=config.MIN_SCORE_TO_QUALIFY
        )
        df = self._papers_to_dataframe(papers)

        if not df.empty:
            df = df.sort_values('Score', ascending=False)

        df.to_excel(writer, sheet_name='Established Papers', index=False)
        logger.debug(f"Exported {len(df)} established papers")

    def _export_novel_papers(self, writer: pd.ExcelWriter):
        """Export novel papers (2023-2024, score >= 65)."""
        papers = self.db.get_papers_by_date_range(
            datetime(2023, 1, 1),
            datetime(2025, 12, 31),  # Include 2025 for future-proofing
            min_score=config.MIN_SCORE_TO_QUALIFY
        )
        df = self._papers_to_dataframe(papers)

        if not df.empty:
            df = df.sort_values('Score', ascending=False)

        df.to_excel(writer, sheet_name='Novel Papers', index=False)
        logger.debug(f"Exported {len(df)} novel papers")

    def _export_all_papers(self, writer: pd.ExcelWriter):
        """Export all scanned papers."""
        papers = self.db.get_all_papers()
        df = self._papers_to_dataframe(papers, include_failed=True)

        if not df.empty:
            df = df.sort_values('Score', ascending=False, na_position='last')

        df.to_excel(writer, sheet_name='All Scanned Papers', index=False)
        logger.debug(f"Exported {len(df)} total papers")

    def _export_statistics(self, writer: pd.ExcelWriter):
        """Export scan statistics sheet."""
        stats = self._generate_statistics()
        df = pd.DataFrame(stats)
        df.to_excel(writer, sheet_name='Scan Statistics', index=False)
        logger.debug("Exported statistics")

    def _papers_to_dataframe(
        self,
        papers: List[Dict[str, Any]],
        include_failed: bool = False
    ) -> pd.DataFrame:
        """Convert paper records to DataFrame.

        Args:
            papers: List of paper dictionaries
            include_failed: Whether to include failed analyses

        Returns:
            DataFrame with selected columns
        """
        rows = []

        for paper in papers:
            # Skip failed analyses unless explicitly including them
            if not include_failed and paper.get('analysis_status') == 'failed':
                continue

            # Handle missing pub_date
            pub_date = paper.get('pub_date')
            if isinstance(pub_date, str):
                try:
                    pub_date = datetime.fromisoformat(pub_date)
                except (ValueError, TypeError):
                    pub_date = None

            year = pub_date.year if pub_date else 'Unknown'

            rows.append({
                'Title': paper.get('title', 'N/A'),
                'arXiv_ID': paper.get('arxiv_id', 'N/A'),
                'Authors': paper.get('authors', 'N/A'),
                'Year': year,
                'Score': paper.get('project_fit_score') if paper.get('project_fit_score') is not None else 'N/A',
                'Meets_Threshold': 'Yes' if paper.get('meets_threshold') else 'No',
                'Strategy_Type': paper.get('strategy_type', 'N/A'),
                'Data_Category': paper.get('data_category', 'N/A'),
                'Data_Score': paper.get('data_requirements_score', 'N/A'),
                'Difficulty_Score': paper.get('implementation_difficulty_score', 'N/A'),
                'Reproducibility_Score': paper.get('reproducibility_score', 'N/A'),
                'Learning_Value': paper.get('learning_value_score', 'N/A'),
                'Resume_Impact': paper.get('resume_impact_score', 'N/A'),
                'Novelty_Score': paper.get('novelty_score', 'N/A'),
                'Has_Code': paper.get('has_code', 'N/A'),
                'Estimated_Hours': paper.get('estimated_hours', 'N/A'),
                'Novelty_Category': paper.get('novelty_category', 'N/A'),
                'One_Sentence_Summary': paper.get('one_sentence_summary', 'N/A'),
                'PDF_URL': paper.get('pdf_url', '')
            })

        return pd.DataFrame(rows)

    def _generate_statistics(self) -> List[Dict[str, Any]]:
        """Generate summary statistics.

        Returns:
            List of statistic dictionaries
        """
        stats = []

        # Basic counts
        total_papers = self.db.get_paper_count()
        analyzed = self.db.get_analyzed_count()
        failed = self.db.get_failed_count()
        qualifying = self.db.get_qualifying_count()
        avg_score = self.db.get_average_score()

        stats.append({'Metric': 'Total Papers Scanned', 'Value': total_papers})
        stats.append({'Metric': 'Successfully Analyzed', 'Value': analyzed})
        stats.append({'Metric': 'Failed Analysis', 'Value': failed})
        stats.append({'Metric': 'Meeting Threshold (≥65)', 'Value': qualifying})
        stats.append({'Metric': 'Average Score', 'Value': f'{avg_score:.2f}'})

        # Last scan date
        last_scan = self.db.get_last_scan_date()
        if last_scan:
            stats.append({
                'Metric': 'Last Scan Date',
                'Value': last_scan.strftime('%Y-%m-%d %H:%M:%S')
            })

        # Score distribution
        stats.append({'Metric': '', 'Value': ''})  # Blank row
        stats.append({'Metric': 'Score Distribution', 'Value': ''})

        distribution = self.db.get_score_distribution()
        for bucket, count in sorted(distribution.items()):
            stats.append({'Metric': f'  Scores {bucket}', 'Value': count})

        # Strategy type breakdown
        stats.append({'Metric': '', 'Value': ''})  # Blank row
        stats.append({'Metric': 'Strategy Type Breakdown', 'Value': ''})

        strategy_counts = self.db.get_strategy_type_counts(qualifying_only=True)
        for strategy, count in sorted(strategy_counts.items(), key=lambda x: x[1], reverse=True):
            stats.append({'Metric': f'  {strategy}', 'Value': count})

        return stats

    def _apply_formatting(self, output_path: str):
        """Apply advanced formatting using openpyxl.

        Args:
            output_path: Path to Excel file
        """
        wb = openpyxl.load_workbook(output_path)

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]

            # Skip statistics sheet for most formatting
            if sheet_name == 'Scan Statistics':
                self._format_statistics_sheet(ws)
                continue

            # Freeze top row
            ws.freeze_panes = 'A2'

            # Auto-size columns
            for column in ws.columns:
                max_length = 0
                column_letter = column[0].column_letter

                for cell in column:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))

                # Set column width (max 50 to avoid extremely wide columns)
                adjusted_width = min(max_length + 2, 50)
                ws.column_dimensions[column_letter].width = adjusted_width

            # Enable filters
            ws.auto_filter.ref = ws.dimensions

            # Apply conditional formatting to Score column
            self._apply_score_formatting(ws)

            # Apply hyperlinks to titles
            self._apply_hyperlinks(ws)

        wb.save(output_path)

    def _format_statistics_sheet(self, ws):
        """Format the statistics sheet.

        Args:
            ws: Worksheet object
        """
        # Freeze top row
        ws.freeze_panes = 'A2'

        # Bold headers
        for cell in ws[1]:
            cell.font = Font(bold=True)

        # Auto-size columns
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter

            for cell in column:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))

            adjusted_width = min(max_length + 2, 40)
            ws.column_dimensions[column_letter].width = adjusted_width

    def _apply_score_formatting(self, ws):
        """Apply conditional formatting to Score column.

        Args:
            ws: Worksheet object
        """
        # Find Score column
        score_col = None
        for cell in ws[1]:
            if cell.value == 'Score':
                score_col = cell.column_letter
                break

        if not score_col:
            return

        # Dark green: 90-120
        ws.conditional_formatting.add(
            f'{score_col}2:{score_col}{ws.max_row}',
            CellIsRule(
                operator='between',
                formula=['90', '120'],
                fill=PatternFill(start_color='00B050', end_color='00B050', fill_type='solid')
            )
        )

        # Light green: 75-89
        ws.conditional_formatting.add(
            f'{score_col}2:{score_col}{ws.max_row}',
            CellIsRule(
                operator='between',
                formula=['75', '89'],
                fill=PatternFill(start_color='92D050', end_color='92D050', fill_type='solid')
            )
        )

        # Yellow: 65-74
        ws.conditional_formatting.add(
            f'{score_col}2:{score_col}{ws.max_row}',
            CellIsRule(
                operator='between',
                formula=['65', '74'],
                fill=PatternFill(start_color='FFFF00', end_color='FFFF00', fill_type='solid')
            )
        )

    def _apply_hyperlinks(self, ws):
        """Apply hyperlinks to Title column.

        Args:
            ws: Worksheet object
        """
        # Find Title and PDF_URL columns
        title_col = None
        url_col = None

        for cell in ws[1]:
            if cell.value == 'Title':
                title_col = cell.column_letter
            elif cell.value == 'PDF_URL':
                url_col = cell.column_letter

        if not title_col or not url_col:
            return

        # Apply hyperlinks
        for row in range(2, ws.max_row + 1):
            title_cell = ws[f'{title_col}{row}']
            url_cell = ws[f'{url_col}{row}']

            if url_cell.value and url_cell.value != 'N/A':
                title_cell.hyperlink = url_cell.value
                title_cell.font = Font(color='0563C1', underline='single')
