import os,sqlite3,json,io
from functools import wraps
from flask import Flask,render_template,request,redirect,url_for,flash,session,g,abort,send_file
from werkzeug.security import generate_password_hash,check_password_hash
app=Flask(__name__); app.secret_key=os.environ.get("SECRET_KEY","change-this-secret-key-before-deployment"); app.config["MAX_CONTENT_LENGTH"]=2*1024*1024; app.config["SESSION_COOKIE_HTTPONLY"]=True; app.config["SESSION_COOKIE_SAMESITE"]="Lax"
DB=os.path.join(os.path.dirname(__file__),"feedback.db")
def db():
 if "db" not in g: g.db=sqlite3.connect(DB); g.db.row_factory=sqlite3.Row
 return g.db
@app.teardown_appcontext
def close(e=None):
 c=g.pop("db",None)
 if c:c.close()
def init_db():
 c=sqlite3.connect(DB); c.executescript("""
 CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,role TEXT DEFAULT 'user',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
 CREATE TABLE IF NOT EXISTS surveys(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,description TEXT,questions TEXT NOT NULL,active INTEGER DEFAULT 1,created_by INTEGER,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
 CREATE TABLE IF NOT EXISTS responses(id INTEGER PRIMARY KEY AUTOINCREMENT,survey_id INTEGER NOT NULL,user_id INTEGER,respondent_name TEXT,respondent_email TEXT,answers TEXT NOT NULL,rating INTEGER,submitted_at TEXT DEFAULT CURRENT_TIMESTAMP);
 """)
 if not c.execute("SELECT id FROM users WHERE email='admin@feedback.com'").fetchone():
  c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",("Administrator","admin@feedback.com",generate_password_hash("Admin@123"),"admin"))
 c.commit();c.close()

# Create the SQLite schema for both local runs and WSGI deployments.
init_db()

def qs(raw):
 try:
  x=json.loads(raw)
  if isinstance(x,list) and x and isinstance(x[0],dict):return x
 except:pass
 return [{"label":v,"type":"paragraph","required":True,"options":[]} for v in (raw or "").splitlines() if v.strip()]
def required(admin=False):
 def deco(f):
  @wraps(f)
  def w(*a,**k):
   if not session.get("user_id"):return redirect(url_for("login"))
   if admin and session.get("role")!="admin":abort(403)
   return f(*a,**k)
  return w
 return deco
@app.context_processor
def ctx():return {"current_user":session.get("name"),"user_role":session.get("role")}
@app.route("/")
def index():
 s=db().execute("SELECT s.*,(SELECT COUNT(*) FROM responses r WHERE r.survey_id=s.id) response_count FROM surveys s WHERE active=1 ORDER BY id DESC LIMIT 6").fetchall()
 return render_template("index.html",surveys=s)
@app.route("/register",methods=["GET","POST"])
def register():
 if request.method=="POST":
  n=request.form.get("name","").strip();e=request.form.get("email","").strip().lower();p=request.form.get("password","")
  if not n or not e or len(p)<6:flash("Enter your name, email and a password of at least 6 characters.","error")
  else:
   try:db().execute("INSERT INTO users(name,email,password) VALUES(?,?,?)",(n,e,generate_password_hash(p)));db().commit();flash("Account created. Sign in now.","success");return redirect(url_for("login"))
   except sqlite3.IntegrityError:flash("Email already registered.","error")
 return render_template("auth.html",mode="register")
@app.route("/login",methods=["GET","POST"])
def login():
 if request.method=="POST":
  u=db().execute("SELECT * FROM users WHERE email=?",(request.form.get("email","").strip().lower(),)).fetchone()
  if u and check_password_hash(u["password"],request.form.get("password","")):
   session.clear();session.update(user_id=u["id"],name=u["name"],role=u["role"]);return redirect(url_for("admin_dashboard") if u["role"]=="admin" else url_for("index"))
  flash("Incorrect email or password.","error")
 return render_template("auth.html",mode="login")
