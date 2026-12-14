from agent import process_ticket
from models import TicketStore
import time

store=TicketStore()

tickets = [
    # Desktop & Software Support Team
    ("Please install Adobe Acrobat Pro on my workstation", "Desktop & Software Support Team"),
    ("Need a Visio license assigned to my profile", "Desktop & Software Support Team"),

    # Identity & Access Team
    ("Locked out of my Windows account after too many wrong password attempts", "Identity & Access Team"),
    ("Need MFA token reset after getting a new company phone", "Identity & Access Team"),

    # Information Security Team
    ("Received a suspicious phishing email asking for my SSO credentials", "Information Security Team"),
    ("Alert: unrecognized login attempt from an overseas IP address", "Information Security Team"),

    # Messaging & Collaboration Team
    ("Unable to access the shared marketing mailbox in Outlook", "Messaging & Collaboration Team"),
    ("Microsoft Teams calendar invites are not syncing with my email", "Messaging & Collaboration Team"),

    # Network Team
    ("Getting VPN error 809 when trying to connect from home", "Network Team"),
    ("Office Wi-Fi drops every few minutes on the 3rd floor", "Network Team"),

    # Workplace Hardware Team
    ("My laptop won't power on even when plugged into the charger", "Workplace Hardware Team"),
    ("External monitor is flickering and not detecting HDMI input", "Workplace Hardware Team"),

    #Vague Tickets (3 total — Service Desk Triage)
    ("laptop issue", "Service Desk Triage"),
    ("urgent help needed", "Service Desk Triage"),
    ("it's broken again", "Service Desk Triage"),

    #Boundary Cases (3 total — Expected Team & Rationale)
    ("my account was hacked", "Information Security Team"),
    ("Outlook crashes after the Windows update", "Messaging & Collaboration Team"),
    ("docking station has no internet", "Workplace Hardware Team"),

    #hard ticket
    ("New joiner starting Monday needs all accounts set up", "Identity & Access Team"),
    ("Emails to our client’s domain keep bouncing back", "Messaging & Collaboration Team"),
    ("Internal sites load very slowly only when I’m in the office", "Network Team"),
    ("The printer on the 2nd floor keeps jamming", "Workplace Hardware Team"),
    ("VPN won’t connect and Outlook isn’t syncing", "Service Desk Triage"),
    ("I left my company laptop in a taxi", "Information Security Team"),

]


total=len(tickets)
system_Issue=0
escalation_correct=0
assign_correct=0
over_escalated=0
wrong_assigned=0

for i in tickets:
    title=i[0]
    exp_Result=i[1]
    number=store.create(title,'P4',"EVAL","EVAL")
    try:
        process_ticket(number,title)
        
        ticket_details=store.get_ticket(number)
        if not ticket_details:
            print("unable to find the ticket")
            system_Issue+=1
            continue
        got_result=ticket_details["assignment_group"]
        if exp_Result==got_result:
            if exp_Result=="Service Desk Triage":
                escalation_correct+=1

            else:
                assign_correct+=1

        elif got_result=="Service Desk Triage":
            over_escalated+=1
            print("❌", title, "| expected:", exp_Result, "| got:", got_result, "|", ticket_details["confidence"], "|", ticket_details["assign_reason"])


        else:
            wrong_assigned+=1
            print("❌", title, "| expected:", exp_Result, "| got:", got_result, "|", ticket_details["confidence"], "|", ticket_details["assign_reason"])

    except Exception as e:
        print("💥 Error on:", title, "→", e)
        system_Issue += 1
    
    finally:
        store.delete(number)
        time.sleep(10)

print(f"Result \nAssigned Correct : {assign_correct} \nEscalated Correct :{escalation_correct} \nOver Escalated : {over_escalated}\nWrons Assigned :{wrong_assigned}\nSystem Issues : {system_Issue}")
