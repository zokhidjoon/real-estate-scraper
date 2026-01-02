import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
from datetime import datetime
from utils.logger import get_logger

logger = get_logger('google_sheets')


class GoogleSheetsHandler:
    """Handle Google Sheets synchronization"""
    
    SCOPES = [
        'https://www.googleapis.com/auth/spreadsheets',
        'https://www.googleapis.com/auth/drive'
    ]
    
    def __init__(self, credentials_file, spreadsheet_name):
        """
        Initialize Google Sheets Handler
        
        Args:
            credentials_file: Path to Google service account credentials JSON
            spreadsheet_name: Name of the spreadsheet to use
        """
        self.credentials_file = credentials_file
        self.spreadsheet_name = spreadsheet_name
        self.client = None
        self.spreadsheet = None
        
        try:
            self._authenticate()
            logger.info("Google Sheets authentication successful")
        except Exception as e:
            logger.error(f"Failed to authenticate with Google Sheets: {str(e)}")
            raise
    
    def _authenticate(self):
        """Authenticate with Google Sheets API"""
        try:
            creds = Credentials.from_service_account_file(
                self.credentials_file,
                scopes=self.SCOPES
            )
            self.client = gspread.authorize(creds)
            
            # Try to open existing spreadsheet or create new one
            try:
                self.spreadsheet = self.client.open(self.spreadsheet_name)
                logger.info(f"Opened existing spreadsheet: {self.spreadsheet_name}")
            except gspread.SpreadsheetNotFound:
                self.spreadsheet = self.client.create(self.spreadsheet_name)
                logger.info(f"Created new spreadsheet: {self.spreadsheet_name}")
                
        except FileNotFoundError:
            logger.error(f"Credentials file not found: {self.credentials_file}")
            raise
        except Exception as e:
            logger.error(f"Authentication error: {str(e)}")
            raise
    
    def sync_dataframe(self, df, sheet_name, mode='replace'):
        """
        Sync DataFrame to Google Sheet
        
        Args:
            df: pandas DataFrame to sync
            sheet_name: Name of the sheet/tab
            mode: 'replace' to overwrite, 'append' to add rows
        
        Returns:
            Boolean indicating success
        """
        if df is None or df.empty:
            logger.warning(f"Empty DataFrame, skipping sync for {sheet_name}")
            return False
        
        try:
            # Get or create worksheet
            try:
                worksheet = self.spreadsheet.worksheet(sheet_name)
                if mode == 'replace':
                    worksheet.clear()
                    logger.info(f"Cleared existing data in sheet: {sheet_name}")
            except gspread.WorksheetNotFound:
                worksheet = self.spreadsheet.add_worksheet(
                    title=sheet_name,
                    rows=str(len(df) + 100),
                    cols=str(len(df.columns))
                )
                logger.info(f"Created new sheet: {sheet_name}")
            
            # Prepare data
            data = [df.columns.tolist()] + df.fillna('').values.tolist()
            
            if mode == 'replace':
                # Update all at once
                worksheet.update('A1', data)
                logger.info(f"Synced {len(df)} rows to sheet '{sheet_name}' (replace mode)")
            else:
                # Append mode
                existing_rows = len(worksheet.get_all_values())
                if existing_rows == 0:
                    # Empty sheet, add headers
                    worksheet.update('A1', data)
                else:
                    # Append without headers
                    start_row = existing_rows + 1
                    worksheet.update(f'A{start_row}', data[1:])
                logger.info(f"Appended {len(df)} rows to sheet '{sheet_name}'")
            
            # Format header row
            worksheet.format('A1:Z1', {
                'textFormat': {'bold': True},
                'backgroundColor': {'red': 0.9, 'green': 0.9, 'blue': 0.9}
            })
            
            return True
            
        except Exception as e:
            logger.error(f"Error syncing to Google Sheets ({sheet_name}): {str(e)}")
            return False
    
    def sync_csv(self, csv_path, sheet_name, mode='replace'):
        """
        Sync CSV file to Google Sheet
        
        Args:
            csv_path: Path to CSV file
            sheet_name: Name of the sheet/tab
            mode: 'replace' or 'append'
        
        Returns:
            Boolean indicating success
        """
        try:
            df = pd.read_csv(csv_path)
            return self.sync_dataframe(df, sheet_name, mode)
        except Exception as e:
            logger.error(f"Error reading CSV {csv_path}: {str(e)}")
            return False
    
    def get_spreadsheet_url(self):
        """Get the URL of the spreadsheet"""
        if self.spreadsheet:
            return f"https://docs.google.com/spreadsheets/d/{self.spreadsheet.id}"
        return None
    
    def create_summary_sheet(self, stats_dict):
        """
        Create a summary sheet with scraping statistics
        
        Args:
            stats_dict: Dictionary with statistics for each source
        """
        try:
            sheet_name = "Summary"
            
            # Prepare summary data
            summary_data = [
                ['Real Estate Scraper - Summary'],
                ['Last Updated', datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
                [''],
                ['Source', 'Total Records', 'Unique Properties', 'Avg Price', 'Min Price', 'Max Price']
            ]
            
            for source, stats in stats_dict.items():
                if stats:
                    row = [
                        source.replace('_', ' ').title(),
                        stats.get('total_records', 0),
                        stats.get('unique_properties', 0),
                        f"{stats.get('price', {}).get('mean', 0):,.0f}" if stats.get('price') else 'N/A',
                        f"{stats.get('price', {}).get('min', 0):,.0f}" if stats.get('price') else 'N/A',
                        f"{stats.get('price', {}).get('max', 0):,.0f}" if stats.get('price') else 'N/A'
                    ]
                    summary_data.append(row)
            
            # Get or create summary worksheet
            try:
                worksheet = self.spreadsheet.worksheet(sheet_name)
                worksheet.clear()
            except gspread.WorksheetNotFound:
                worksheet = self.spreadsheet.add_worksheet(title=sheet_name, rows=100, cols=10)
            
            # Update data
            worksheet.update('A1', summary_data)
            
            # Format
            worksheet.format('A1', {
                'textFormat': {'bold': True, 'fontSize': 14},
            })
            worksheet.format('A4:F4', {
                'textFormat': {'bold': True},
                'backgroundColor': {'red': 0.2, 'green': 0.6, 'blue': 0.9}
            })
            
            logger.info("Summary sheet created successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error creating summary sheet: {str(e)}")
            return False