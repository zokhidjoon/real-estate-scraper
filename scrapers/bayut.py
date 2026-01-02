from scrapers.base_scraper import BaseScraper
from datetime import datetime
from utils.logger import get_logger

logger = get_logger('bayut_scraper')


class BayutScraper(BaseScraper):
    """Scraper for Bayut.com"""
    
    def __init__(self, config):
        super().__init__(config)
        self.source_name = 'bayut'
        logger.info("Bayut scraper initialized")
    
    def scrape_listings(self):
        """
        Scrape listings from Bayut
        
        Returns:
            List of dictionaries containing property data
        """
        all_listings = []
        
        logger.info(f"Starting to scrape Bayut (max {self.max_pages} pages)")
        
        for page in range(1, self.max_pages + 1):
            try:
                url = self.search_url.format(page=page)
                logger.info(f"Scraping page {page}: {url}")
                
                response = self._get_page(url)
                if not response:
                    logger.warning(f"Failed to fetch page {page}")
                    continue
                
                soup = self._parse_html(response.text)
                
                # Find all listing containers
                listing_container_selector = self.selectors.get('listing_container')
                listings = soup.select(listing_container_selector)
                
                if not listings:
                    logger.warning(f"No listings found on page {page}")
                    break
                
                logger.info(f"Found {len(listings)} listings on page {page}")
                
                for listing in listings:
                    try:
                        property_data = self.parse_listing(listing)
                        if property_data:
                            all_listings.append(property_data)
                    except Exception as e:
                        logger.error(f"Error parsing listing: {str(e)}")
                        continue
                
                logger.info(f"Successfully scraped {len(all_listings)} total listings so far")
                
            except Exception as e:
                logger.error(f"Error scraping page {page}: {str(e)}")
                continue
        
        logger.info(f"Scraping complete. Total listings: {len(all_listings)}")
        return all_listings
    
    def parse_listing(self, listing_element):
        """
        Parse individual property listing
        
        Args:
            listing_element: BeautifulSoup element for a single listing
        
        Returns:
            Dictionary containing property data
        """
        try:
            # Extract data using selectors
            title = self._extract_text(listing_element, self.selectors.get('title', 'h2'))
            
            price_text = self._extract_text(listing_element, self.selectors.get('price', 'span[aria-label*="Price"]'))
            price = self._clean_price(price_text)
            
            location = self._extract_text(listing_element, self.selectors.get('location', 'div[aria-label*="Location"]'))
            
            bedrooms_text = self._extract_text(listing_element, self.selectors.get('bedrooms', 'span[aria-label*="Bedroom"]'))
            bedrooms = self._extract_number(bedrooms_text)
            
            bathrooms_text = self._extract_text(listing_element, self.selectors.get('bathrooms', 'span[aria-label*="Bathroom"]'))
            bathrooms = self._extract_number(bathrooms_text)
            
            area_text = self._extract_text(listing_element, self.selectors.get('area', 'span[aria-label*="Area"]'))
            area = self._clean_area(area_text)
            
            property_type = self._extract_text(listing_element, self.selectors.get('property_type', 'div'))
            
            # Extract URL
            link_selector = self.selectors.get('link', 'a[href*="/property/"]')
            relative_url = self._extract_attribute(listing_element, link_selector, 'href')
            url = self._build_absolute_url(relative_url)
            
            # Extract property ID from URL
            property_id = ''
            if relative_url:
                # Bayut URLs typically have format: /property/details-{id}.html
                parts = relative_url.split('-')
                if len(parts) > 1:
                    property_id = parts[-1].replace('.html', '')
            
            # Agent info
            agent = self._extract_text(listing_element, self.selectors.get('agent', 'div'))
            
            # Date
            date_posted = self._extract_text(listing_element, self.selectors.get('date', 'span'))
            
            # Build property dictionary
            property_data = {
                'property_id': property_id,
                'title': title,
                'price': price,
                'currency': 'AED',
                'location': location,
                'property_type': property_type,
                'bedrooms': bedrooms,
                'bathrooms': bathrooms,
                'area_sqft': area,
                'furnishing': '',
                'listing_date': date_posted,
                'agent_name': agent,
                'phone': '',
                'url': url,
                'source': self.source_name,
                'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            return property_data
            
        except Exception as e:
            logger.error(f"Error parsing Bayut listing: {str(e)}")
            return None