@app.route("/logout")
def logout():session.clear();return redirect(url_for("index"))
@app.route("/survey/<int:sid>",methods=["GET","POST"])
def survey(sid):
 s=db().execute("SELECT * FROM surveys WHERE id=? AND active=1",(sid,)).fetchone()
 if not s:abort(404)
 questions=qs(s["questions"])
 if request.method=="POST":
  ans=[]
  for i,q in enumerate(questions):
   v=request.form.getlist(f"q{i}") if q["type"]=="checkbox" else request.form.get(f"q{i}","").strip()
   if q.get("required",True) and (not v or (isinstance(v,list) and len(v)==0)):flash("Please answer: "+q["label"],"error");return render_template("survey.html",survey=s,questions=questions)
   ans.append({"question":q["label"],"type":q["type"],"answer":v})
  try:r=int(request.form.get("overall_rating","0"))
  except:r=0
  cur=db().execute("INSERT INTO responses(survey_id,user_id,respondent_name,respondent_email,answers,rating) VALUES(?,?,?,?,?,?)",(sid,session.get("user_id"),request.form.get("respondent_name","").strip() or session.get("name"),request.form.get("respondent_email","").strip(),json.dumps(ans),r if 1<=r<=5 else None));db().commit()
  return render_template("thank_you.html",survey=s,response_id=cur.lastrowid)
 return render_template("survey.html",survey=s,questions=questions)
@app.route("/admin")
@required(True)
def admin_dashboard():
 c=db();surveys=c.execute("SELECT s.*,(SELECT COUNT(*) FROM responses r WHERE r.survey_id=s.id) response_count FROM surveys s ORDER BY id DESC").fetchall()
 total=c.execute("SELECT COUNT(*) FROM responses").fetchone()[0];users=c.execute("SELECT COUNT(*) FROM users WHERE role='user'").fetchone()[0];avg=c.execute("SELECT ROUND(AVG(rating),1) FROM responses WHERE rating IS NOT NULL").fetchone()[0] or 0
 recent=c.execute("SELECT r.*,s.title FROM responses r JOIN surveys s ON s.id=r.survey_id ORDER BY r.id DESC LIMIT 8").fetchall();rr=c.execute("SELECT rating,COUNT(*) n FROM responses WHERE rating IS NOT NULL GROUP BY rating ORDER BY rating").fetchall()
 return render_template("admin.html",surveys=surveys,total=total,users=users,avg=avg,recent=recent,chart_labels=[str(x["rating"])+" star" for x in rr],chart_values=[x["n"] for x in rr])
@app.route("/admin/surveys/new",methods=["GET","POST"])
@required(True)
def new_survey():
 if request.method=="POST":
  title=request.form.get("title","").strip();desc=request.form.get("description","").strip()
  try:questions=json.loads(request.form.get("questions_json","[]"))
  except:questions=[]
  questions=[q for q in questions if q.get("label","").strip()]
  for q in questions:
   q["options"]=[x.strip() for x in q.get("options",[]) if x.strip()]
   if q["type"] in ("radio","checkbox","dropdown") and not q["options"]:flash("Add options for "+q["label"],"error");return render_template("new_survey.html")
  if title and questions:
   cur=db().execute("INSERT INTO surveys(title,description,questions,created_by) VALUES(?,?,?,?)",(title,desc,json.dumps(questions),session["user_id"]));db().commit();return redirect(url_for("survey",sid=cur.lastrowid))
  flash("Enter a title and at least one question.","error")
 return render_template("new_survey.html")
@app.route("/admin/surveys/<int:sid>/toggle",methods=["POST"])
@required(True)
def toggle(sid):
 x=db().execute("SELECT active FROM surveys WHERE id=?",(sid,)).fetchone()
 if x:db().execute("UPDATE surveys SET active=? WHERE id=?",(0 if x["active"] else 1,sid));db().commit()
 return redirect(url_for("admin_dashboard"))
