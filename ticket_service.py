from llm import classify_tickets_with_tools
from agent import process_ticket
from models import TicketStore
import time
import logging

logger = logging.getLogger(__name__)


def sweep_stuck(store):
    tickets=store.stuck_tickets()
    if len(tickets)==0:
        logger.info("sweeper: no stuck tickets")
        return
    else:
        logger.info(f"sweeper: found {len(tickets)} stuck tickets")
        for i in tickets:
            assign_in_background(store,i["number"],i["title"])


def assign_in_background(store,number,title):
    start=time.perf_counter()
    try:
        process_ticket(number,title)
    except Exception as e:
        logger.error(f"{number}: background assignment failed: {e}")
        store.escalate(number,"Background assignment failed: " + str(e))
    logger.info(f"{number}: background agent took {time.perf_counter() - start:.1f}s")

def suggest(title):
    start=time.perf_counter()

    ai=classify_tickets_with_tools(title)
    logger.info(f"classify took {time.perf_counter() - start:.1f}s")
    if ai is None:
        category="Unclassified"
        priority="P4"
        reason="AI unavailable"
    else:
        category=ai.category
        priority=ai.priority
        reason=ai.reason

    return category,priority,reason
def create_and_assign(store,title,category,priority,reason):
    
    number=store.create(title,priority,category,reason)
    start=time.perf_counter()
    process_ticket(number,title)
    logger.info(f"{number}: agent took {time.perf_counter() - start:.1f}s")
    return store.get_ticket(number)


if __name__=="__main__":
    store=TicketStore()
    title="MY vpn is not wokring"
    category,priority,reason=suggest(title)
    print(category,priority,reason)
    print(create_and_assign(store,title,category,priority,reason))

