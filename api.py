from fastapi import FastAPI,HTTPException
from models import TicketStore
from pydantic import BaseModel,Field
from rag import answer_question
from ticket_service import suggest,create_and_assign

import logging


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
logging.getLogger("httpx").setLevel(logging.WARNING)

class AskRequest(BaseModel):
    question:str


class TicketCreate(BaseModel):
    title:str=Field(min_length=3)
    priority:str | None=None
    



app=FastAPI(title="TicketPilot API")
store=TicketStore()

@app.get("/")
def root():
    return {"app": "TicketPilot API", "docs": "/docs", "health": "/health"}


@app.post("/ask")
def ask(req:AskRequest):
    return answer_question(req.question)

@app.post("/tickets",status_code=201)
def create_ticket(req:TicketCreate):
    category,priority,reason=suggest(req.title)
    if req.priority is not None:
        priority=req.priority
    try:
        return create_and_assign(store,req.title,category,priority,reason)
    except ValueError as e:
        raise HTTPException(status_code=400,detail=str(e)) 

    
        
        

@app.get("/health")
def health():
    return {"status":"ok"}
@app.get("/teams")
def teams():
    return store.list_groups()
@app.get("/tickets/{number}")
def tickets(number : str):
    result=store.get_ticket(number)
    if not result:
        raise HTTPException(status_code=404,detail="Ticket Not Found")
    return result

@app.get("/tickets")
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


