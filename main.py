#!/usr/bin/env python3
"""
Real Estate Scraper - Main Entry Point
Run scrapers from command line interface
"""

import argparse
import yaml
import os
from datetime import datetime
from scrapers.property_finder import PropertyFinderScraper
from scrapers.bayut import BayutScraper
from scrapers.dubizzle import DubizzleScraper
from utils.csv_handler import CSVHandler
from utils.google_sheets import GoogleSheetsHandler
from utils.logger import setup_logger

# Setup main logger
logger = setup_logger('main')


def load_config(config_path='config/settings.yaml'):
    """Load configuration from YAML file"""
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        logger.info(f"Configuration loaded from {config_path}")
        return config
    except FileNotFoundError:
        logger.error(f"Configuration file not found: {config_path}")
        raise
    except yaml.YAMLError as e:
        logger.error(f"Error parsing configuration file: {str(e)}")
        raise


def get_scraper(source_name, config):
    """
    Get scraper instance for a given source
    
    Args:
        source_name: Name of the source (property_finder, bayut, dubizzle)
        config: Full configuration dictionary
    
    Returns:
        Scraper instance or None
    """
    general_config = config.get('general', {})
    scraper_configs = config.get('scrapers', {})
    source_config = scraper_configs.get(source_name, {})
    
    if not source_config.get('enabled', False):
        logger.warning(f"{source_name} is disabled in configuration")
        return None
    
    # Merge general config with source-specific config
    merged_config = {**general_config, **source_config}
    
    scrapers = {
        'property_finder': PropertyFinderScraper,
        'bayut': BayutScraper,
        'dubizzle': DubizzleScraper
    }
    
    scraper_class = scrapers.get(source_name)
    if not scraper_class:
        logger.error(f"Unknown scraper: {source_name}")
        return None
    
    return scraper_class(merged_config)


def run_scraper(source_name, config, csv_handler, sheets_handler=None):
    """
    Run scraper for a single source
    
    Args:
        source_name: Name of the source to scrape
        config: Configuration dictionary
        csv_handler: CSVHandler instance
        sheets_handler: GoogleSheetsHandler instance (optional)
    
    Returns:
        Dictionary with scraping results
    """
    logger.info(f"{'='*60}")
    logger.info(f"Starting scraper: {source_name.upper()}")
    logger.info(f"{'='*60}")
    
    start_time = datetime.now()
    
    try:
        # Get scraper instance
        scraper = get_scraper(source_name, config)
        if not scraper:
            return {
                'source': source_name,
                'status': 'skipped',
                'records': 0,
                'error': 'Scraper disabled or not found'
            }
        
        # Run scraper
        logger.info(f"Scraping {source_name}...")
        listings = scraper.scrape_listings()
        
        if not listings:
            logger.warning(f"No data scraped from {source_name}")
            return {
                'source': source_name,
                'status': 'completed',
                'records': 0,
                'error': 'No listings found'
            }
        
        # Save to CSV
        logger.info(f"Saving {len(listings)} listings to CSV...")
        csv_path = csv_handler.save_to_csv(listings, source_name)
        
        # Sync to Google Sheets if handler provided
        if sheets_handler:
            logger.info(f"Syncing to Google Sheets...")
            sheet_name = config.get('google_sheets', {}).get('sheet_names', {}).get(source_name, source_name)
            sheets_handler.sync_dataframe(
                csv_handler.load_csv(source_name),
                sheet_name,
                mode='replace'
            )
        
        duration = (datetime.now() - start_time).total_seconds()
        logger.info(f"✓ {source_name} completed successfully in {duration:.2f}s")
        
        return {
            'source': source_name,
            'status': 'success',
            'records': len(listings),
            'csv_path': csv_path,
            'duration': duration
        }
        
    except Exception as e:
        logger.error(f"Error scraping {source_name}: {str(e)}", exc_info=True)
        return {
            'source': source_name,
            'status': 'error',
            'records': 0,
            'error': str(e)
        }


def main():
    """Main function"""
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description='Real Estate Scraper - Scrape property listings from UAE real estate websites'
    )
    parser.add_argument(
        '--sources',
        nargs='+',
        choices=['property_finder', 'bayut', 'dubizzle', 'all'],
        default=['all'],
        help='Sources to scrape (default: all)'
    )
    parser.add_argument(
        '--no-sheets',
        action='store_true',
        help='Skip Google Sheets sync'
    )
    parser.add_argument(
        '--config',
        default='config/settings.yaml',
        help='Path to configuration file'
    )
    parser.add_argument(
        '--merge',
        action='store_true',
        help='Merge all sources into single CSV after scraping'
    )
    
    args = parser.parse_args()
    
    # Print banner
    print("\n" + "="*60)
    print("      REAL ESTATE SCRAPER")
    print("      UAE Property Listings")
    print("="*60 + "\n")
    
    # Load configuration
    try:
        config = load_config(args.config)
    except Exception as e:
        logger.error(f"Failed to load configuration: {str(e)}")
        return
    
    # Initialize CSV handler
    output_dir = config.get('general', {}).get('output_dir', 'data')
    csv_handler = CSVHandler(output_dir)
    
    # Initialize Google Sheets handler (if not disabled)
    sheets_handler = None
    if not args.no_sheets:
        try:
            gs_config = config.get('google_sheets', {})
            credentials_file = gs_config.get('credentials_file')
            spreadsheet_name = gs_config.get('spreadsheet_name', 'Real Estate Scraper Data')
            
            if os.path.exists(credentials_file):
                sheets_handler = GoogleSheetsHandler(credentials_file, spreadsheet_name)
                logger.info(f"Google Sheets URL: {sheets_handler.get_spreadsheet_url()}")
            else:
                logger.warning(f"Google credentials not found: {credentials_file}")
                logger.warning("Skipping Google Sheets sync")
        except Exception as e:
            logger.error(f"Failed to initialize Google Sheets: {str(e)}")
            logger.warning("Continuing without Google Sheets sync")
    
    # Determine which sources to scrape
    if 'all' in args.sources:
        sources = ['property_finder', 'bayut', 'dubizzle']
    else:
        sources = args.sources
    
    logger.info(f"Will scrape: {', '.join(sources)}")
    
    # Run scrapers
    results = []
    for source in sources:
        result = run_scraper(source, config, csv_handler, sheets_handler)
        results.append(result)
    
    # Merge CSVs if requested
    if args.merge and len(sources) > 1:
        logger.info("\nMerging all sources into single CSV...")
        merged_path = csv_handler.merge_all_sources()
        if merged_path:
            logger.info(f"✓ Merged CSV saved to: {merged_path}")
    
    # Create summary sheet
    if sheets_handler:
        logger.info("\nCreating summary sheet...")
        stats = {}
        for source in sources:
            stats[source] = csv_handler.get_stats(source)
        sheets_handler.create_summary_sheet(stats)
    
    # Print summary
    print("\n" + "="*60)
    print("SCRAPING SUMMARY")
    print("="*60)
    
    total_records = 0
    for result in results:
        status_symbol = "✓" if result['status'] == 'success' else "✗"
        print(f"{status_symbol} {result['source']}: {result['records']} records - {result['status']}")
        total_records += result['records']
    
    print(f"\nTotal records scraped: {total_records}")
    print(f"Output directory: {output_dir}")
    
    if sheets_handler:
        print(f"Google Sheets: {sheets_handler.get_spreadsheet_url()}")
    
    print("\n" + "="*60 + "\n")
    logger.info("Scraping completed!")


if __name__ == '__main__':
    main()