# SECTION: HR communications
# VERSION: 1.0
# OWNS: Company/cross-company announcements, acknowledgements and in-app notifications.
from datetime import date
from flask import jsonify, request
from core import app, ApiError, audit, db, now_ist, require

NEEDS_FROM = {}

def notify_user(cur,uid,kind,title,body="",ref_type="",ref_id=None):
    if not uid:return
    cur.execute("INSERT INTO hr_notifications(user_id,kind,title,body,ref_type,ref_id) VALUES (%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT(user_id,kind,ref_type,ref_id) DO NOTHING",
                (uid,kind,title,body,ref_type,ref_id))

def _hr():return require({"admin","hr"})
def _text(v,label,n=5000):
    s=str(v or "").strip()
    if not s or len(s)>n:raise ApiError("%s is required (max %d characters)."%(label,n))
    return s

def _audience(cur,u,announcement):
    if u["role"] in ("admin","hr"):return True
    cur.execute("SELECT company_id,department,plant FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(u["id"],))
    emp=cur.fetchone()
    if not emp:return False
    if announcement["company_id"] is not None and announcement["company_id"]!=emp["company_id"]:return False
    if announcement["department"] and announcement["department"]!=emp["department"]:return False
    if announcement["plant"] and announcement["plant"]!=emp["plant"]:return False
    return True

@app.route("/api/hr/announcements",methods=["GET"])
def hr_announcements_get():
    u=require()
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT company_id,department,plant FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(u["id"],))
        emp=cur.fetchone()
        if u["role"] not in ("admin","hr") and not emp:raise ApiError("Employee profile not found.",403)
        if u["role"] in ("admin","hr"):
            rows=cur.execute("SELECT a.*,EXISTS(SELECT 1 FROM hr_announcement_acknowledgements x WHERE x.announcement_id=a.id AND x.user_id=%s) AS acknowledged "
                             "FROM hr_announcements a WHERE a.active AND (a.expires_on IS NULL OR a.expires_on>=%s) ORDER BY a.published_at DESC LIMIT 200",
                             (u["id"],now_ist().date())).fetchall()
        else:
            rows=cur.execute("SELECT a.*,EXISTS(SELECT 1 FROM hr_announcement_acknowledgements x WHERE x.announcement_id=a.id AND x.user_id=%s) AS acknowledged "
                             "FROM hr_announcements a WHERE a.active AND (a.expires_on IS NULL OR a.expires_on>=%s) "
                             "AND (a.company_id IS NULL OR a.company_id=%s) AND (a.department='' OR a.department=%s) AND (a.plant='' OR a.plant=%s) "
                             "ORDER BY a.published_at DESC LIMIT 200",
                             (u["id"],date.today(),emp["company_id"],emp["department"],emp["plant"])).fetchall()
    return jsonify({"announcements":[{"id":r["id"],"companyId":r["company_id"],"title":r["title"],"body":r["body"],
        "department":r["department"],"plant":r["plant"],"ackRequired":r["acknowledgement_required"],
        "acknowledged":r["acknowledged"],"publishedBy":r["published_by"],"publishedAt":r["published_at"].isoformat(),
        "expiresOn":r["expires_on"].isoformat() if r["expires_on"] else None} for r in rows]})

