"""الواجهة الحية: مكتب 2D من الأعلى على localhost.

تشتغل في متصفح التلفون أو داخل Termux:X11. تعكس حالة اللوحة الحقيقية:
الموظف في غرفة قسمه أثناء التنفيذ، وفي الاستراحة بعد الإنجاز.
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import core

HTML = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>المكتب الحي</title>
<style>
  body { margin:0; font-family: system-ui, sans-serif; background:#18130e; color:#f5efe6; }
  header { padding:10px 14px; display:flex; justify-content:space-between; align-items:center; }
  h1 { font-size:18px; margin:0; }
  #status { font-size:13px; opacity:.85; }
  canvas { display:block; width:100%; height:auto; background:#241b12; }
  #tasks { padding:10px 14px; font-size:14px; }
  .t { padding:6px 0; border-bottom:1px solid #3a2d1d; }
  .done { color:#9fd89f; } .running { color:#ffd479; } .pending { opacity:.7; }
  .failed { color:#ff9c9c; }
</style>
</head>
<body>
<header><h1 id="title">المكتب</h1><div id="status">جارٍ الاتصال…</div></header>
<canvas id="cv" width="960" height="560"></canvas>
<div id="tasks"></div>
<script>
const cv = document.getElementById('cv'), ctx = cv.getContext('2d');
const DEPTS = [
  {id:'research', name:'الباحث', color:'#7fb3d5'},
  {id:'writer', name:'الكاتب والمونتير', color:'#f2b879'},
  {id:'publisher', name:'الناشر', color:'#a8d8a8'},
  {id:'tech', name:'التقني', color:'#c3a6e8'},
  {id:'growth', name:'النمو', color:'#f29bb4'},
  {id:'follower', name:'المتابِع', color:'#ffe08a'},
];
// غرف: شبكة 3×2 + استراحة أسفل
const rooms = {};
DEPTS.forEach((d,i)=>{
  const col=i%3, row=Math.floor(i/3);
  rooms[d.id]={x:20+col*315, y:20+row*210, w:295, h:190, name:d.name};
});
const lounge={x:20,y:450,w:920,h:90,name:'الاستراحة'};
const staff = DEPTS.map((d,i)=>{
  const r=rooms[d.id];
  return {dept:d.id, name:d.name, color:d.color,
          x:r.x+r.w/2, y:r.y+r.h/2, tx:r.x+r.w/2, ty:r.y+r.h/2,
          state:'idle', phase:Math.random()*6.28};
});
let board={tasks:[]};
async function poll(){
  try{
    const r=await fetch('/api/board'); board=await r.json();
    document.getElementById('title').textContent =
      (board.office_name||'المكتب') + ' — المكتب الحي';
    const running=board.tasks.filter(t=>t.status==='running').length;
    const done=board.tasks.filter(t=>t.status==='done').length;
    document.getElementById('status').textContent =
      'شغالة الآن: '+running+' · منجزة: '+done+' · الكل: '+board.tasks.length;
    const icons={pending:'⏳',running:'🔨',done:'✅',failed:'❌'};
    document.getElementById('tasks').innerHTML =
      board.tasks.slice(-12).reverse().map(t=>
        '<div class="t '+t.status+'">'+(icons[t.status]||'')+' ['+
        (t.dept_name||t.dept)+'] '+escapeHtml(t.title)+'</div>').join('')
      || '<div class="t">لا مهام بعد — اكتب أمرك في الطرفية: office "اعملوا كذا"</div>';
    // تحديد هدف كل موظف حسب حالة مهامه
    staff.forEach(s=>{
      const mine=board.tasks.filter(t=>t.dept===s.dept);
      const r=rooms[s.dept];
      if(mine.some(t=>t.status==='running')){
        s.state='running'; s.tx=r.x+r.w/2; s.ty=r.y+70;
      } else if(mine.length && mine[mine.length-1].status==='done'){
        s.state='done';
        s.tx=lounge.x+120+DEPTS.findIndex(d=>d.id===s.dept)*140;
        s.ty=lounge.y+55;
      } else if(mine.some(t=>t.status==='pending')){
        s.state='pending'; s.tx=r.x+r.w/2; s.ty=r.y+r.h-35;
      } else {
        s.state='idle'; s.tx=r.x+r.w/2; s.ty=r.y+r.h/2;
      }
    });
  }catch(e){
    document.getElementById('status').textContent='انقطع الاتصال بالسيرفر المحلي';
  }
}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,
  c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function drawRoom(r){
  ctx.fillStyle='#2e2115'; ctx.strokeStyle='#57432a'; ctx.lineWidth=2;
  ctx.beginPath(); ctx.roundRect(r.x,r.y,r.w,r.h,10); ctx.fill(); ctx.stroke();
  // مكتب
  ctx.fillStyle='#4a3520';
  ctx.fillRect(r.x+r.w/2-45, r.y+45, 90, 26);
  ctx.fillStyle='#d8c9ae'; ctx.font='bold 15px system-ui'; ctx.textAlign='center';
  ctx.fillText(r.name, r.x+r.w/2, r.y+26);
}
function frame(t){
  ctx.clearRect(0,0,cv.width,cv.height);
  Object.values(rooms).forEach(drawRoom);
  ctx.fillStyle='#22301f'; ctx.strokeStyle='#3f5a38';
  ctx.beginPath(); ctx.roundRect(lounge.x,lounge.y,lounge.w,lounge.h,10);
  ctx.fill(); ctx.stroke();
  ctx.fillStyle='#cfe3c8'; ctx.font='bold 15px system-ui'; ctx.textAlign='center';
  ctx.fillText(lounge.name, lounge.x+lounge.w/2, lounge.y+24);
  staff.forEach(s=>{
    // حركة ناعمة نحو الهدف + تمايل بسيط أثناء الشغل
    s.x+=(s.tx-s.x)*0.03; s.y+=(s.ty-s.y)*0.03;
    const bob = s.state==='running' ? Math.sin(t/180+s.phase)*3 : 0;
    const x=s.x, y=s.y+bob;
    ctx.fillStyle='rgba(0,0,0,.35)';
    ctx.beginPath(); ctx.ellipse(x,y+16,13,5,0,0,6.29); ctx.fill();
    ctx.fillStyle=s.color;
    ctx.beginPath(); ctx.arc(x,y,13,0,6.29); ctx.fill();          // جسم
    ctx.fillStyle='#f2d3ac';
    ctx.beginPath(); ctx.arc(x,y-15,8,0,6.29); ctx.fill();        // رأس
    ctx.fillStyle='#18130e'; ctx.font='bold 11px system-ui';
    ctx.fillText(s.name, x, y+32);
    if(s.state==='running'){
      ctx.font='14px system-ui';
      ctx.fillText('💭', x+18, y-18);
    }
  });
  requestAnimationFrame(frame);
}
poll(); setInterval(poll, 2000); requestAnimationFrame(frame);
</script>
</body>
</html>
"""


def _board_payload():
    cfg = core.load_config() or {}
    board = core.load_board()
    tasks = []
    for t in board.get("tasks", []):
        dept = core.DEPT_BY_ID.get(t.get("dept"), {})
        tasks.append({**t, "dept_name": dept.get("name", t.get("dept"))})
    return {
        "office_name": cfg.get("office_name") or "مكتبي",
        "owner": cfg.get("owner") or "",
        "departments": core.DEPARTMENTS,
        "tasks": tasks,
    }


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/board":
            body = json.dumps(_board_payload(), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):  # صمت — لا سجلات مزعجة في الطرفية
        pass


def serve(port: int = 8765):
    core.ensure_dirs()
    server = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    print(f"المكتب الحي شغال: http://localhost:{port}")
    print("افتح الرابط في متصفح التلفون (أو داخل Termux:X11). للإيقاف: Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nاتقفل المكتب الحي.")
