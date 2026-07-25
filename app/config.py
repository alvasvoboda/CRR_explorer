from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
NODE_RAW_DIR = RAW_DIR / "node_reference"
REFERENCE_FILE = DATA_DIR / "reference" / "node_geolocations.csv"
DB_PATH = DATA_DIR / "crr_explorer.sqlite3"
OASIS_BASE_URL = "https://oasis.caiso.com/oasisapi/SingleZip"
PRICE_MAP_URL = "https://wwwmobile.caiso.com/Web.Service.Chart/api/v3/ChartService/PriceContourMap1"
MAX_OASIS_DAYS = 31
