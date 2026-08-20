import random
import re
import time
from urllib.parse import quote_plus

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


class GoogleMapsScraper:
    def __init__(self, headless=False):
        self.driver = self._setup_driver(headless)
        self.wait = WebDriverWait(self.driver, 15)

    def _setup_driver(self, headless):
        options = Options()
        if headless:
            options.add_argument("--headless=new")
            options.add_argument("--window-size=1920,1080")
            options.add_argument("--disable-gpu")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--lang=pt-BR")
        options.add_argument("--log-level=3")
        options.add_argument("--disable-notifications")
        options.add_argument("--start-maximized")
        return webdriver.Chrome(options=options)

    def search_business(self, query):
        try:
            self.driver.get(f"https://www.google.com/maps/search/{quote_plus(query)}?hl=pt-BR")
            self.wait.until(
                EC.any_of(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='feed']")),
                    EC.presence_of_element_located((By.CSS_SELECTOR, "h1.DUwDvf")),
                )
            )
            return True
        except TimeoutException:
            return False

    def scroll_results(self, max_results=100):
        try:
            feed = self.wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='feed']"))
            )
        except TimeoutException:
            # Uma busca com resultado único pode abrir diretamente o estabelecimento.
            return True

        last_count = -1
        stalled = 0
        while True:
            articles = self.driver.find_elements(By.CSS_SELECTOR, "div[role='article']")
            count = len(articles)
            if count >= max_results:
                break
            if count == last_count:
                stalled += 1
            else:
                stalled = 0
            if stalled >= 5:
                break

            self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", feed)
            time.sleep(random.uniform(1.2, 2.0))
            last_count = count
        return True

    def extract_data(self, max_results=None):
        articles = self.driver.find_elements(By.CSS_SELECTOR, "div[role='article']")
        total = min(len(articles), max_results) if max_results else len(articles)

        # Resultado único sem lista lateral.
        if total == 0 and self.driver.find_elements(By.CSS_SELECTOR, "h1.DUwDvf"):
            return [self._extract_open_place()]

        cards = []
        for article in articles[:total]:
            try:
                maps_link = self._attribute(article, "a.hfpxzc, a[href*='/maps/place/']", "href")
                if maps_link:
                    cards.append({"maps_link": maps_link, "raw_text": article.text})
            except Exception:
                continue

        results = []
        for card in cards:
            try:
                # Abrir a URL do cartão é mais estável que depender do evento de clique
                # da interface dinâmica do Maps.
                self.driver.get(card["maps_link"])
                WebDriverWait(self.driver, 8).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "h1.DUwDvf"))
                )
                time.sleep(0.4)
                data = self._extract_open_place()
                data["raw_text"] = f"{card['raw_text']}\n{data['raw_text']}"
                data["maps_link"] = card["maps_link"]
                results.append(data)
            except TimeoutException:
                continue
        return results

    def _extract_open_place(self):
        name = self._text("h1.DUwDvf") or "N/A"
        panel_text = self._text("div[role='main']")
        rating_match = re.search(r"([0-5][.,]\d)", panel_text)
        rating = rating_match.group(1).replace(",", ".") if rating_match else "N/A"

        phone = self._data_item_value("button[data-item-id^='phone:tel:']", "phone:tel:")
        if not phone:
            phone = self._aria_value("button[data-item-id^='phone:tel:']", ("Telefone:", "Phone:"))

        address = self._aria_value("button[data-item-id='address']", ("Endereço:", "Address:"))
        site_url = self._attribute("a[data-item-id='authority']", None, "href")
        maps_link = self.driver.current_url if "/maps/place/" in self.driver.current_url else ""

        return {
            "nome": name,
            "rating": rating,
            "phone": phone,
            "address": address,
            "maps_link": maps_link,
            "site_url": site_url,
            "raw_text": panel_text,
        }

    def _text(self, selector):
        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
        return elements[0].text.strip() if elements else ""

    def _attribute(self, root_or_selector, selector, attribute):
        if isinstance(root_or_selector, str):
            elements = self.driver.find_elements(By.CSS_SELECTOR, root_or_selector)
        else:
            elements = root_or_selector.find_elements(By.CSS_SELECTOR, selector)
        return (elements[0].get_attribute(attribute) or "").strip() if elements else ""

    def _data_item_value(self, selector, prefix):
        value = self._attribute(selector, None, "data-item-id")
        return value.removeprefix(prefix).strip()

    def _aria_value(self, selector, prefixes):
        value = self._attribute(selector, None, "aria-label")
        for prefix in prefixes:
            if value.lower().startswith(prefix.lower()):
                return value[len(prefix):].strip()
        return value

    def close(self):
        if self.driver:
            self.driver.quit()


if __name__ == "__main__":
    scraper = GoogleMapsScraper()
    try:
        if scraper.search_business("Dentistas em São Paulo"):
            scraper.scroll_results(10)
            print(scraper.extract_data(10))
    finally:
        scraper.close()
