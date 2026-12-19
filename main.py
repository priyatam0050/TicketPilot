
from models import TicketStore
from importer import get_tickets_from_api
from rag import answer_question

import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
logging.getLogger("httpx").setLevel(logging.WARNING)

store=TicketStore()
flag=True
from ticket_service import suggest,create_and_assign

pr=["P1","P2","P3","P4"]
while(flag):
   
    print("Choose any of the below Option")

    print("1. Create")

    print("2. view list")

    print("3. filter by priority")

    print("4. Close")

    print("5. Import From API")

    print("6. Report")

    print("7. Search")

    print("8. ASK KB")

    print("9. Quit")
    
    in1=input()

    if in1=="1":
        print("To Create a Incident we need few details :")
        print("Please enter Title")
        title=input().strip()
        while title=='':
            print("Please enter a valid Title")
            title=input().strip()
        print("ASKING AI ...")
        category,priority,reason=suggest(title)
        print(f"AI Suggests Category = {category}, Priority = {priority} , Reason = {reason}")
        

        while True:
            try:
                print("Please enter to accept AI Priority or Type P1-P4 to Overide")
                user_priority=(input()).upper().strip()
                print("Assigning to the right Team ..... ")
                if user_priority=='':
                    ticket_details=create_and_assign(store,title,category,priority,reason)
                else:
                     ticket_details=create_and_assign(store,title,category,user_priority,reason)
                print(f"{ticket_details["number"]} Created Succesfully")
                break
            except ValueError:
                print("Please Enter Valid priority from below list")
                for i in pr:
                    print(i)
        
       
        if ticket_details:
            team=ticket_details["assignment_group"]
            confidence=ticket_details["confidence"]
            reason=ticket_details["assign_reason"]
            if team=="Service Desk Triage":
                print("!! Sent to Human Review - "+reason)
            else:
                print(f"Team : {team}\nConfidence : {confidence} \nReason :{reason}")
        
        

        

    elif in1=="2":
       store.showall()

    elif in1=="3":
        print("Enter priorty whcih you want to filter by")
        filter_priority=(input())
        store.filter_by_priority(filter_priority)

    elif in1=="4":
       print("Please Enter the Ticket Number you want to Close")
       ticket=input().strip().upper()
       store.close(ticket)
    
    elif in1=="5":
        ticket=get_tickets_from_api()
        count=0
        if len(ticket)>0:
            for i in ticket:
                title=i["title"]
                priority=i["priority"]
                category=i["category"]
                reason=i["reason"]
                try:
                    number=store.create(title,priority,category,reason)
                    count+=1
                except ValueError as e:
                    print(f"Ticket Creation skipped Beacuse of {e}")
            print(str(count)+" Ticket's created successfully")

    elif in1=='6':
        store.report()
    
    elif in1=='7':
         print("Please enter keyword you want to search")
         title=input().strip()
         while title=='':
            print("Please enter a valid keyword")
            title=input().strip()
         store.search(title)

    elif in1=="8":
         print("Please enter your Question")
         question=input().strip()
         while question=='':
            print("Please enter a valid Question")
            question=input().strip()
         print("Searching KB\n")
         result=answer_question(question)
         print(result["answer"])
         if result["sources"]:
            print("Sources : "+",".join(result["sources"]))

        
    elif in1=="9":
        store.quit()
        flag=False
        
    else:
        print("Invalid Input Please choose only from Given Options")

    