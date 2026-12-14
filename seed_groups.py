import psycopg
import os
from dotenv import load_dotenv

load_dotenv()

connection=psycopg.connect(os.getenv("DATABASE_URL"))
cursor=connection.cursor()
cursor.execute("CREATE TABLE IF NOT EXISTS assignment_group(name TEXT PRIMARY KEY,description TEXT,examples TEXT)")
connection.commit()

GROUPS = [
    (
        "Workplace Hardware Team",
        "Supports physical IT equipment on-site and remotely, including laptops, monitors, docking stations, office printers, hardware replacements, and urgent battery safety issues.",
        '"laptop won\'t power on", "external monitor not detected via dock", "swollen laptop battery"',
    ),
    (
        "Service Desk Triage",
        "Use when the ticket is unclear, could belong to more than one team, doesn’t match any team, or more details are needed from the user.",
        '"something is not working, need help urgently"',
    ),
    (
        "Identity & Access Team",
        "Manages routine user account lifecycle and standard access requests, including forgotten password resets, locked accounts, setting up PVP-Guard MFA on a new phone, shared drive permissions, new joiner onboarding accounts, and revoking access for leavers. Does not handle suspected security breaches or unauthorized logins.",
        '"locked out of account after wrong password", "set up PVP-Guard MFA on a new phone", "request access to Finance shared drive"',
    ),
    (
        "Desktop & Software Support Team",
        "Handles application installations from the PVP AppStore, software crashes (except Outlook), paid license requests, PVP-Chat audio/video troubleshooting, and stuck operating system updates.",
        '"need a Visio license assigned", "PVP-Chat microphone not working", "Windows update stuck at 80%"',
    ),
    (
        "Messaging & Collaboration Team",
        "Administers corporate email and all Outlook issues, including crashes, desktop and mobile sync failures, mailbox storage quotas, email signatures, distribution lists, and bounced email delivery errors",
        '"Outlook keeps crashing on startup", "mailbox full and cannot receive emails", "Outlook not syncing on mobile phone"',
    ),
    (
        "Network Team",
        "Handles all internal and remote connectivity issues, including VPN connections, office Wi-Fi, guest wireless access, slow internet speeds, and internal DNS resolution.",
        '"VPN error 809 when working from home", "office Wi-Fi keeps disconnecting", "cannot reach internal intranet sites"',
    ),
    (
        "Information Security Team",
        "Investigates only incidents where an attack, unauthorized access, or data leak is suspected, including phishing emails, malicious attachments, compromised accounts, lost or stolen devices (risk of data exposure), and urgent security alerts across PVP Corp systems.",
        '"I think someone logged into my account", "received a suspicious wire-transfer phishing email", "accidentally clicked a suspicious link in an email"',
    ),
]

for i in GROUPS:
    cursor.execute("INSERT INTO assignment_group(name,description,examples) VALUES(%s,%s,%s) on CONFLICT(name) do UPDATE SET description=EXCLUDED.description,examples=EXCLUDED.examples",(i[0],i[1],i[2]))
connection.commit()

cursor.execute("select * from assignment_group")
print(cursor.fetchall())