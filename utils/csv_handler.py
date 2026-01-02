import os
import pandas as pd
from datetime import datetime
from utils.logger import get_logger

logger = get_logger('csv_handler')


class CSVHandler:
    """Handle CSV file operations for scraped data"""
    
    def __init__(self, output_dir='data'):
        """
        Initialize CSV Handler
        
        Args:
            output_dir: Directory to store CSV files
        """
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        logger.info(f"CSV Handler initialized. Output directory: {output_dir}")
    
    def save_to_csv(self, data, source_name, append=False):
        """
        Save data to CSV file
        
        Args:
            data: List of dictionaries containing scraped data
            source_name: Name of the source (e.g., 'property_finder')
            append: Whether to append to existing file or create new
        
        Returns:
            Path to saved CSV file
        """
        if not data:
            logger.warning(f"No data to save for {source_name}")
            return None
        
        # Create DataFrame
        df = pd.DataFrame(data)
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{source_name}_{timestamp}.csv"
        filepath = os.path.join(self.output_dir, filename)
        
        # Also create a "latest" version
        latest_filename = f"{source_name}_latest.csv"
        latest_filepath = os.path.join(self.output_dir, latest_filename)
        
        try:
            # Save with timestamp
            df.to_csv(filepath, index=False, encoding='utf-8')
            logger.info(f"Saved {len(df)} records to {filepath}")
            
            # Save/append to latest version
            if append and os.path.exists(latest_filepath):
                existing_df = pd.read_csv(latest_filepath)
                combined_df = pd.concat([existing_df, df], ignore_index=True)
                # Remove duplicates based on property_id and url
                if 'property_id' in combined_df.columns:
                    combined_df = combined_df.drop_duplicates(subset=['property_id'], keep='last')
                elif 'url' in combined_df.columns:
                    combined_df = combined_df.drop_duplicates(subset=['url'], keep='last')
                combined_df.to_csv(latest_filepath, index=False, encoding='utf-8')
                logger.info(f"Appended to {latest_filepath}. Total records: {len(combined_df)}")
            else:
                df.to_csv(latest_filepath, index=False, encoding='utf-8')
                logger.info(f"Created {latest_filepath}")
            
            return filepath
            
        except Exception as e:
            logger.error(f"Error saving CSV for {source_name}: {str(e)}")
            return None
    
    def load_csv(self, source_name, use_latest=True):
        """
        Load CSV file for a source
        
        Args:
            source_name: Name of the source
            use_latest: Whether to load the latest file
        
        Returns:
            DataFrame or None
        """
        try:
            if use_latest:
                filepath = os.path.join(self.output_dir, f"{source_name}_latest.csv")
            else:
                # Find most recent timestamped file
                files = [f for f in os.listdir(self.output_dir) if f.startswith(source_name)]
                if not files:
                    logger.warning(f"No CSV files found for {source_name}")
                    return None
                latest_file = sorted(files)[-1]
                filepath = os.path.join(self.output_dir, latest_file)
            
            if os.path.exists(filepath):
                df = pd.read_csv(filepath)
                logger.info(f"Loaded {len(df)} records from {filepath}")
                return df
            else:
                logger.warning(f"File not found: {filepath}")
                return None
                
        except Exception as e:
            logger.error(f"Error loading CSV for {source_name}: {str(e)}")
            return None
    
    def get_stats(self, source_name):
        """
        Get statistics for a source's data
        
        Args:
            source_name: Name of the source
        
        Returns:
            Dictionary with statistics
        """
        df = self.load_csv(source_name)
        if df is None:
            return None
        
        stats = {
            'total_records': len(df),
            'unique_properties': df['property_id'].nunique() if 'property_id' in df.columns else None,
            'date_range': {
                'first_scraped': df['scraped_at'].min() if 'scraped_at' in df.columns else None,
                'last_scraped': df['scraped_at'].max() if 'scraped_at' in df.columns else None
            }
        }
        
        # Price statistics
        if 'price' in df.columns:
            df['price_numeric'] = pd.to_numeric(df['price'], errors='coerce')
            stats['price'] = {
                'min': df['price_numeric'].min(),
                'max': df['price_numeric'].max(),
                'mean': df['price_numeric'].mean(),
                'median': df['price_numeric'].median()
            }
        
        return stats
    
    def merge_all_sources(self):
        """
        Merge data from all sources into a single CSV
        
        Returns:
            Path to merged CSV file
        """
        all_dataframes = []
        sources = ['property_finder', 'bayut', 'dubizzle']
        
        for source in sources:
            df = self.load_csv(source)
            if df is not None:
                all_dataframes.append(df)
        
        if not all_dataframes:
            logger.warning("No data to merge")
            return None
        
        # Merge all dataframes
        merged_df = pd.concat(all_dataframes, ignore_index=True)
        
        # Save merged file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"all_sources_{timestamp}.csv"
        filepath = os.path.join(self.output_dir, filename)
        
        merged_df.to_csv(filepath, index=False, encoding='utf-8')
        logger.info(f"Merged {len(merged_df)} records from {len(all_dataframes)} sources to {filepath}")
        
        return filepath