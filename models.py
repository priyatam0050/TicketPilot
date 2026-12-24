
import os
from pgvector.psycopg import register_vector
from dotenv import load_dotenv
import difflib
from psycopg_pool import ConnectionPool
load_dotenv()
db_url=os.getenv("DATABASE_URL")
pool=ConnectionPool(db_url,open=True,min_size=1, max_size=5,configure=register_vector,check=ConnectionPool.check_connection,kwargs={"autocommit":True})
class Ticket:
    Allowed_priority=["P1","P2","P3","P4"]

    def __init__(self,number,title,priority="P4",status="Open",category="",reason="",assignment_group="",confidence="",assign_reason=""):
        self.number=number
        self.title=title
        self.priority=priority
        self.status=status
        self.category=category
        self.reason=reason
        self.assignment_group=assignment_group
        self.confidence=confidence
        self.assign_reason=assign_reason


    @property
    def priority(self):
        return self._priority

    @priority.setter
    def priority(self,value):
        if value.upper() not in self.Allowed_priority:
            raise ValueError(f"priorities must be in {",".join(self.Allowed_priority)}")
        self._priority=value.upper()
        
    def close(self):
        if self.status=="Closed":
            print(self.number+" is already closed")
        else:
            self.status="Closed"
            print(self.number+" is closed")
    def __str__(self):
        return (f"{self.number} | {self.title} | {self.priority} | {self.status} | {self.category} |{self.assignment_group} | {self.confidence} | {self.assign_reason}")
    
