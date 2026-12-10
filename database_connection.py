import mysql.connector
from mysql.connector import MySQLConnection

import config


def get_connection() -> MySQLConnection:
    return mysql.connector.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        database=config.DB_NAME,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
    )