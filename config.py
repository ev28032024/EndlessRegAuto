import yaml
import os
import sys

def load_config():
    """Загружает конфигурацию из файла config.yaml"""
    config_path = os.path.join(os.path.dirname(__file__), 'config.yaml')
    
    if not os.path.exists(config_path):
        print(f"❌ Ошибка: Файл конфигурации не найден: {config_path}")
        sys.exit(1)
        
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except Exception as e:
        print(f"❌ Ошибка при чтении config.yaml: {e}")
        sys.exit(1)

# Загружаем конфиг
_cfg = load_config()

# --- AdsPower Configuration ---
ADSPOWER_API_URL = _cfg.get('adspower', {}).get('api_url', "http://local.adspower.net:50325")

# --- Google Sheets Configuration ---
_gs = _cfg.get('google_sheets', {})
GOOGLE_SHEETS_CREDENTIALS_PATH = _gs.get('credentials_path', "service_account.json")
# Если путь относительный, делаем его абсолютным относительно папки проекта
if not os.path.isabs(GOOGLE_SHEETS_CREDENTIALS_PATH):
    GOOGLE_SHEETS_CREDENTIALS_PATH = os.path.join(os.path.dirname(__file__), GOOGLE_SHEETS_CREDENTIALS_PATH)

GOOGLE_SHEET_ID = _gs.get('spreadsheet_id', "")
GOOGLE_SHEET_NAME = _gs.get('sheet_name', "Sheet1")

_cols = _gs.get('columns', {})
COL_PROFILE_ID = _cols.get('profile_id', 1)
COL_WALLET_ADDRESS = _cols.get('wallet_address', 2)
COL_MNEMONIC = _cols.get('mnemonic', 3)
COL_PRIVATE_KEY = _cols.get('private_key', 4)

# --- Automation Settings ---
_auto = _cfg.get('automation', {})
DEFAULT_TIMEOUT = _auto.get('default_timeout', 30000)
PASSWORD_LENGTH = _auto.get('password_length', 12)