@app.route("/api/hr/announcements",methods=["POST"])
def hr_announcement_add():
    u=_hr();b=request.get_json(silent=True) or {}
    title=_text(b.get("title"),"Announcement title",180);body=_text(b.get("body"),"Announcement body",10000)
    dept=str(b.get("department") or "").strip();plant=str(b.get("plant") or "").strip()
    cid=b.get("companyId")
    if cid in ("",None):cid=None
    else:
        try:cid=int(cid)
        except (TypeError,ValueError):raise ApiError("Invalid company.")
    expires=None
    if b.get("expiresOn"):
        try:expires=date.fromisoformat(str(b["expiresOn"]))
        except ValueError:raise ApiError("Expiry date must be YYYY-MM-DD.")
        if expires<date.today():raise ApiError("Expiry date cannot be in the past.")
    with db() as conn:
        cur=conn.cursor()
        if cid is not None:
            cur.execute("SELECT 1 FROM hr_companies WHERE id=%s AND active",(cid,))
            if not cur.fetchone():raise ApiError("Company not found or inactive.")
        cur.execute("INSERT INTO hr_announcements(company_id,title,body,department,plant,acknowledgement_required,published_by,expires_on) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                    (cid,title,body,dept,plant,bool(b.get("ackRequired")),u["id"],expires))
        aid=cur.fetchone()["id"]
        q="SELECT e.user_id FROM hr_employees e JOIN app_users a ON a.id=e.user_id AND a.active WHERE e.employment_status='Active'"
        params=[]
        if cid is not None:q+=" AND e.company_id=%s";params.append(cid)
        if dept:q+=" AND e.department=%s";params.append(dept)
        if plant:q+=" AND e.plant=%s";params.append(plant)
        cur.execute(q,params)
        recipients=[r["user_id"] for r in cur.fetchall()]
        for uid in recipients:notify_user(cur,uid,"announcement",title,body[:1000],"announcement",aid)
        audit(cur,"HR ANNOUNCEMENT PUBLISHED","%s / %s recipients"%(title,len(recipients)))
    return jsonify({"ok":True,"id":aid,"recipients":len(recipients)}),201

@app.route("/api/hr/announcements/<int:announcement_id>/ack",methods=["POST"])
def hr_announcement_ack(announcement_id):
    u=require()
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT * FROM hr_announcements WHERE id=%s AND active",(announcement_id,));a=cur.fetchone()
        if not a:raise ApiError("Announcement not found.",404)
        if not _audience(cur,u,a):raise ApiError("Announcement is not addressed to your employee profile.",403)
        cur.execute("SELECT 1 FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(u["id"],))
        if not cur.fetchone():raise ApiError("Only an active employee can acknowledge an announcement.",403)
        cur.execute("INSERT INTO hr_announcement_acknowledgements(announcement_id,user_id) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                    (announcement_id,u["id"]))
        audit(cur,"HR ANNOUNCEMENT ACKNOWLEDGED","%s / announcement #%s"%(u["id"],announcement_id))
    return jsonify({"ok":True})

@app.route("/api/hr/policies/<int:policy_id>/ack",methods=["POST"])
def hr_policy_ack(policy_id):
    u=require()
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT p.id,p.company_id,p.acknowledgement_required FROM hr_company_policies p WHERE p.id=%s AND p.active",(policy_id,))
        p=cur.fetchone()
        if not p:raise ApiError("Policy not found.",404)
        cur.execute("SELECT company_id FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(u["id"],))
        emp=cur.fetchone()
        if not emp or emp["company_id"]!=p["company_id"]:raise ApiError("Policy is not assigned to your company.",403)
        if not p["acknowledgement_required"]:raise ApiError("This policy does not require acknowledgement.")
        cur.execute("INSERT INTO hr_policy_acknowledgements(policy_id,user_id) VALUES (%s,%s) ON CONFLICT DO NOTHING",(policy_id,u["id"]))
        audit(cur,"HR POLICY ACKNOWLEDGED","%s / policy #%s"%(u["id"],policy_id))
    return jsonify({"ok":True})

@app.route("/api/hr/notifications",methods=["GET"])
def hr_notifications_get():
    u=require()
    with db() as conn:
        cur=conn.cursor()
        # Birthday and work-anniversary reminders are generated once per employee per calendar day when they open notifications.
        day=now_ist().date();key=int(day.strftime("%Y%m%d"))
        cur.execute("INSERT INTO hr_notifications(user_id,kind,title,body,ref_type,ref_id) "
                    "SELECT e.user_id,'birthday','Happy birthday','Wishing you a happy birthday.','birthday',%s "
                    "FROM hr_employees e JOIN app_users a ON a.id=e.user_id AND a.active "
                    "WHERE e.employment_status='Active' AND e.date_of_birth IS NOT NULL "
                    "AND extract(month FROM e.date_of_birth)=extract(month FROM %s::date) "
                    "AND extract(day FROM e.date_of_birth)=extract(day FROM %s::date) "
                    "ON CONFLICT(user_id,kind,ref_type,ref_id) DO NOTHING",(key,day,day))
        cur.execute("INSERT INTO hr_notifications(user_id,kind,title,body,ref_type,ref_id) "
                    "SELECT e.user_id,'work_anniversary','Work anniversary','Thank you for being part of the team.','work_anniversary',%s "
                    "FROM hr_employees e JOIN app_users a ON a.id=e.user_id AND a.active "
                    "WHERE e.employment_status='Active' AND extract(month FROM e.joining_date)=extract(month FROM %s::date) "
                    "AND extract(day FROM e.joining_date)=extract(day FROM %s::date) AND extract(year FROM %s::date)>extract(year FROM e.joining_date) "
                    "ON CONFLICT(user_id,kind,ref_type,ref_id) DO NOTHING",(key,day,day,day))
        rows=cur.execute("SELECT id,kind,title,body,ref_type,ref_id,created_at,read_at FROM hr_notifications WHERE user_id=%s ORDER BY created_at DESC LIMIT 100",(u["id"],)).fetchall()
    return jsonify({"notifications":[{"id":r["id"],"kind":r["kind"],"title":r["title"],"body":r["body"],
        "refType":r["ref_type"],"refId":r["ref_id"],"createdAt":r["created_at"].isoformat(),
        "read":r["read_at"] is not None} for r in rows]})

@app.route("/api/hr/notifications/<int:notification_id>/read",methods=["POST"])
def hr_notification_read(notification_id):
    u=require()
    with db() as conn:
        cur=conn.cursor()
        cur.execute("UPDATE hr_notifications SET read_at=now() WHERE id=%s AND user_id=%s",(notification_id,u["id"]))
        if not cur.rowcount:raise ApiError("Notification not found.",404)
    return jsonify({"ok":True})

@app.route("/api/hr/notifications/read-all",methods=["POST"])
def hr_notifications_read_all():
    u=require()
    with db() as conn:conn.execute("UPDATE hr_notifications SET read_at=now() WHERE user_id=%s AND read_at IS NULL",(u["id"],))
    return jsonify({"ok":True})
