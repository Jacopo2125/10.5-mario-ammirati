import os
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.getenv('HOST', '127.0.0.1')
DB_USER = os.getenv('USER', 'root')
DB_PASSWORD = os.getenv('PASSWORD_ROOT', '')
DB_NAME = os.getenv('DATABASE', 'fisiomira_medical')

DB_CONFIG = {
    'host': DB_HOST,
    'user': DB_USER,
    'password': DB_PASSWORD,
    'database': DB_NAME
}