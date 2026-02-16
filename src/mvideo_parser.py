from playwright.sync_api import sync_playwright
from pathlib import Path
import random
from time import sleep
import csv


class MvideoVideoCardsParser:
    def __init__(self):
        pass

    # ===== utils =====
    def human_sleep(self, min_time=0.5, max_time=2.0):
        sleep(random.uniform(min_time, max_time))

    def human_idle(self):
        self.page.mouse.move(
            random.randint(100, 800),
            random.randint(100, 600),
            steps=random.randint(5, 20),
        )
        self.human_sleep(0.6, 1.5)

    def parse_price(self, price):
        if price is None:
            return None

        digits = "".join(i for i in str(price) if i.isdigit())
        if digits == "":
            return None
        return int(digits)

    # ===== card parsing =====
    def is_available(self, card):
        btn = card.query_selector('button[title="Добавить в корзину"]')
        if btn and btn.is_enabled():
            return True

        no = card.query_selector("text=Нет в наличии")
        if no:
            return False

        return None

    def get_price(self, card):
        try:
            el = card.query_selector("span.price__main-value")
            return el.inner_text().strip() if el else None
        except Exception:
            return None

    # ===== product page parsing =====
    def scroll_to_characteristics(
        self, max_attempts=20, scroll_step=500, delay_min=0.3, delay_max=0.7
    ):
        for _ in range(max_attempts):
            if self.page2.query_selector("dl.characteristics--block"):
                return True

            self.page2.mouse.wheel(0, scroll_step)
            self.human_sleep(delay_min, delay_max)

            current_position = self.page2.evaluate(
                "window.pageYOffset + window.innerHeight"
            )
            total_height = self.page2.evaluate("document.body.scrollHeight")
            if current_position >= total_height:
                break

        return bool(self.page2.query_selector("dl.characteristics--block"))

    def get_vendor(self):
        try:
            self.page2.wait_for_selector("div.title-brand.flex")
            self.human_sleep(0.3, 0.7)
            title = self.page2.query_selector("div.title-brand.flex")
            return title.inner_text().split(" ")[1]
        except Exception:
            return None

    def get_characteristics(self, url):
        self.page2 = self.context.new_page()
        self.page2.goto(url, wait_until="domcontentloaded")

        self.vendor = self.get_vendor()
        self.model = None

        if self.scroll_to_characteristics():
            self.page2.wait_for_selector("dl.characteristics--block", timeout=10000)
            self.human_sleep(0.5, 1.2)
            characteristics = self.page2.query_selector_all(
                "div.item-with-dots.item-with-dots--mobile-column-layout"
            )
            for characteristic in characteristics:
                title = characteristic.query_selector(
                    "dt.item-with-dots__title"
                ).inner_text()
                value = characteristic.query_selector(
                    "dd.item-with-dots__value"
                ).inner_text()
                if title == "Видеокарта":
                    self.model = value

        self.page2.close()

    # ===== csv =====
    def save_row_to_csv(self, row):
        with open(self.data_dir, "a", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(row)

    # ===== catalog navigation =====
    def scroll_to_paginator(
        self, max_attempts=220, scroll_step=350, delay_min=0.35, delay_max=0.8
    ):
        cards_sel = "div.product-card-wrapper"
        bottom_sel = "div.bottom-controls"
        show_more_sel = (
            "button.show-more.mv-main-button--neutral.mv-main-button--medium"
        )

        self.page.wait_for_selector(cards_sel, timeout=20000)

        try:
            self.page.click("body", timeout=1000)
        except Exception:
            pass

        def bottom_in_view():
            return self.page.evaluate(
                """
                (sel) => {
                    const el = document.querySelector(sel);
                    if (!el) return false;
                    const r = el.getBoundingClientRect();
                    return r.top <= window.innerHeight * 0.95;
                }
            """,
                bottom_sel,
            )

        for _ in range(max_attempts):
            if bottom_in_view():
                break

            self.page.mouse.wheel(0, scroll_step)
            self.human_sleep(delay_min, delay_max)

            try:
                self.page.wait_for_timeout(150)
            except Exception:
                pass

        try:
            quarter_screen = self.page.evaluate("window.innerHeight * 0.25")
            self.page.mouse.wheel(0, quarter_screen)
            self.human_sleep(0.4, 0.8)
        except Exception:
            pass

        try:
            btn = self.page.locator(show_more_sel).first
            return btn.count() > 0 and btn.is_visible()
        except Exception:
            return False

    def get_info(self):
        self.page.wait_for_selector("div.product-card-wrapper")
        self.human_sleep(0.5, 1.2)
        cards = self.page.query_selector_all("div.product-card-wrapper")

        cnt = 0
        for card in cards:
            link = "https://www.mvideo.ru" + card.query_selector("a").get_attribute(
                "href"
            )
            price = self.parse_price(self.get_price(card))
            available = self.is_available(card)

            self.price_list.append(price)
            self.available_list.append(available)
            self.link_list.append(link)

    # ===== orchestration =====
    def setup_site(self):
        try:
            self.page.wait_for_selector(
                "span.location-text.top-navbar-link", timeout=3000
            )
            self.page.locator("span.location-text.top-navbar-link").click()
            input_locator = self.page.locator("input.input__field--indent-from-icon")
            input_locator.type("Казань", delay=100)
            self.human_sleep()
            location_list = self.page.query_selector(
                "ul.location-select__location-list"
            )
            self.human_sleep()
            location_list.query_selector('li[data-index="0"]').click()
            self.human_sleep(2, 4)
            self.page.locator("button.tab--selected").click()
            self.human_idle()
            return True
        except Exception as e:
            print(e)
            return False

    def collect_info(self):
        self.link_list = []
        self.price_list = []
        self.available_list = []

        while True:
            is_not_last = self.scroll_to_paginator()
            self.get_info()

            if is_not_last:
                next_btn = self.page.locator("a.page-link.icon").last
                next_btn.scroll_into_view_if_needed()
                next_btn.click()
                self.human_sleep(3, 5)
                self.human_idle()
            else:
                break

        self.vendor = None
        self.model = None

        for i in range(len(self.link_list)):
            self.get_characteristics(self.link_list[i])
            row = [
                self.vendor,
                self.model,
                self.price_list[i],
                self.available_list[i],
                self.link_list[i],
            ]
            self.save_row_to_csv(row)

    def parse(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--disable-infobars",
                    "--start-maximized",
                ]
            )

            self.context = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1366, "height": 768},
                locale="ru-RU",
                timezone_id="Europe/Moscow",
                geolocation={"latitude": 55.7963, "longitude": 49.1088},
                permissions=["geolocation"],
            )

            self.page = self.context.new_page()
            self.page.goto(
                "https://www.mvideo.ru/komputernye-komplektuushhie-5427/videokarty-5429",
                wait_until="domcontentloaded",
            )
            
            base_dir = Path(__file__).resolve().parent.parent
            self.data_dir = base_dir / "data" / "data.csv"

            if self.setup_site():
                with open(self.data_dir, "w", newline="", encoding="utf-8") as file:
                    writer = csv.writer(file)
                    writer.writerow(("Vendor", "Model", "Price", "IsAvailable", "Link"))
                self.collect_info()
                
            browser.close()


if __name__ == "__main__":
    MvideoVideoCardsParser().parse()
