from abc import ABC, abstractmethod
import requests
from bs4 import BeautifulSoup
import time
import random
from datetime import datetime
from utils.logger import get_logger

logger = get_logger('base_scraper')


class BaseScraper(ABC):
    """Abstract base class for all scrapers"""
    
    def __init__(self, config):
        """
        Initialize base scraper
        
        Args:
            config: Configuration dictionary for the scraper
        """
        self.config = config
        self.base_url = config.get('base_url', '')
        self.search_url = config.get('search_url', '')
        self.max_pages = config.get('max_pages', 5)
        self.selectors = config.get('selectors', {})
        self.session = requests.Session()
        self.headers = {
            'User-Agent': config.get('user_agent', 'Mozilla/5.0'),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        self.timeout = config.get('timeout', 30)
        self.delay = config.get('delay_between_requests', 2)
        self.max_retries = config.get('max_retries', 3)
        
        logger.info(f"{self.__class__.__name__} initialized")
    
    def _get_page(self, url, retry_count=0):
        """
        Fetch a page with retry logic
        
        Args:
            url: URL to fetch
            retry_count: Current retry attempt
        
        Returns:
            Response object or None
        """
        try:
            time.sleep(self.delay + random.uniform(0, 1))
            response = self.session.get(
                url,
                headers=self.headers,
                timeout=self.timeout,
                allow_redirects=True
            )
            response.raise_for_status()
            return response
            
        except requests.exceptions.RequestException as e:
            if retry_count < self.max_retries:
                logger.warning(f"Request failed, retrying ({retry_count + 1}/{self.max_retries}): {str(e)}")
                time.sleep(self.delay * (retry_count + 1))
                return self._get_page(url, retry_count + 1)
            else:
                logger.error(f"Failed to fetch {url} after {self.max_retries} retries: {str(e)}")
                return None
    
    def _parse_html(self, html_content):
        """
        Parse HTML content
        
        Args:
            html_content: Raw HTML string
        
        Returns:
            BeautifulSoup object
        """
        return BeautifulSoup(html_content, 'lxml')
    
    def _extract_text(self, element, selector, default=''):
        """
        Safely extract text from element
        
        Args:
            element: BeautifulSoup element
            selector: CSS selector
            default: Default value if not found
        
        Returns:
            Extracted text or default
        """
        try:
            found = element.select_one(selector)
            return found.get_text(strip=True) if found else default
        except Exception as e:
            logger.debug(f"Error extracting text with selector '{selector}': {str(e)}")
            return default
    
    def _extract_attribute(self, element, selector, attribute, default=''):
        """
        Safely extract attribute from element
        
        Args:
            element: BeautifulSoup element
            selector: CSS selector
            attribute: Attribute name to extract
            default: Default value if not found
        
        Returns:
            Extracted attribute or default
        """
        try:
            found = element.select_one(selector)
            return found.get(attribute, default) if found else default
        except Exception as e:
            logger.debug(f"Error extracting attribute '{attribute}': {str(e)}")
            return default
    
    def _clean_price(self, price_text):
        """
        Clean and normalize price text
        
        Args:
            price_text: Raw price text
        
        Returns:
            Cleaned price string
        """
        if not price_text:
            return ''
        
        # Remove common price prefixes/suffixes
        price = price_text.replace('AED', '').replace('aed', '')
        price = price.replace('Price:', '').replace('price:', '')
        price = price.replace(',', '').strip()
        
        return price
    
    def _clean_area(self, area_text):
        """
        Clean and normalize area text
        
        Args:
            area_text: Raw area text
        
        Returns:
            Cleaned area string
        """
        if not area_text:
            return ''
        
        area = area_text.replace('sqft', '').replace('sq.ft', '')
        area = area.replace('sqm', '').replace('sq.m', '')
        area = area.replace(',', '').strip()
        
        return area
    
    def _extract_number(self, text):
        """
        Extract numeric value from text
        
        Args:
            text: Text containing number
        
        Returns:
            Numeric string or empty string
        """
        if not text:
            return ''
        
        import re
        numbers = re.findall(r'\d+', text.replace(',', ''))
        return numbers[0] if numbers else ''
    
    def _build_absolute_url(self, relative_url):
        """
        Build absolute URL from relative URL
        
        Args:
            relative_url: Relative URL path
        
        Returns:
            Absolute URL
        """
        if not relative_url:
            return ''
        
        if relative_url.startswith('http'):
            return relative_url
        
        if relative_url.startswith('/'):
            return f"{self.base_url}{relative_url}"
        
        return f"{self.base_url}/{relative_url}"
    
    @abstractmethod
    def scrape_listings(self):
        """
        Main scraping method - must be implemented by subclasses
        
        Returns:
            List of dictionaries containing scraped data
        """
        pass
    
    @abstractmethod
    def parse_listing(self, listing_element):
        """
        Parse individual listing - must be implemented by subclasses
        
        Args:
            listing_element: BeautifulSoup element for a single listing
        
        Returns:
            Dictionary containing listing data
        """
        pass
    
    def get_stats(self):
        """
        Get scraper statistics
        
        Returns:
            Dictionary with statistics
        """
        return {
            'source': self.__class__.__name__,
            'base_url': self.base_url,
            'max_pages': self.max_pages
        }