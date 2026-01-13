import time
import httpx
from patchright.async_api import async_playwright
import config

class AdsPowerAPI:
    def __init__(self, api_url=config.ADSPOWER_API_URL):
        self.api_url = api_url

    async def start_browser(self, serial_number):
        """Starts the AdsPower browser for the given serial_number and returns the WebSocket endpoint."""
        url = f"{self.api_url}/api/v1/browser/start?serial_number={serial_number}"
        
        async with httpx.AsyncClient() as client:
            try:
                resp = await client.get(url, timeout=30)
                data = resp.json()
                
                if data["code"] != 0:
                    raise Exception(f"Failed to start browser: {data['msg']}")
                
                ws_endpoint = data["data"]["ws"]["puppeteer"]
                return ws_endpoint
            except Exception as e:
                print(f"Error starting browser for {user_id}: {e}")
                return None

    async def close_browser(self, serial_number):
        """Stops the AdsPower browser for the given serial_number."""
        url = f"{self.api_url}/api/v1/browser/stop?serial_number={serial_number}"
        async with httpx.AsyncClient() as client:
            try:
                await client.get(url, timeout=10)
            except Exception as e:
                print(f"Error stopping browser for {serial_number}: {e}")

    async def get_browser_context(self, serial_number):
        """Starts browser and connects via Patchright, returning the browser context and page."""
        ws_endpoint = await self.start_browser(serial_number)
        if not ws_endpoint:
            return None, None

        playwright = await async_playwright().start()
        try:
            browser = await playwright.chromium.connect_over_cdp(ws_endpoint)
            context = browser.contexts[0]
            
            # Ensure we have a page open
            if not context.pages:
                page = await context.new_page()
            else:
                page = context.pages[0]
                
            return browser, page, playwright
        except Exception as e:
            print(f"Failed to connect to browser CDP: {e}")
            await self.close_browser(serial_number)
            return None, None, None
