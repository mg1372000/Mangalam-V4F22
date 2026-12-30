import os, sys, base64, io
from datetime import timedelta
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "p2t"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
N=[0]; F=[0]
def ok(t,c,info=""):
    N[0]+=1
    if not c: F[0]+=1
    print(("PASS " if c else "FAIL ")+t+((" | "+str(info)[:300]) if (info and not c) else ""))
def cl(uid,pw,new=None):
    c=A.app.test_client(); r=c.post("/api/login",json={"id":uid,"password":pw}); assert r.status_code==200,r.json
    if r.json["user"]["mustChange"]:   # a password change ends every session: sign in again
        new_pw = new or pw + ("A9x" if len(pw) < 6 else "9x")
        r = c.post("/api/change-password", json={"old": pw, "new": new_pw}); assert r.status_code == 200, (uid, r.json)
        r = c.post("/api/login", json={"id": uid, "password": new_pw}); assert r.status_code == 200, (uid, r.json)
    return c
def P(c,u,j=None,m="post"): r=getattr(c,m)(u,json=j if j is not None else {}); return r.status_code,(r.json if r.is_json else r.data)
def G(c,u): r=c.get(u); return r.status_code,(r.json if r.is_json else r.data)
ad=cl("admin","admin123")
for k,v in [("plant","Plant 1"),("plant","Plant 2"),("department","Production"),("department","Maintenance"),("department","Quality"),("designation","Operator"),("designation","Engineer")]:
    s,j=P(ad,"/api/org",{"kind":k,"name":v}); assert s==200,j
s,j=P(ad,"/api/org",{"kind":"plant","name":"plant 1"}); ok("duplicate list item refused",s==400)
s,j=P(op:=A.app.test_client(),"/api/org",{"kind":"plant","name":"x"}); ok("anonymous cannot edit lists",s==401)
def mk(uid,role,name,dept,desig="Operator",plant="Plant 1",emp=None):
    s,j=P(ad,"/api/users",{"id":uid,"password":"Passw0rd1","role":role,"name":name,"empNo":emp or uid.upper(),"department":dept,"designation":desig,"plant":plant}); assert s==200,j