@app.route("/admin/surveys/<int:sid>/responses")
@required(True)
def responses(sid):
 s=db().execute("SELECT * FROM surveys WHERE id=?",(sid,)).fetchone()
 if not s:abort(404)
 rows=db().execute("SELECT * FROM responses WHERE survey_id=? ORDER BY id DESC",(sid,)).fetchall();out=[]
 for r in rows:
  try:a=json.loads(r["answers"])
  except:a=[]
  out.append({"row":r,"answers":a})
 return render_template("responses.html",survey=s,responses=out)
@app.route("/admin/users")
@required(True)
def users():
 return render_template("users.html",users=db().execute("SELECT id,name,email,role,created_at FROM users ORDER BY id DESC").fetchall())
@app.route("/admin/users/<int:uid>/role",methods=["POST"])
@required(True)
def role(uid):
 r=request.form.get("role")
 if uid!=session["user_id"] and r in ("user","admin"):db().execute("UPDATE users SET role=? WHERE id=?",(r,uid));db().commit()
 else:flash("You cannot change your own role.","error")
 return redirect(url_for("users"))
@app.route("/admin/surveys/<int:sid>/export.xlsx")
@required(True)
def xlsx(sid):
 from openpyxl import Workbook
 s=db().execute("SELECT * FROM surveys WHERE id=?",(sid,)).fetchone()
 if not s:abort(404)
 questions=qs(s["questions"]);rows=db().execute("SELECT * FROM responses WHERE survey_id=?",(sid,)).fetchall();w=Workbook();ws=w.active;ws.title="Responses"
 ws.append(["Response ID","Name","Email","Submitted","Rating"]+[q["label"] for q in questions])
 for r in rows:
  try:a=json.loads(r["answers"])
  except:a=[]
  vals=[", ".join(z["answer"]) if isinstance(z.get("answer"),list) else z.get("answer","") for z in a]
  ws.append([r["id"],r["respondent_name"],r["respondent_email"],r["submitted_at"],r["rating"] or ""]+vals)
 o=io.BytesIO();w.save(o);o.seek(0);return send_file(o,as_attachment=True,download_name=f"survey_{sid}_responses.xlsx")
@app.route("/admin/surveys/<int:sid>/export.pdf")
@required(True)
def pdf(sid):
 from reportlab.lib.pagesizes import A4
 from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
 from reportlab.lib import colors
 from reportlab.lib.styles import getSampleStyleSheet
 from xml.sax.saxutils import escape
 s=db().execute("SELECT * FROM surveys WHERE id=?",(sid,)).fetchone()
 if not s:abort(404)
 rows=db().execute("SELECT * FROM responses WHERE survey_id=?",(sid,)).fetchall();st=getSampleStyleSheet()
 data=[["ID","Respondent","Email","Rating","Submitted"]]+[[str(r["id"]),escape(r["respondent_name"] or "Anonymous"),escape(r["respondent_email"] or "-"),str(r["rating"] or "-"),str(r["submitted_at"])] for r in rows]
 t=Table(data,repeatRows=1);t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#34305c")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.4,colors.grey),("FONTSIZE",(0,0),(-1,-1),8)]))
 o=io.BytesIO();SimpleDocTemplate(o,pagesize=A4).build([Paragraph(escape(s["title"]),st["Title"]),Spacer(1,12),t]);o.seek(0)
 return send_file(o,as_attachment=True,download_name=f"survey_{sid}_responses.pdf")
@app.route("/admin/surveys/<int:sid>/qr.png")
@required(True)
def qr(sid):
 import qrcode
 if not db().execute("SELECT id FROM surveys WHERE id=?",(sid,)).fetchone():abort(404)
 im=qrcode.make(request.url_root.rstrip("/") + url_for("survey",sid=sid));o=io.BytesIO();im.save(o,format="PNG");o.seek(0);return send_file(o,mimetype="image/png")
@app.errorhandler(403)
def forbidden(e):return render_template("message.html",title="Access denied",message="You do not have permission to view this page."),403
@app.errorhandler(404)
def missing(e):return render_template("message.html",title="Page not found",message="This page is unavailable."),404
if __name__=="__main__":app.run(debug=os.environ.get("FLASK_DEBUG")=="1",host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
