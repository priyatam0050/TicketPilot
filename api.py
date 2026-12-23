from fastapi import FastAPI,HTTPException,Depends,Security,BackgroundTasks
from fastapi.security import APIKeyHeader
from models import TicketStore
from pydantic import BaseModel,Field
from rag import answer_question
import secrets
from ticket_service import suggest,create_and_assign,assign_in_background,sweep_stuck
from models import pool
from contextlib import asynccontextmanager
import os
from dotenv import load_dotenv
import threading
import logging
from typing import Literal

load_dotenv()

api_key_header=APIKeyHeader(name='X-API-KEY',auto_error=False)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
logging.getLogger("httpx").setLevel(logging.WARNING)

@asynccontextmanager
async def lifespan(app):
   threading.Thread(target=sweep_stuck,args=(store,),daemon=True,).start()
   yield  # server runs here
   pool.close()

app=FastAPI(title="TicketPilot API",lifespan=lifespan)





class AskRequest(BaseModel):
    question:str


class TicketCreate(BaseModel):
    title:str=Field(min_length=3)
    priority: Literal["P1","P2","P3","P4"] | None=None
    



store=TicketStore()

def verify_key(key: str | None = Security(api_key_header)):
    expected=os.getenv("API_KEY")
    if expected is None:
        raise HTTPException(status_code=500,detail="Server API Key not configured")
    if key is None or not secrets.compare_digest(key,expected):
        raise HTTPException(status_code=401,detail="Invalid or Missing API KEY")





@app.get("/")
def root():
    return {"app": "TicketPilot API", "docs": "/docs", "health": "/health"}


@app.post("/ask",dependencies=[Depends(verify_key)])
def ask(req:AskRequest):
    return answer_question(req.question)

@app.post("/tickets",status_code=202,dependencies=[Depends(verify_key)])
def create_ticket(req:TicketCreate,background_tasks:BackgroundTasks):
    category,priority,reason=suggest(req.title)
    if req.priority is not None:
        priority=req.priority
    try:
        number = store.create(req.title, priority, category, reason)
    except ValueError as e:
        raise HTTPException(status_code=400,detail=str(e)) 
    background_tasks.add_task(assign_in_background, store, number, req.title)
    return {"number": number, "status": "assigning", "check": f"/tickets/{number}"}

    
        
        

@app.get("/health")
def health():
    return {"status":"ok"}
@app.get("/teams",dependencies=[Depends(verify_key)])
def teams():
    return store.list_groups()
@app.get("/tickets/{number}",dependencies=[Depends(verify_key)])
def tickets(number : str):
    result=store.get_ticket(number)
    
    if not result:
        raise HTTPException(status_code=404,detail="Ticket Not Found")
    if result["assignment_group"] is None:
        result["assignment_status"]="in progress"
    else:
        result["assignment_status"]="done"
    return result

@app.get("/tickets",dependencies=[Depends(verify_key)])
def list_tickets(priority :str|None=None , team : str|None =None):
    result=store.list_tickets()
    filtered_list=[]
    k=[]
     
    if priority !=None:
       for i in result:
           if i["Priority"]==priority.upper():
               filtered_list.append(i)
           
               
       result=filtered_list
    if team !=None :
       for i in result:
           if i["Team"]==team:
               k.append(i)
       result=k
                   
    return result


