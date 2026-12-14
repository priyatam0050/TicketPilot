import streamlit as st
from models import TicketStore
from rag import answer_question

@st.cache_resource
def store():
    return TicketStore()

st.title("Ticket Pilot")


kb_tag,kb_tickets=st.tabs(["ASK KB","Tickets"])
with kb_tag:
    question=st.text_input("Ask a support Question")
    btn=st.button("ASK")
    if btn:
        if question.strip()=='':
            st.warning("Please enter a valid question")
        else:
            with st.spinner("Searching KB....."):
                answer=answer_question(question)
            st.markdown(answer["answer"])
            if answer["sources"]:
                st.caption("Sources : "+",".join(answer["sources"]))
            
with kb_tickets:
   
    ticket=store()
    result=ticket.list_tickets()
    hum_tick=0
    for i in result:
        if i["Team"]=="Service Desk Triage":
            hum_tick+=1

    teams=ticket.list_groups()
    final_teams=['ALL']
    for i in teams:
        final_teams.append(i["name"])

    selected=st.selectbox("Priority",["ALL","P1","P2","P3","P4"])

    selected_team=st.selectbox("Team",final_teams)

    
    if selected!='ALL':
        sel_res=[]
        for i in result:
            if i["Priority"]==selected:
                sel_res.append(i)
        result=sel_res
    if selected_team!="ALL":
        tem_res=[]
        for i in result:
              if i["Team"]==selected_team:
                tem_res.append(i)
        result=tem_res

    
    st.dataframe((result))
    st.metric("Total",str(len(result)))
    st.metric("Needs Review",str(hum_tick))
        

    
