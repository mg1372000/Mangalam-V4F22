"""Disposable PostgreSQL regression for Admin-controlled started-BMR batch-number correction."""
import os, sys, json
from datetime import datetime, timezone

os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest",
                  DB_NAME=os.environ.get("TDB", "p0_batch_number"), SECRET_KEY="test-only")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A

N, F = 0, 0
def ok(label, condition, detail=""):
    global N, F
    N += 1
    if not condition: F += 1
    print(("PASS " if condition else "FAIL ") + label + ((" | " + str(detail)[:400]) if not condition else ""))

def call(c, method, path, body=None):
    r = getattr(c, method)(path, json=body if body is not None else {})
    return r.status_code, r.get_json()

def login(uid, pw):
    c=A.app.test_client(); r=c.post("/api/login",json={"id":uid,"password":pw})
    assert r.status_code==200,(uid,r.status_code,r.get_json())
    current=pw
    if r.get_json()["user"].get("mustChange"):
        current=pw+("A9x" if len(pw)<6 else "9x")
        changed=c.post("/api/change-password",json={"old":pw,"new":current})
        assert changed.status_code==200,changed.get_json()
        r=c.post("/api/login",json={"id":uid,"password":current})
        assert r.status_code==200 and not r.get_json()["user"]["mustChange"],r.get_json()
    return c,current

admin, apw=login("admin","admin123")
operator, opw=login("operator","operator123")
qc, qpw=login("qc","qc123")
# The correction is an electronic-signature action by the authorized production role.
status, mpin=call(operator,"post","/api/mpin/set",{"password":opw,"mpin":"628419"})
ok("Operator sets a six-digit MPIN for batch-number correction",status==200,mpin)

old="UT-BN-OLD-001"; source="UT-BN-SOURCE-001"; new="UT-BN-NEW-001"
with A.db() as conn:
    cur=conn.cursor()
    cur.execute("SELECT id FROM bmr_masters WHERE process='Isomerisation' ORDER BY version DESC LIMIT 1")
    master_id=cur.fetchone()["id"]
    for no,reactor in ((old,"R-301F"),(source,"R-301G")):
        cur.execute("INSERT INTO batches(batch_no,reactor,batch_size,process,status,start_at,created_by) VALUES (%s,%s,1000,'Isomerisation','Verified',now(),'admin') ON CONFLICT(batch_no) DO NOTHING",(no,reactor))
    cur.execute("INSERT INTO batch_bmr(batch_no,master_id,data,master_snapshot) VALUES (%s,%s,%s::jsonb,%s::jsonb) ON CONFLICT(batch_no) DO NOTHING",
                (old,master_id,json.dumps({"steps":{"0":{"op":{"by":"operator","role":"operator","at":"2026-12-30T08:00:00+05:30"}}}}),json.dumps({"header":{"bmrNo":"TEST-BMR"}})))
    cur.execute("INSERT INTO temperature_readings(batch_no,at,temp,by_user) VALUES (%s,now(),140,'operator')",(old,))
    cur.execute("INSERT INTO batch_consumption(batch_no,item,planned,actual) VALUES (%s,'Alpha Pinene',100,100)",(old,))
    cur.execute("INSERT INTO batch_sources(batch_no,src_batch,kg,by_user) VALUES (%s,%s,10,'operator')",(old,source))
    cur.execute("INSERT INTO qc_results(batch_no,iba,ratio,status,meets,by_user) VALUES (%s,60,1.4,'Approved',true,'qc')",(old,))
    cur.execute("INSERT INTO samples(batch_no,sample_type,sent_at,sent_by,status,sample_source) VALUES (%s,'BMR sample',now(),'operator','Sent','Reactor') RETURNING id",(old,))
    sid=cur.fetchone()["id"]
    cur.execute("INSERT INTO sample_history(sample_id,user_id,action,before,after,reason) VALUES (%s,'operator','SENT','{}'::jsonb,%s::jsonb,'test fixture')",
                (sid,json.dumps({"batch":old})))
    cur.execute("INSERT INTO request_ids(req_id,batch_no,user_id,operation) VALUES ('UT-BN-REQ',%s,'operator','logAdd')",(old,))
    cur.execute("INSERT INTO material_transactions(name,type,qty,batch_no,lot,by_user) VALUES ('Alpha Pinene','Issue',10,%s,'LOT-1','operator')",(old,))
    cur.execute("INSERT INTO alerts(kind,message,roles,batch_no) VALUES ('test','Batch number link test','operator',%s)",(old,))
    cur.execute("INSERT INTO archive_transfer_jobs(batch_no) VALUES (%s) ON CONFLICT(batch_no) DO NOTHING",(old,))
    cur.execute("SELECT data,master_snapshot,master_id FROM batch_bmr WHERE batch_no=%s",(old,)); before=cur.fetchone()

status, setting=call(admin,"get","/api/batch-number-edit-setting")
ok("Batch-number editing defaults to disabled",status==200 and setting.get("enabled") is False,setting)
status, denied=call(operator,"post","/api/batches/"+old+"/number",{"newBatchNo":new,"reason":"test","secret":"628419"})
ok("Operator cannot correct batch number while Admin setting is off",status==403,denied)
status, changed=call(admin,"put","/api/batch-number-edit-setting",{"enabled":True,"reason":"Enable controlled correction regression"})
ok("Admin can enable batch-number correction with audited reason",status==200 and changed.get("enabled") is True,changed)
status, denied=call(qc,"post","/api/batches/"+old+"/number",{"newBatchNo":new,"reason":"not allowed","secret":"628419"})
ok("QC role cannot correct a batch number",status==403,denied)
status, renamed=call(operator,"post","/api/batches/"+old+"/number",{"newBatchNo":new,"reason":"Correct transcription error","secret":"628419"})
ok("Authorized Operator corrects an already-started BMR number",status==200 and renamed.get("newBatchNo")==new,renamed)

