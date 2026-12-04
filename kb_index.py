from kb_loader import load_articles
import os
from dotenv import load_dotenv
from google import genai
from pathlib import Path
import psycopg
from pgvector.psycopg import register_vector
import numpy as np
import time

load_dotenv()
EMBED_MODEL=os.getenv("EMBED_MODEL")
db_url=os.getenv("DATABASE_URL")
client=genai.Client()

def chunk_articles():
    articles=load_articles()
    chunks=[]
    for i in articles:
        text=i["text"].split("\n## ")
        count=1
        for k in text[1:]:
            chunk_art={}
            chunk_art["kb_id"]=i["id"]
            chunk_art["title"]=i["title"]
            chunk_art["id"]=i["id"]+"-"+str(count)
            chunk_art["text"]=i["title"]+"\n"+k.strip()
            count+=1
            chunks.append(chunk_art)
    
    return chunks
def embed_text(content,tasks):
     result=client.models.embed_content(model=EMBED_MODEL,contents=content,config={"task_type":tasks}).embeddings
     embedding=[]
     for j in result:
        embedding.append(j.values)
     return embedding
def similarity(a,b):
    total=0
    for i,j in zip(a,b):
        total+=i*j
    return total


def build_index():
    chunks=chunk_articles()
    texts=[]
    for i in chunks:
        texts.append(i["text"])
        

    vectors=embed_text(texts,"RETRIEVAL_DOCUMENT")

    connection=get_connection()
    cursor=connection.cursor()
    for i,j in zip(chunks,vectors):
        cursor.execute("INSERT INTO kb_chunk(id,kb_id,title,text,embedding) VALUES(%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET kb_id = EXCLUDED.kb_id, title = EXCLUDED.title, text = EXCLUDED.text, embedding = EXCLUDED.embedding",(i["id"],i["kb_id"],i["title"],i["text"],np.array(j)))
    connection.commit()
    cursor.execute("select count(*) from kb_chunk")
    print(cursor.fetchall())
    connection.close()



def get_connection():
    connection=psycopg.connect(db_url,autocommit=True)
    cursor=connection.cursor()
    cursor.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(connection)
    cursor.execute("CREATE TABLE IF NOT EXISTS kb_chunk (id TEXT PRIMARY KEY, kb_id TEXT, title TEXT, text TEXT, embedding vector(3072))")
    cursor.execute("ALTER TABLE kb_chunk ADD COLUMN IF NOT EXISTS tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED")
    cursor.execute("CREATE INDEX IF NOT EXISTS kb_chunk_tsv_idx ON kb_chunk USING GIN (tsv)")

    return connection




if __name__=="__main__":
   

    build_index()


