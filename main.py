import asyncio
import logging
from adspower_api import AdsPowerAPI
from google_sheets import SheetsManager
from endless_wallet import register_endless_wallet
import config

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

async def main():
    print("Starting Endless Wallet Registration Automation...")
    
    # Initialize Managers
    try:
        sheets = SheetsManager()
        ads = AdsPowerAPI()
        print("Connected to Google Sheets and AdsPower API.")
    except Exception as e:
        logging.error(f"Initialization failed: {e}")
        return

    # Get profiles to process
    profiles = sheets.get_profiles_to_process()
    print(f"Found {len(profiles)} profiles to process.")
    
    if not profiles:
        print("No profiles found needing registration. Exiting.")
        return

    # Process Loop
    for row_num, profile_id in profiles:
        print(f"\nProcessing Profile: {profile_id} (Row {row_num})")
        
        browser_id = None
        try:
            # 1. Open Browser
            print(f"Opening AdsPower profile {profile_id}...")
            browser, page, playwright = await ads.get_browser_context(profile_id)
            
            if not browser or not page:
                logging.error(f"Failed to open browser for {profile_id}. Skipping.")
                continue
                
            browser_id = profile_id # Track for closing

            # 2. Register Wallet
            print("Running registration flow...")
            context = browser.contexts[0]
            wallet_data = await register_endless_wallet(context, page)
            
            if wallet_data:
                address, mnemonic, private_key = wallet_data
                print("Registration Successful!")
                print(f"Address: {address}")
                
                # 3. Update Sheets
                sheets.update_wallet_data(row_num, address, mnemonic, private_key)
            else:
                logging.error("Registration failed. Data not found.")

        except Exception as e:
            logging.error(f"Error processing profile {profile_id}: {e}")
            # Optional: Log failure to sheet (e.g. valid column comment)
            
        finally:
            # 4. Close Browser
            if browser_id:
                print(f"Closing browser for {browser_id}...")
                await ads.close_browser(browser_id)
                await asyncio.sleep(2) # Cooldown

    print("\nAll profiles processed.")

if __name__ == "__main__":
    asyncio.run(main())
