from llm import SIMILAR_TOOL
from models import TicketStore
from rag import search_kb
from llm import client,name
import json
import logging
logger = logging.getLogger(__name__)



AGENT_INSTRUCTIONS= """Role: “You are an IT service desk triage agent for PVP Corp.”
Process: first list_groups. If the issue is unclear, use search_kb. Optionally use similar_tickets to spot duplicates.
Finish: always end with exactly one assign_ticket or escalate_ticket.
Rules: use exact team names from list_groups, never invent a team. If two teams fit equally, or the ticket is too vague, escalate, don’t guess
Never reply with plain text or ask the user questions. Always finish by calling assign_ticket or escalate_ticket.
Confidence: High = clearly one team, Medium = likely, Low = don’t assign, escalate instead."""
store = TicketStore()





def run_tool(name, args, number):
        try:
            if name=="list_groups":
                return store.list_groups()
            elif name=="escalate_ticket":
                return store.escalate(number,args["reason"])
            elif name=="search_kb":
                return search_kb(args["question"])
            elif name=="assign_ticket":
                return store.assign(number,args["group"],args["confidence"],args["reason"])
            elif name=="similar_tickets":
                 return store.similar_tickets(args["keyword"])
            else:
                 return "Error: unknown tool " + name
        except Exception as e:
             return "Error : "+str(e)

LIST_GROUPS_TOOL={

    "type":"function",
    "name":"list_groups",
    "description":"get all the teams with descriptions and examples.call this first",
    "parameters":{
        "type": "object",
       "properties":{},
       "required":[],
    },

}

SEARCH_KB_TOOL={

    "type":"function",
    "name":"search_kb",
    "description":"Search IT knowledge base articles. Use it to understand an unclear issue and which area it belongs to",
    "parameters":{
        "type": "object",
         "required":["question"],
       "properties":{
          "question":{
              "type":"string",
              "description":"The user’s issue in plain words, e.g. ‘VPN error 809 at home’."
          }
       },
      
    },

}

ASSIGN_TOOL={

    "type":"function",
    "name":"assign_ticket",
    "description":"Assign the ticket when one team clearly fits. Use the exact team name from list_groups.",
    "parameters":
    {
        "type":"object",
        "required":["group","confidence","reason"],
        "properties":{
            "group":{
                "type":"string",
                "description":"Exact team name from list_groups",
            },
             "confidence":{
                "type":'string',
                "enum":["High","Medium","Low"],
                 "description":"High = clearly this team, Medium = likely, Low = unsure",
            },
             "reason":{
                "type":"string",
                 "description":"One sentence: why this team"
            }
        },
    },

}

ESCALATE_TOOL={
    "type":"function",
    "name":"escalate_ticket",
    "description":"Use when the ticket is too vague, no team fits, or it could belong to more than one team. Sends it to a human in Service Desk Triage.",
    "parameters":{
        "type":"object",
        "required":["reason"],
        "properties":{
            "reason":{
                "type":"string",
                "description":"Why it can’t be assigned confidently, e.g. ‘could be Network or Security’."
            }
        }
    }
}

AGENT_TOOLS = [SIMILAR_TOOL, LIST_GROUPS_TOOL, SEARCH_KB_TOOL, ASSIGN_TOOL, ESCALATE_TOOL]
def process_ticket(number,title):
     done = False
     ticket_txt="Ticket "+number+" Title :" +title
     interaction=client.interactions.create(model=name,system_instruction=AGENT_INSTRUCTIONS,input=ticket_txt,tools=AGENT_TOOLS)
     for k in range(7):
        tools_reply=[]
        for i in interaction.steps:
           
            if i.type=="function_call":
                logger.info(f"Round {k} → {i.name} {i.arguments}")
                result = run_tool(i.name, i.arguments, number)
                tools_reply.append({
                        "type": "function_result",
                        "name": i.name,
                        "call_id": i.id,
                        "result":  json.dumps(result)
                })
                if (i.name=="assign_ticket" or i.name=="escalate_ticket") and (isinstance(result,dict) and result.get("success")):
                     done=True
                     break
        if done==True:
             break
        if (tools_reply)==[]:
                logger.warning(f"AI’s text : {interaction.output_text}")
                break
        interaction=client.interactions.create(model=name,system_instruction=AGENT_INSTRUCTIONS,previous_interaction_id=interaction.id,input=tools_reply,tools=AGENT_TOOLS)
        
     if not done:
          logger.error(f"{number}: agent did not reach a decision, escalated")
          store.escalate(number,"Agent did not reach a decision")
     return done
          
     

            
            





if __name__=="__main__":
     pass
     #print(len(AGENT_TOOLS))
     #print(run_tool("list_groups", {}, None))
     #print(run_tool("similar_tickets", {"keyword": "outlook"}, None))
     #print(run_tool("assign_ticket", {"group":"Network Team","confidence":"High","reason":"test"}, "INC0000002"))
     #print(run_tool("escalate_ticket", {"reason": "Nothing found"}, "INC0000002"))
     #print(run_tool("assign_ticket", {"group":"Network Team"}, "INC0000002"))
     #print(run_tool("fly_to_moon", {}, None))
     #print(run_tool(("search_kb"),{"question":"vpn issue unable to connect"},None))
     #print (process_ticket("INC0000127","I think someone logged into my account, I got an MFA prompt I didn’t request")) 
     #print (process_ticket("INC0000128","something is not working, please help")) 

     #print (process_ticket("INC0000129","Outlook keeps crashing when I open it")) 
     #print(process_ticket("INC0000144", "unable to connect to vpn and wifi"))

     print(run_tool("assign_ticket", {"group": "Network", "confidence": "High", "reason": "test"}, "INC0000128"))
     print(run_tool("assign_ticket", {"group": "Pizza", "confidence": "High", "reason": "test"}, "INC0000128"))

        

