import psycopg
from config import Config


def get_connection():

    return psycopg.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        dbname=Config.DB_NAME,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
    )


if __name__ == "__main__":
    try:
        with get_connection() as conn:
            print("Database Connected Successfully!")

    except psycopg.Error as e:
        print(f"Connection Failed: {e}")
