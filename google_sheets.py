import gspread
import config

class SheetsManager:
    def __init__(self):
        try:
            self.gc = gspread.service_account(filename=config.GOOGLE_SHEETS_CREDENTIALS_PATH)
            self.sh = self.gc.open_by_key(config.GOOGLE_SHEET_ID)
            self.worksheet = self.sh.worksheet(config.GOOGLE_SHEET_NAME)
        except Exception as e:
            print(f"Error connecting to Google Sheets: {e}")
            raise

    def get_profiles_to_process(self):
        """
        Retrieves a list of profiles that need processing.
        Returns a list of tuples: (row_number, profile_id)
        Criteria: Profile ID exists, but Private Key (COL_PRIVATE_KEY) is empty.
        """
        all_values = self.worksheet.get_all_values()
        profiles = []
        
        # Skip header row
        for i, row in enumerate(all_values[1:], start=2):
            # Safe access to columns
            serial_number = row[config.COL_PROFILE_ID - 1] if len(row) >= config.COL_PROFILE_ID else ""
            private_key = row[config.COL_PRIVATE_KEY - 1] if len(row) >= config.COL_PRIVATE_KEY else ""

            # Check if Serial Number exists AND Private Key is empty (not yet processed)
            if serial_number and not private_key:
                profiles.append((i, serial_number))
        
        return profiles

    def update_wallet_data(self, row, wallet_address, mnemonic, private_key):
        """Updates the Google Sheet with wallet data for the specified row."""
        try:
            self.worksheet.update_cell(row, config.COL_WALLET_ADDRESS, wallet_address)
            self.worksheet.update_cell(row, config.COL_MNEMONIC, mnemonic)
            self.worksheet.update_cell(row, config.COL_PRIVATE_KEY, private_key)
            print(f"Successfully updated row {row} for wallet {wallet_address}")
        except Exception as e:
            print(f"Failed to update sheet for row {row}: {e}")