class TicketStore:

    Inc_def="INC0000001"

    def __init__(self):
       
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("""CREATE TABLE IF NOT EXISTS ticket(number TEXT PRIMARY KEY,title TEXT,priority TEXT,status TEXT,category Text,reason Text)""")
            cursor.execute("CREATE TABLE IF NOT EXISTS assignment_group (name TEXT PRIMARY KEY, description TEXT, examples TEXT)")
            cursor.execute("ALTER TABLE ticket ADD COLUMN IF NOT EXISTS created_at timestamptz")
            cursor.execute("ALTER TABLE ticket ADD COLUMN IF NOT EXISTS assign_reason text")
            cursor.execute("ALTER TABLE ticket ADD COLUMN IF NOT EXISTS confidence text")
            cursor.execute("ALTER TABLE ticket ADD COLUMN IF NOT EXISTS assignment_group text")
            cursor.execute("ALTER TABLE ticket ALTER COLUMN created_at SET DEFAULT now()")

        

    def list_groups(self):
        
        final_grp=[]
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("select name,description,examples from assignment_group  ORDER BY name")
            rows= cursor.fetchall()
        if len(rows)==0:
            return []
        for i in rows:
            group={}
            group["name"]=i[0]
            group["description"]=i[1]
            group["examples"]=i[2]
            final_grp.append(group)
        return final_grp
    
    def get_ticket(self,number):
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("select number,title,priority,status,category,assignment_group,confidence,assign_reason from ticket where number=%s",(number,))
            db_result=cursor.fetchall()
        result={}
        if len(db_result)==0:
            return None
        for i in db_result:
            result["number"]=i[0]
            result["title"]=i[1]
            result["priority"]=i[2]
            result["status"]=i[3]
            result["category"]=i[4]
            result["assignment_group"]=i[5]
            result["confidence"]=i[6]
            result["assign_reason"]=i[7]
        return result

    
    def assign(self,number,group,confidence,reason):

        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("select number from ticket where number=%s",(number,))
            ticket=cursor.fetchall()
        if len(ticket)==0:
            result=number+" not found"
            return {"success":False,"message":result}

        grp=self.list_groups()
        grp_names=[]
       
        for i in grp:
            grp_names.append(i["name"])
           
        conf=["High","Low","Medium"]
        result=number+" is assigned to "+group
        if group not in grp_names:
            match=difflib.get_close_matches(group,grp_names,n=1,cutoff=0.5)
            if match:
                result=group+" is not a team name. Did you mean " + match[0] +" ? Valid Teams :\n"+",".join(grp_names)
            else:
                result=group+" is not in the defined teams \n"+",".join(grp_names)
            return {"success":False,"message":result}
        if confidence not in conf:
            result=confidence+" is not the defined List\n"+",".join(conf)
            return {"success":False,"message":result}
        

        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("UPDATE ticket SET assignment_group=%s,confidence=%s,assign_reason=%s WHERE number=%s",(group,confidence,reason,number))
        return {"success":True,"message":result}
    
    def escalate(self,number,reason):
        group="Service Desk Triage"
        confidence="Low"
        reason="Escalated by AI: " + reason
        return self.assign(number,group,confidence,reason)

    
    
    
       

         
    def showall(self):
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("SELECT number, title, priority, status, category, reason, assignment_group, confidence, assign_reason from ticket order by number")
            ticket=cursor.fetchall()
        if len(ticket)==0:
            print("No Tickets found")
            return
        for i in ticket:
            ticket_instance=Ticket(i[0],i[1],i[2],i[3],i[4],i[5],i[6],i[7],i[8])
            print(ticket_instance)

    def list_tickets(self):
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("SELECT number, title, priority, status, category, reason, assignment_group, confidence, assign_reason from ticket order by number")
            ticket=cursor.fetchall()
        if len(ticket)==0:
            return []
        ticket_list=[]
        for i in ticket:
            tic={}
            tic["number"]=i[0]
            tic["Title"]=i[1]
            tic["Priority"]=i[2]
            tic["Status"]=i[3]
            tic["Category"]=i[4]
            tic["Reason"]=i[5]
            tic["Team"]=i[6]
            tic["Confidence"]=i[7]
            tic["Assign Reason"]=i[8]
            ticket_list.append(tic)
        return ticket_list

        

    def filter_by_priority(self,p):
  
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("select * from ticket where priority=%s order by number",(p.upper(),))
            tickets=cursor.fetchall()
        if len(tickets)==0:
            print("No Tickets found for Priority "+p)
            return 
        for i in tickets:
            ticket_instance=Ticket(i[0],i[1],i[2],i[3],i[4],i[5])
            print(ticket_instance)

            
    def close(self,number):

        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("select status from ticket where number=%s",(number,))
            ticket=cursor.fetchall()
        if len(ticket)==0:
            print(f"{number} NOT FOUND ")
            return 
        
        ticket_status=ticket[0][0]
        
        if ticket_status=="Closed":
            print(str(number)+" is already Closed")
            return 
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("UPDATE ticket SET status='Closed' where number=%s",(number,))
        print(str(number) +" is Closed")

       
    
    def getinc(self):
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("select count(*) from ticket")
            count=cursor.fetchall()[0][0]
       
        if count==0:
            return self.Inc_def
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("select max(number) from ticket")
            ticket=cursor.fetchall()
        
        inc1=ticket[0][0]
        
        inc1=int(inc1[3:])
        inc1+=1
        inc1=str(inc1)
        inc1=inc1.zfill(7)
        str1="INC"
        str1+=inc1
        return str1
    def quit(self):
        pool.close()
        return
        
    def delete(self,number):

        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("delete from ticket where number=%s",(number,))
        

    def create(self,title,priority,category="",reason=""):
        number=self.getinc()
        t=Ticket(number,title,priority,category=category,reason=reason)
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("INSERT INTO ticket(number,title,priority,status,category,reason) VALUES(%s,%s,%s,%s,%s,%s)",(t.number,t.title,t.priority,t.status,t.category,t.reason))
        

        return number
    def report(self):
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("select count(*) from ticket")
            count=cursor.fetchall()[0][0]
        if count==0:
            print("No Tickets to report")
            return
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("select priority,COUNT(*) from ticket GROUP BY priority ORDER BY priority")
            print("--- Tickets by priority ---")
            ticket=cursor.fetchall()
            for i in ticket:
                print(f"{i[0]} : {i[1]}")
            cursor.execute("select status,COUNT(*) from ticket GROUP BY status ORDER BY status")
            print("--- Tickets by Status ---")
            ticket=cursor.fetchall()
            for i in ticket:
                print(f"{i[0]} : {i[1]}")
            cursor.execute("select category,COUNT(*) from ticket GROUP BY category ORDER BY category")
            print("--- Tickets by Category ---")
            ticket=cursor.fetchall()
            for i in ticket:
                print(f"{i[0]} : {i[1]}")
            print("Total Tickets : "+str(count))

    def stuck_tickets(self):
        with pool.connection() as conn:
            cursor=conn.cursor()
            cursor.execute("select number,title from ticket where assignment_group IS NULL AND created_at IS NOT NULL AND created_at < now() - interval '2 minutes' ORDER BY created_at LIMIT 10")
            records=cursor.fetchall()
        stuck=[]
        for i in records:
            temp={}
            temp["number"]=i[0]
            temp["title"]=i[1]
            stuck.append(temp)
        return stuck
    

    def search(self,keyword):

        with pool.connection() as conn:
            cursor=conn.cursor()
            keyword="%"+keyword+"%"
            cursor.execute("select * from ticket where title ILIKE %s order by number",(keyword,))
            ticket=cursor.fetchall()
        if len(ticket)==0:
            print("No tickets Found with the given keyword")
            return
        for i in ticket:
            ticket_instance=Ticket(i[0],i[1],i[2],i[3],i[4],i[5])
            print(ticket_instance)
    def similar_tickets(self,keyword):
        with pool.connection() as conn:
            cursor=conn.cursor()
            keyword="%"+keyword+"%"
            cursor.execute("SELECT * FROM TICKET WHERE TITLE ILIKE %s AND STATUS = 'Open' ORDER BY NUMBER LIMIT 5",(keyword,))  
            tickets=cursor.fetchall()
        tic=[]
        for i in tickets:
            tic1={}
            tic1["number"]=i[0]
            tic1["title"]=i[1]
            tic1["priority"]=i[2]
            tic1["status"]=i[3]
            tic1["category"]=i[4]
            tic1["reason"]=i[5]
            tic.append(tic1)
        return tic
if __name__=="__main__":
    k= TicketStore()
    #print(k.similar_tickets("outlook"))
    #print(k.get_ticket('INC0000128'))
    
    #print(k.escalate("INC0000002","could be Network or Security"))
    #print(k.get_ticket("INC0000128"))
    #print(k.getinc())
    #print(k.assign("INC0000128", "Network", "High", "test"))
    #pool.close()
    #n = k.create("stuck test", "P4")
    print(k.stuck_tickets())
    pool.close()
   