with A.db() as conn:
    cur=conn.cursor()
    cur.execute("SELECT batch_no FROM batches WHERE batch_no=%s",(new,)); parent=cur.fetchone()
    cur.execute("SELECT batch_no FROM batch_bmr WHERE batch_no=%s",(new,)); bmr=cur.fetchone()
    cur.execute("SELECT batch_no FROM temperature_readings WHERE batch_no=%s",(new,)); reading=cur.fetchone()
    cur.execute("SELECT batch_no FROM batch_consumption WHERE batch_no=%s",(new,)); consumption=cur.fetchone()
    cur.execute("SELECT batch_no,src_batch FROM batch_sources WHERE batch_no=%s",(new,)); source_link=cur.fetchone()
    cur.execute("SELECT batch_no FROM qc_results WHERE batch_no=%s",(new,)); legacy=cur.fetchone()
    cur.execute("SELECT batch_no FROM samples WHERE id=%s",(sid,)); sample=cur.fetchone()
    cur.execute("SELECT batch_no FROM request_ids WHERE req_id='UT-BN-REQ'"); request_id=cur.fetchone()
    cur.execute("SELECT batch_no FROM material_transactions WHERE batch_no=%s",(new,)); material=cur.fetchone()
    cur.execute("SELECT batch_no FROM alerts WHERE kind='test' AND batch_no=%s",(new,)); alert=cur.fetchone()
    cur.execute("SELECT batch_no FROM archive_transfer_jobs WHERE batch_no=%s",(new,)); archive=cur.fetchone()
    cur.execute("SELECT data,master_snapshot,master_id FROM batch_bmr WHERE batch_no=%s",(new,)); after=cur.fetchone()
    cur.execute("SELECT after FROM sample_history WHERE sample_id=%s ORDER BY id LIMIT 1",(sid,)); hist=cur.fetchone()
    cur.execute("SELECT count(*) AS n FROM audit_log WHERE action='BATCH NUMBER CORRECTION' AND detail LIKE %s",("%"+old+"%"+new+"%",)); audit_row=cur.fetchone()
ok("Batch primary key changed",parent is not None)
ok("BMR master/version and signature data retained",bmr is not None and after["master_id"]==before["master_id"] and after["data"]==before["data"] and after["master_snapshot"]==before["master_snapshot"])
ok("Temperature and consumption links cascaded",reading is not None and consumption is not None)
ok("Both batch-source linkage and source identity retained",source_link is not None and source_link["src_batch"]==source)
ok("Legacy QC and current sample links updated",legacy is not None and sample is not None and sample["batch_no"]==new)
ok("Request IDs, material transactions, alerts and archive jobs updated",
   request_id is not None and request_id["batch_no"]==new and material is not None and alert is not None and archive is not None)
ok("Historical sample-history snapshot remains unchanged",hist is not None and hist["after"].get("batch")==old,hist)
ok("Append-only audit records old number, new number and correction",audit_row and audit_row["n"]>=1)

status, duplicate=call(operator,"post","/api/batches/"+source+"/number",{"newBatchNo":new,"reason":"duplicate test","secret":"628419"})
ok("Duplicate batch number is rejected",status==409,duplicate)

supervisor, spw=login("supervisor","super123")
status, mpin=call(supervisor,"post","/api/mpin/set",{"password":spw,"mpin":"628419"})
ok("Supervisor can set MPIN for batch-number correction",status==200,mpin)
source_new="UT-BN-SOURCE-NEW-001"
status, moved_source=call(supervisor,"post","/api/batches/"+source+"/number",{"newBatchNo":source_new,"reason":"Supervisor source-link test","secret":"628419"})
with A.db() as conn:
    source_link=conn.execute("SELECT src_batch FROM batch_sources WHERE batch_no=%s",(new,)).fetchone()
ok("Supervisor can correct a batch number and source-batch references follow",status==200 and source_link and source_link["src_batch"]==source_new,(moved_source,source_link))

# Change this test account's role to Manager and prove the third authorized role.
status, role=call(admin,"post","/api/users/supervisor/role",{"role":"manager"})
manager, mpw=login("supervisor",spw)
manager_no="UT-BN-MANAGER-001"; manager_new="UT-BN-MANAGER-002"
with A.db() as conn:
    conn.execute("INSERT INTO batches(batch_no,reactor,batch_size,process,status,start_at,created_by) VALUES (%s,'R-301H',1000,'Isomerisation','Verified',now(),'admin')",(manager_no,))
status, moved_manager=call(manager,"post","/api/batches/"+manager_no+"/number",{"newBatchNo":manager_new,"reason":"Manager permission test","secret":"628419"})
ok("Manager can correct a started batch number",status==200 and moved_manager.get("newBatchNo")==manager_new,(role,moved_manager))

status, off=call(admin,"put","/api/batch-number-edit-setting",{"enabled":False,"reason":"Disable after regression"})
ok("Admin can disable batch-number correction again",status==200 and off.get("enabled") is False,off)
status, denied=call(operator,"post","/api/batches/"+new+"/number",{"newBatchNo":"UT-BN-NEW-002","reason":"setting disabled","secret":"628419"})
ok("Correction is blocked after Admin disables the setting",status==403,denied)

print("TOTAL",N,"FAIL",F)
raise SystemExit(1 if F else 0)
