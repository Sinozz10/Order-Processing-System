import pymysql
from app.config import DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_USER

def get_conn():
    conn = pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor, #returns each row as a dictionary: row["col_name"] kda
        autocommit=False, # safe ACID transactions
    )
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()