mk("mgrp","manager","Mgr Prod","Production","Engineer"); mk("mgrm","manager","Mgr Maint","Maintenance","Engineer")
mk("emp1","operator","Emp One","Production"); mk("emp2","operator","Emp Two","Production"); mk("emp3","operator","Emp Three","Maintenance"); mk("emp4","operator","Emp Four","Quality")
s,j=P(ad,"/api/users",{"id":"bad1","password":"Passw0rd1","role":"operator","department":"Nowhere"}); ok("profile department must be in Admin list",s==400,j)
s,j=P(ad,"/api/users/mgrp/departments",{"departments":["Production","Quality"]}); ok("admin assigns two departments to manager",s==200,j)
s,j=P(ad,"/api/users/emp1/departments",{"departments":["Production"]}); ok("departments only for managers",s==400)
s,j=P(ad,"/api/users/mgrm/departments",{"departments":["Maintenance"]})
s,j=P(ad,"/api/users/mgrm/departments",{"departments":["Zzz"]}); ok("unknown department refused",s==400)
mp=cl("mgrp","Passw0rd1"); mm=cl("mgrm","Passw0rd1"); e1=cl("emp1","Passw0rd1"); e2=cl("emp2","Passw0rd1"); e3=cl("emp3","Passw0rd1"); e4=cl("emp4","Passw0rd1")
# per-tab sessions
tk1=A.app.test_client(); r=tk1.post("/api/login",json={"id":"emp1","password":"Passw0rd1"+"9x"}); ok("e1 login tab1",r.status_code==200,r.json)
tk2=A.app.test_client(); r=tk2.post("/api/login",json={"id":"emp3","password":"Passw0rd1"+"9x"}); ok("e3 login tab2",r.status_code==200,r.json)
ok("tab1 is e1",G(tk1,"/api/me")[1]["user"]["id"]=="emp1" if "user" in G(tk1,"/api/me")[1] else G(tk1,"/api/me")[1].get("id")=="emp1",G(tk1,"/api/me")[1])
old_tok=tk1.token; tk1.post("/api/logout")
ok("logout tab1 leaves tab2 signed in",G(tk2,"/api/me")[1]["user"]["id"]=="emp3" and G(tk1,"/api/me")[1]["user"] is None)
ok("logged-out token is dead on the server",A.app.test_client().get("/api/suggestions/meta",headers={"X-Session":old_tok}).status_code==401)
me=G(e1,"/api/me")[1]; pr=me.get("profile") or me["user"]
ok("profile has name, id, last login",pr.get("name")=="Emp One" and pr.get("lastLogin"),pr)
# role menus / permissions
ok("operator cannot list users",G(e1,"/api/users")[0]==403 and G(ad,"/api/users")[0]==200)
ok("manager cannot list users",G(mp,"/api/users")[0]==403)
ok("operator cannot open queue",G(e1,"/api/suggestions/queue")[0]==403 and G(e1,"/api/ot/queue")[0]==403 and G(e1,"/api/ot/register?year=2026&month=11")[0]==403)
# suggestions
ok("categories list",len(G(e1,"/api/suggestions/meta")[1]["categories"])==11)
sg={"category":"Safety","plant":"Plant 1","department":"Production","title":"Guard rail","details":"Fit rail at pump","benefit":"Safer","location":"Pump area"}
s,j=P(e1,"/api/suggestions",sg); ok("employee submits suggestion; routed to Production manager",s==200 and j["assignedTo"]=="mgrp",j); sid=j["id"]
s,j=P(e3,"/api/suggestions",dict(sg,title="Maint idea")); ok("maintenance suggestion routed to mgrm",j["assignedTo"]=="mgrm",j); sid3=j["id"]
s,j=P(e4,"/api/suggestions",dict(sg,title="Quality idea")); sid4=j["id"]
s,j=P(e1,"/api/suggestions",dict(sg,category="Bogus")); ok("bad category refused",s==400)
s,j=P(e1,"/api/suggestions",dict(sg,title="")); ok("title required",s==400)
pdf=base64.b64encode(b"%PDF-1.4 test").decode()
s,j=P(e1,"/api/suggestions",dict(sg,title="With att",att={"name":"a.pdf","data":pdf})); ok("attachment accepted",s==200,j); sida=j["id"]
s,j=P(e1,"/api/suggestions",dict(sg,att={"name":"a.exe","data":pdf})); ok("exe attachment refused",s==400)
s,j=P(e1,"/api/suggestions",dict(sg,att={"name":"a.pdf","data":base64.b64encode(b"nope").decode()})); ok("content/type mismatch refused",s==400)
big=base64.b64encode(b"%PDF"+b"0"*(5*1024*1024)).decode()
s,j=P(e1,"/api/suggestions",dict(sg,att={"name":"b.pdf","data":big})); ok("attachment over 5 MB refused",s in (400,413),j)
r=e1.get("/api/suggestions/%d/attachment"%sida); ok("owner downloads attachment",r.status_code==200 and r.data.startswith(b"%PDF"))
ok("other employee cannot read pending",G(e2,"/api/suggestions/%d"%sid)[0]==403 and e2.get("/api/suggestions/%d/attachment"%sida).status_code==403)
ok("own-dept manager can read pending; other dept cannot",G(mp,"/api/suggestions/%d"%sid)[0]==200 and G(mm,"/api/suggestions/%d"%sid)[0]==403)
q=G(mp,"/api/suggestions/queue")[1]["rows"]; ids={r["id"] for r in q}
ok("manager queue scoped to own departments",sid in ids and sid4 in ids and sid3 not in ids,ids)
ok("admin queue sees all",{sid,sid3,sid4}<={r["id"] for r in G(ad,"/api/suggestions/queue")[1]["rows"]})
ok("mine lists own only",all(r["empName"]=="Emp One" for r in G(e1,"/api/suggestions/mine")[1]["rows"]))
ok("approved list empty before approval",G(e2,"/api/suggestions/approved")[1]["rows"]==[])
s,j=P(mm,"/api/suggestions/%d/decision"%sid,{"decision":"approve"}); ok("other-dept manager cannot approve",s==403)
s,j=P(mp,"/api/suggestions/%d/decision"%sid,{"decision":"reject"}); ok("reject needs remark",s==400)
s,j=P(mp,"/api/suggestions/%d/decision"%sid,{"decision":"approve","remarks":"good"}); ok("manager approves",s==200 and j["status"]=="Approved",j)
s,j=P(mp,"/api/suggestions/%d/decision"%sid,{"decision":"reject","remarks":"x"}); ok("cannot decide twice",s==409)
s,j=P(mp,"/api/suggestions/%d/decision"%sid4,{"decision":"reject","remarks":"not now"}); ok("manager rejects with remarks",s==200)
ok("approved visible to every logged-in user",sid in {r["id"] for r in G(e2,"/api/suggestions/approved")[1]["rows"]} and G(e2,"/api/suggestions/%d"%sid)[0]==200)
ok("rejected stays hidden from others",G(e2,"/api/suggestions/%d"%sid4)[0]==403 and sid4 not in {r["id"] for r in G(e2,"/api/suggestions/approved")[1]["rows"]})
ok("history recorded",[h["action"] for h in G(e1,"/api/suggestions/%d"%sid)[1]["history"]]==["Submitted","Approved"])
mp_own=P(ad,"/api/users/mgrp/profile",{"name":"Mgr Prod","empNo":"MGRP","department":"Production","designation":"Engineer","plant":"Plant 1"})
s,j=P(mp,"/api/suggestions",dict(sg,title="Mgr own")); sidm=j["id"]
s,j=P(mp,"/api/suggestions/%d/decision"%sidm,{"decision":"approve"}); ok("manager cannot approve own suggestion",s==403)
s,j=P(ad,"/api/suggestions/%d/decision"%sidm,{"decision":"approve","remarks":"ok"}); ok("admin can approve it (fallback)",s==200)
# overtime
today=A.now_ist().date(); D1=(today-timedelta(days=2)).isoformat(); D2=(today-timedelta(days=1)).isoformat()
ot={"date":D1,"regularShift":"A","extraShift":"B","hours":4,"reason":"Extra Work","details":"Tank clean","remarks":"emp note"}
s,j=P(e1,"/api/ot",ot); ok("OT submitted",s==200 and j["assignedTo"]=="mgrp",j); o1=j["id"]
s,j=P(e1,"/api/ot",ot); ok("duplicate date+extra shift refused",s==400)
s,j=P(e1,"/api/ot",dict(ot,date=(today+timedelta(days=1)).isoformat())); ok("future date refused",s==400)
s,j=P(e1,"/api/ot",dict(ot,date=D2,hours=0)); ok("zero hours refused",s==400)
s,j=P(e1,"/api/ot",dict(ot,date=D2,hours=25)); ok("over 24 hours refused",s==400)
s,j=P(e1,"/api/ot",dict(ot,date=D2,hours=1.3)); ok("odd step refused",s==400)
s,j=P(e1,"/api/ot",dict(ot,date=D2,reason="Other")); ok("Other needs text",s==400)
s,j=P(e1,"/api/ot",dict(ot,date=D2,reason="Reliever Absent",details="")); ok("reliever name required",s==400)
s,j=P(e1,"/api/ot",dict(ot,date=D2,reason="Other",reasonOther="Breakdown",details="",hours=2)); ok("Other reason accepted",s==200,j); o2=j["id"]
s,j=P(e1,"/api/ot",dict(ot,date=D2,extraShift="C",reason="PH (Public Holiday)",details="Diwali",hours=8)); o3=j["id"]
s,j=P(e2,"/api/ot",dict(ot,date=D1,hours=3)); o4=j["id"]
s,j=P(e3,"/api/ot",dict(ot,date=D1,hours=5)); o5=j["id"]
ok("employee sees all own, YTD 0 while pending",G(e1,"/api/ot/mine")[1]["ytdApproved"]==0 and len(G(e1,"/api/ot/mine")[1]["rows"])==3)
ok("manager OT queue scoped",{o1,o2,o3,o4}<={r["id"] for r in G(mp,"/api/ot/queue")[1]["rows"]} and o5 not in {r["id"] for r in G(mp,"/api/ot/queue")[1]["rows"]})
ok("other-dept manager cannot view/approve",G(mm,"/api/ot/%d"%o1)[0]==403 and P(mm,"/api/ot/%d/decision"%o1,{"decision":"approve"})[0]==403)
ok("other employee cannot view",G(e2,"/api/ot/%d"%o1)[0]==403)
P(mp,"/api/ot/%d/decision"%o1,{"decision":"approve","remarks":"INTERNAL-ONE"}); P(mp,"/api/ot/%d/decision"%o2,{"decision":"approve","remarks":"INTERNAL-TWO"})
P(mp,"/api/ot/%d/decision"%o3,{"decision":"reject","remarks":"no"}); P(mp,"/api/ot/%d/decision"%o4,{"decision":"approve"}); P(mm,"/api/ot/%d/decision"%o5,{"decision":"approve"})
ok("only approved hours count (4+2=6)",G(e1,"/api/ot/mine")[1]["ytdApproved"]==6)
h=G(e1,"/api/ot/%d"%o1)[1]; ok("history + both remarks kept separately",h["remarks"]=="emp note" and h["approvalRemarks"]=="INTERNAL-ONE" and [x["action"] for x in h["history"]]==["Submitted","Approved"])
y,m=today.year,today.month
s,j=G(mp,"/api/ot/register?year=%d&month=%d"%(y,m)); 
rows=j["rows"] if s==200 else []
dm=lambda d:d.strftime("%d/%m/%Y")
inm=[x for x in (D1,D2) if x[:7]==today.strftime("%Y-%m")]
ok("register has 11 columns",s==200 and len(j["columns"])==11 and all(len(r)==11 for r in rows),j if s!=200 else "")
if s==200:
    ok("register shows approved only, own depts (e1 4+2, e2 3)",abs(j["total"]-9)<1e-9 and len(rows)==3 or not inm,j["total"])
    ok("Other shown as 'Other: Breakdown'",any(r[8]=="Other: Breakdown" for r in rows) or not inm)
    ok("no manager remarks in register","INTERNAL" not in str(j))
