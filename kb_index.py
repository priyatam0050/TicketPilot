from kb_loader import load_articles
import os
from dotenv import load_dotenv
from google import genai
from pathlib import Path
import psycopg
from pgvector.psycopg import register_vector
import numpy as np


load_dotenv()
EMBED_MODEL=os.getenv("EMBED_MODEL")
db_url=os.getenv("DATABSE_URL")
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

def get_Collection():
    ch=chromadb.PersistentClient(path=str(Path(__file__).parent/"chroma_db"))
    collection=ch.get_or_create_collection(name="kb_chunks")
    return collection

def get_connection():
    connection=psycopg.connect(db_url)
    register_vector(connection)
    return connection




if __name__=="__main__":
   

    build_index()
    
""" k=["wifi not working","unable to connect to wifi","printer paper jam","I can't get online"]
    result=embed_text(k,"SEMANTIC_SIMILARITY")
    print(len(result))
    print(len(result[0]))
    print(result[0][:5])
    print(f"{k[1]} vs {k[2]} {similarity(result[1],result[2])}") 
    print(f"{k[0]} vs {k[1]} {similarity(result[0],result[1])}")
    print(f"{k[0]} vs {k[2]} {similarity(result[0],result[2])}")
    print(f"{k[2]} vs {k[3]} {similarity(result[2],result[3])}")
    print(f"{k[0]} vs {k[3]} {similarity(result[0],result[3])}") """

