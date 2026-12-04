from dotenv import load_dotenv
import os
import psycopg

load_dotenv()
url=os.getenv("DATABASE_URL")
connection=psycopg.connect(url)
cursor=connection.cursor()
cursor.execute("select version()")
print(cursor.fetchall())
connection.close()