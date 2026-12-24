from kb_index import embed_text
from dotenv import load_dotenv
import os
from google import genai
import time
import numpy as np
from models import pool

load_dotenv()
model=os.getenv("GEMINI_MODEL")
client =genai.Client()
SEARCH_MODE="hybrid"
RAG_INSTRUCTION="""
You are the IT helpdesk assistant for PVP Corp. Answer only using the articles provided below.
After each fact or step, cite the article in square brackets, like [KB0001].
If an article covers the topic, answer from it, even when the user’s wording or details differ. Say which situation the article is for.
When no article is about the topic, say you don’t know and cite nothing. When you ask a clarifying question, cite the articles you’re offering.
Say you don’t know only when no article is about the topic. Then suggest raising a ticket, without naming a support group the articles don’t link to the question.
When you say you don’t know, do not cite any article.
Keep answers short. Use numbered steps where it helps."""

def answer_question(question):

    

    wait=2

    for k in range(3):

        try:
            chunks=search_kb(question)
            if not chunks:
                return {"answer":"KB index not built , Please come back after some time ","sources":[]}
            context=''
            sources=[]
            for i in chunks:
                context+="[" + i["kb_id"] + "]\n" + i["text"] + "\n\n"
                if i["kb_id"] not in sources:
                    sources.append(i["kb_id"])
            ai_input=context+" Question : "+question
            result=client.interactions.create(model=model,system_instruction=RAG_INSTRUCTION,input=ai_input)
            answer=result.output_text
            cited=[]
            for i in sources:
                if i in answer:
                    cited.append(i)


            return {"answer":result.output_text,"sources":(cited)}
        except Exception as e:
            print("AI Unavailable Retrying in "+str(wait)+" Seconds.....")
            time.sleep(wait)
            wait=wait*2
    return   {"answer":"AI Unavailable , Please come back after some time ","sources":[]}      




def vector_search(question,n=10):
    query_embedding=embed_text([question],"RETRIEVAL_QUERY")
    with pool.connection() as conn:
        cursor=conn.cursor()
        cursor.execute("select id,kb_id,title,text,embedding<=>%s AS distance from kb_chunk ORDER BY DISTANCE LIMIT %s",(np.array(query_embedding[0]),n))
        rows=(cursor.fetchall())
    final=[]
    for i in rows:
        res={}
        res["id"]=i[0]
        res["kb_id"]=i[1]
        res["title"]=i[2]
        res["text"]=i[3]
        res["distance"]=i[4]
        final.append(res)
    return final

def keyword_search(question,n=10):
    words=question.split()
    search_text=" or ".join(words)
    with pool.connection() as conn:
        cursor=conn.cursor()
        cursor.execute("SELECT id, kb_id, title, text, ts_rank(tsv, query) AS rank FROM kb_chunk, websearch_to_tsquery('english', %s) AS query WHERE tsv @@ query ORDER BY rank DESC LIMIT %s",(search_text,n))
        rows=(cursor.fetchall())
    final=[]
    for i in rows:
        res={}
        res["id"]=i[0]
        res["kb_id"]=i[1]
        res["title"]=i[2]
        res["text"]=i[3]
        res["rank"]=i[4]
        final.append(res)
    return final
    
def search_kb(question,n=5):
    if SEARCH_MODE=="vector":
        return vector_search(question,n)

    key_search=keyword_search(question)
    vec_search=vector_search(question)
    scores={}
    
    for position,chunk in enumerate(vec_search,start=1):
        if chunk["id"] not in scores:
            scores[chunk["id"]]={"chunk":chunk ,"score":0}
        scores[chunk["id"]]["score"]+=1/(60+position)

    for position,chunk in enumerate(key_search,start=1):
        if chunk["id"] not in scores:
            scores[chunk["id"]]={"chunk":chunk ,"score":0}
        scores[chunk["id"]]["score"]+=1/(60+position)
    ranked=sorted(scores.values() , key=lambda X:X["score"],reverse=True)
    top=[]
    for i in ranked[:n]:
        top.append(i["chunk"])
    return top




    




if __name__=="__main__":
        
    """question=['my vpn shows error 809 at home','internet keeps cutting out in meeting rooms','how long before my password expires','how do I order a new monitor','what does Event ID 4740 mean','how do I reinstall the PVP-TAP-v9 adapter','what are the Infoblox DNS server IPs']
    for q in question:
        print("\n" + q)
        result=answer_question(q)
        if result:
            print(result["answer"])
            print(result["sources"])
        else:
            break"""
    
    pool.close()

    
