
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import random
import re

class GoogleMapsScraper:
    def __init__(self, headless=False):
        self.driver = self._setup_driver(headless)
        self.wait = WebDriverWait(self.driver, 10)
        
    def _setup_driver(self, headless):
        options = Options()
        if headless:
            options.add_argument("--headless")
            options.add_argument("--window-size=1920,1080")
            options.add_argument("--disable-gpu")
            options.add_argument("--log-level=3")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            
        options.add_argument("--lang=pt-BR")
        options.add_argument("--start-maximized")
        service = Service(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=options)

    def search_business(self, query):
        try:
            url = f"https://www.google.com/maps/search/{query}"
            self.driver.get(url)
            time.sleep(3) # Wait for initial load
            return True
        except Exception as e:
            print(f"Erro ao buscar: {e}")
            return False

    def scroll_results(self, max_results=200):
        """Scrolls the left panel to load more results with human-like behavior"""
        try:
            # Wait for list to load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='feed']"))
            )
            
            scrollable_div = self.driver.find_element(By.CSS_SELECTOR, "div[role='feed']")
            
            items_found = 0
            last_count = 0
            retries = 0
            
            while items_found < max_results:
                # Find the last element in the list to scroll to it
                items = self.driver.find_elements(By.CSS_SELECTOR, "div[role='article']")
                current_count = len(items)
                
                if current_count > 0:
                    last_item = items[-1]
                    self.driver.execute_script("arguments[0].scrollIntoView(true);", last_item)
                else:
                    self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", scrollable_div)
                
                # Human-like delay
                time.sleep(random.uniform(2, 4))
                
                # New count check
                items = self.driver.find_elements(By.CSS_SELECTOR, "div[role='article']")
                new_count = len(items)
                
                if new_count == last_count:
                    retries += 1
                    # Try scrolling up a bit and down again to trigger load
                    self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollTop - 200;", scrollable_div)
                    time.sleep(1)
                    self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", scrollable_div)
                    time.sleep(2)
                    
                    if retries > 5:
                        print("Fim da lista ou carregamento estagnado (limite do Google Maps atingido).")
                        break
                else:
                    retries = 0
                
                last_count = new_count
                items_found = new_count
                print(f"Carregados: {items_found}/{max_results} ", end='\r')
                
                if items_found >= max_results:
                    break
                
                # Check for "You've reached the end of the list" message if possible
                # (omitted for simplicity, but scrolling up/down usually handles staling)
            
            print(f"\nTotal carregado: {items_found}")
            return True
        except Exception as e:
            print(f"Erro ao rolar resultados: {e}")
            return False

    def extract_data(self):
        results = []
        try:
            # Locate all result items
            # The structure for results list usually involves `div[role='article']` which are the cards
            items = self.driver.find_elements(By.CSS_SELECTOR, "div[role='article']")
            
            print(f"Encontrados {len(items)} cards na lista.")
            
            for item in items:
                data = {}
                try:
                    # Maps Link
                    try:
                        link_element = item.find_element(By.TAG_NAME, "a")
                        data['maps_link'] = link_element.get_attribute("href")
                    except:
                        data['maps_link'] = ""

                    # Name
                    aria_label = item.get_attribute("aria-label")
                    if aria_label:
                        data['nome'] = aria_label
                    else:
                        lines = item.text.split('\n')
                        data['nome'] = lines[0] if lines else "N/A"
                            
                    # Rating extraction (heuristic)
                    # Often format: "4,5 (123) · Categoria"
                    raw = item.text
                    rating = "N/A"
                    # Match pattern like 4,1 or 4.1 or 5,0
                    rating_match = re.search(r'([3-5][.,]\d)', raw)
                    if rating_match:
                        rating = rating_match.group(1).replace(',', '.')
                    data['rating'] = rating

                    # Site URL (heuristic)
                    # Sometimes there's a specific link button
                    data['site_url'] = ""
                    try:
                        all_links = item.find_elements(By.TAG_NAME, "a")
                        for l in all_links:
                            href = l.get_attribute("href")
                            if href and "google.com" not in href and data['maps_link'] != href:
                                data['site_url'] = href
                                break
                    except:
                        pass

                    data['raw_text'] = raw
                    results.append(data)
                except Exception as e:
                    print(f"Erro ao processar item: {e}")
                    
            return results
        except Exception as e:
            print(f"Erro critical na extração: {e}")
            return []

    def close(self):
        self.driver.quit()

if __name__ == "__main__":
    # Teste rápido
    scraper = GoogleMapsScraper()
    scraper.search_business("Dentistas em São Paulo")
    scraper.scroll_results(10)
    data = scraper.extract_data()
    print(data)
    scraper.close()
