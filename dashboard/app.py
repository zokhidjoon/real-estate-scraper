"""
Real Estate Scraper - Web Dashboard
Flask application for running scrapers via web interface
"""

from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import threading
import yaml
import os
import sys

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scrapers.property_finder import PropertyFinderScraper
from scrapers.bayut import BayutScraper
from scrapers.dubizzle import DubizzleScraper
from utils.csv_handler import CSVHandler
from utils.google_sheets import GoogleSheetsHandler
from utils.logger import setup_logger

app = Flask(__name__)
app.config['SECRET_KEY'] = 'real-estate-scraper-secret-key'
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

logger = setup_logger('dashboard')

# Global state
scraper_status = {
    'property_finder': 'idle',
    'bayut': 'idle',
    'dubizzle': 'idle'
}

scraper_results = {
    'property_finder': None,
    'bayut': None,
    'dubizzle': None
}


def load_config():
    """Load configuration"""
    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'settings.yaml')
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def get_scraper(source_name, config):
    """Get scraper instance"""
    general_config = config.get('general', {})
    scraper_configs = config.get('scrapers', {})
    source_config = scraper_configs.get(source_name, {})
    
    merged_config = {**general_config, **source_config}
    
    scrapers = {
        'property_finder': PropertyFinderScraper,
        'bayut': BayutScraper,
        'dubizzle': DubizzleScraper
    }
    
    scraper_class = scrapers.get(source_name)
    return scraper_class(merged_config) if scraper_class else None


def run_scraper_async(source_name):
    """Run scraper in background thread"""
    global scraper_status, scraper_results
    
    try:
        # Update status
        scraper_status[source_name] = 'running'
        socketio.emit('status_update', {
            'source': source_name,
            'status': 'running',
            'message': f'Starting {source_name} scraper...'
        })
        
        # Load config
        config = load_config()
        
        # Initialize handlers
        output_dir = config.get('general', {}).get('output_dir', 'data')
        csv_handler = CSVHandler(output_dir)
        
        # Initialize Google Sheets handler
        sheets_handler = None
        try:
            gs_config = config.get('google_sheets', {})
            credentials_file = gs_config.get('credentials_file')
            spreadsheet_name = gs_config.get('spreadsheet_name', 'Real Estate Scraper Data')
            
            creds_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), credentials_file)
            if os.path.exists(creds_path):
                sheets_handler = GoogleSheetsHandler(creds_path, spreadsheet_name)
        except Exception as e:
            logger.warning(f"Could not initialize Google Sheets: {str(e)}")
        
        # Get and run scraper
        scraper = get_scraper(source_name, config)
        if not scraper:
            raise Exception(f"Scraper not found: {source_name}")
        
        socketio.emit('status_update', {
            'source': source_name,
            'status': 'running',
            'message': f'Scraping listings from {source_name}...'
        })
        
        listings = scraper.scrape_listings()
        
        if not listings:
            scraper_status[source_name] = 'completed'
            scraper_results[source_name] = {
                'status': 'completed',
                'records': 0,
                'message': 'No listings found'
            }
            socketio.emit('status_update', {
                'source': source_name,
                'status': 'completed',
                'message': 'No listings found',
                'records': 0
            })
            return
        
        # Save to CSV
        socketio.emit('status_update', {
            'source': source_name,
            'status': 'running',
            'message': f'Saving {len(listings)} records to CSV...'
        })
        
        csv_path = csv_handler.save_to_csv(listings, source_name)
        
        # Sync to Google Sheets
        if sheets_handler:
            socketio.emit('status_update', {
                'source': source_name,
                'status': 'running',
                'message': 'Syncing to Google Sheets...'
            })
            
            sheet_name = config.get('google_sheets', {}).get('sheet_names', {}).get(source_name, source_name)
            sheets_handler.sync_dataframe(
                csv_handler.load_csv(source_name),
                sheet_name,
                mode='replace'
            )
        
        # Update status
        scraper_status[source_name] = 'completed'
        scraper_results[source_name] = {
            'status': 'success',
            'records': len(listings),
            'csv_path': csv_path,
            'message': f'Successfully scraped {len(listings)} listings'
        }
        
        socketio.emit('status_update', {
            'source': source_name,
            'status': 'completed',
            'message': f'Successfully scraped {len(listings)} listings',
            'records': len(listings)
        })
        
    except Exception as e:
        logger.error(f"Error in scraper {source_name}: {str(e)}")
        scraper_status[source_name] = 'error'
        scraper_results[source_name] = {
            'status': 'error',
            'records': 0,
            'error': str(e)
        }
        
        socketio.emit('status_update', {
            'source': source_name,
            'status': 'error',
            'message': f'Error: {str(e)}',
            'records': 0
        })


@app.route('/')
def index():
    """Render main dashboard page"""
    return render_template('index.html')


@app.route('/api/status')
def get_status():
    """Get current status of all scrapers"""
    return jsonify({
        'status': scraper_status,
        'results': scraper_results
    })


@app.route('/api/scrape', methods=['POST'])
def start_scrape():
    """Start scraping for one or more sources"""
    data = request.json
    sources = data.get('sources', [])
    
    if not sources:
        return jsonify({'error': 'No sources specified'}), 400
    
    # Start scrapers in background threads
    for source in sources:
        if source not in ['property_finder', 'bayut', 'dubizzle']:
            continue
        
        if scraper_status[source] == 'running':
            continue
        
        thread = threading.Thread(target=run_scraper_async, args=(source,))
        thread.daemon = True
        thread.start()
    
    return jsonify({'message': 'Scraping started', 'sources': sources})


@app.route('/api/stats')
def get_stats():
    """Get statistics for all sources"""
    try:
        config = load_config()
        output_dir = config.get('general', {}).get('output_dir', 'data')
        csv_handler = CSVHandler(output_dir)
        
        stats = {}
        for source in ['property_finder', 'bayut', 'dubizzle']:
            stats[source] = csv_handler.get_stats(source)
        
        return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    print("\n" + "="*60)
    print("  REAL ESTATE SCRAPER - WEB DASHBOARD")
    print("  Starting server...")
    print("="*60 + "\n")
    print("  Open your browser and navigate to:")
    print("  http://localhost:5000")
    print("\n" + "="*60 + "\n")
    
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)