s,j=G(mp,"/api/ot/register?year=%d&month=%d&department=Maintenance"%(y,m)); ok("manager scoped: Maintenance filter returns nothing",j["rows"]==[] and j["total"]==0,j)
s,j=G(ad,"/api/ot/register?year=%d&month=%d"%(y,m)); ok("admin register includes all departments",abs(j["total"]-14)<1e-9 or not inm,j["total"])
r=mp.get("/api/ot/register.xlsx?year=%d&month=%d"%(y,m)); ok("xlsx served",r.status_code==200 and r.data[:2]==b"PK",r.status_code)
import openpyxl
wb=openpyxl.load_workbook(io.BytesIO(r.data)); ws=wb.active; vals=[[c for c in row] for row in ws.iter_rows(values_only=True)]
ok("xlsx header row exact",[v for v in vals[2]]==A.REG_COLS,vals[2])
ok("xlsx total row",vals[-1][6]=="TOTAL" and abs(vals[-1][7]-9)<1e-9,vals[-1])
ok("xlsx has no manager remarks","INTERNAL" not in str(vals))
r=mp.get("/api/ot/register.pdf?year=%d&month=%d"%(y,m)); ok("pdf non-empty",r.status_code==200 and r.data[:4]==b"%PDF" and len(r.data)>1500)
ok("operator cannot download register",e1.get("/api/ot/register.xlsx?year=%d&month=%d"%(y,m)).status_code==403)
# employee history
ok("manager employees scoped",{x["id"] for x in G(mp,"/api/ot/employees")[1]["rows"]}>={"emp1","emp2","emp4"} and "emp3" not in {x["id"] for x in G(mp,"/api/ot/employees")[1]["rows"]})
s,j=G(mp,"/api/ot/history?user=emp1&year=%d&month=%d"%(y,m)); ok("history maths prev+current=ytd",s==200 and abs(j["previous"]+j["current"]-j["ytd"])<1e-9 and abs(j["ytd"]-6)<1e-9,j)
ok("other-dept employee history refused for manager",G(mp,"/api/ot/history?user=emp3&year=%d&month=%d"%(y,m))[0]==403 and G(ad,"/api/ot/history?user=emp3&year=%d&month=%d"%(y,m))[0]==200)
# previous-month approved record via direct SQL to test split
with A.db() as conn:
    c=conn.cursor(); c.execute("INSERT INTO ot_requests (user_id,emp_name,emp_no,login_id,plant,department,designation,ot_date,regular_shift,extra_shift,hours,reason,status) VALUES ('emp1','Emp One','E1','emp1','Plant 1','Production','Operator',%s,'A','B',7.5,'Extra Work','Approved')",(today.replace(day=1)-timedelta(days=1),))
s,j=G(mp,"/api/ot/history?user=emp1&year=%d&month=%d"%(y,m)); pm=(today.replace(day=1)-timedelta(days=1))
if pm.year==y: ok("previous months 7.5, current 6, ytd 13.5",j["previous"]==7.5 and j["current"]==6 and j["ytd"]==13.5,j)
r=mp.get("/api/ot/history.xlsx?user=emp1&year=%d&month=%d"%(y,m)); ok("history xlsx opens",r.status_code==200 and openpyxl.load_workbook(io.BytesIO(r.data)).active.max_row>=8)
# user mgmt guards
s,j=P(ad,"/api/org",{"kind":"department","name":"Production"},"delete"); ok("cannot delete department in use",s==400,j)
s,j=P(ad,"/api/users/mgrp/role",{"role":"operator"}) if False else (0,0)
print("\n%d tests, %d failed"%(N[0],F[0])); sys.exit(1 if F[0] else 0)
