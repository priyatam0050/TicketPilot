import sqlite3
import os
from dotenv import load_dotenv
import psycopg

load_dotenv()
db=os.getenv("DB_NAME")
connection=sqlite3.connect(db)
cursor=connection.cursor()
cursor.execute("Select * from ticket")
data=cursor.fetchall()

postgres_url=os.getenv("DATABASE_URL")
connection=psycopg.connect(postgres_url)
cursor=connection.cursor()


for i in data:
    cursor.execute("INSERT INTO ticket(number,title,priority,status,category,reason) VALUES(%s,%s,%s,%s,%s,%s)",(i[0],i[1],i[2],i[3],i[4],i[5]))
    connection.commit()
connection.close()
