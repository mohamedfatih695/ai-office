"""النواة: المسارات، الإعداد، لوحة المهام، النسخ الاحتياطية، السجل.

كل شيء محلي في ~/.ai-office/ (أو $AI_OFFICE_HOME للاختبار).
المفتاح لا يُكتب في أي سجل ولا يظهر في أي مخرجات.
"""
import hashlib
import json
import os
import shutil
import time
from pathlib import Path

DEPARTMENTS = [
    {"id": "research", "name": "الباحث", "role": "بحث وجمع معلومات وتحليل وتلخيص"},
    {"id": "writer", "name": "الكاتب والمونتير", "role": "كتابة المحتوى والنصوص والخطط التحريرية"},
    {"id": "publisher", "name": "الناشر", "role": "تجهيز المنشورات وجداول النشر ونصوص الإعلان"},
    {"id": "tech", "name": "التقني", "role": "البرمجة والملفات والأدوات والحلول التقنية"},
    {"id": "growth", "name": "النمو", "role": "التسويق وجلب العملاء وأفكار الانتشار"},
    {"id": "follower", "name": "المتابِع", "role": "متابعة المهام وكتابة التقارير والخلاصات"},
]
DEPT_BY_ID = {d["id"]: d for d in DEPARTMENTS}
DEPT_BY_NAME = {d["name"]: d for d in DEPARTMENTS}


def home() -> Path:
    return Path(os.environ.get("AI_OFFICE_HOME", "~/.ai-office")).expanduser()


def config_path() -> Path:
    return home() / "config.json"


def board_path() -> Path:
    return home() / "board.json"


def workspace() -> Path:
    return home() / "workspace"


def snapshots_dir() -> Path:
    return home() / "snapshots"


def log_path() -> Path:
    return home() / "office.log"


def ensure_dirs() -> None:
    for p in (home(), workspace(), snapshots_dir()):
        p.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(home(), 0o700)
    except OSError:
        pass


def load_config():
    p = config_path()
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def save_config(cfg: dict) -> None:
    ensure_dirs()
    p = config_path()
    p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(p, 0o600)


def load_board() -> dict:
    p = board_path()
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            pass
    return {"tasks": [], "orders": []}


def save_board(board: dict) -> None:
    ensure_dirs()
    board_path().write_text(
        json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def log(msg: str) -> None:
    ensure_dirs()
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with log_path().open("a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {msg}\n")


def _hash_tree(root: Path) -> dict:
    out = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = str(p.relative_to(root))
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    return out


def snapshot(label: str = "") -> str:
    """نسخة احتياطية لمساحة العمل قبل التنفيذ. ترجع معرّف النسخة."""
    ensure_dirs()
    snap_id = time.strftime("%Y%m%d-%H%M%S")
    dest = snapshots_dir() / snap_id
    n = 1
    while dest.exists():
        n += 1
        dest = snapshots_dir() / f"{snap_id}-{n}"
    shutil.copytree(workspace(), dest / "workspace")
    meta = {"id": dest.name, "label": label, "created": time.time(),
            "files": _hash_tree(workspace())}
    (dest / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"snapshot {dest.name} ({label})")
    return dest.name


def list_snapshots():
    if not snapshots_dir().exists():
        return []
    return sorted((p.name for p in snapshots_dir().iterdir() if p.is_dir()))


def rollback(snap_id: str = None) -> str:
    """استرجاع مساحة العمل من نسخة احتياطية (الأحدث افتراضيًا)."""
    snaps = list_snapshots()
    if not snaps:
        raise RuntimeError("لا توجد نسخ احتياطية بعد.")
    snap_id = snap_id or snaps[-1]
    src = snapshots_dir() / snap_id / "workspace"
    if not src.exists():
        raise RuntimeError(f"النسخة {snap_id} غير موجودة.")
    # نسخة أمان من الحالة الحالية قبل الاسترجاع نفسه
    safety = snapshot(f"قبل استرجاع {snap_id}")
    ws = workspace()
    shutil.rmtree(ws)
    shutil.copytree(src, ws)
    log(f"rollback إلى {snap_id} (نسخة أمان: {safety})")
    return snap_id


def diff_since(snap_id: str):
    """قائمة الملفات المتغيرة مقارنة بنسخة احتياطية."""
    meta_file = snapshots_dir() / snap_id / "meta.json"
    before = {}
    if meta_file.exists():
        before = json.loads(meta_file.read_text(encoding="utf-8")).get("files", {})
    after = _hash_tree(workspace())
    changed = []
    for rel, h in after.items():
        if rel not in before:
            changed.append(("جديد", rel))
        elif before[rel] != h:
            changed.append(("معدّل", rel))
    for rel in before:
        if rel not in after:
            changed.append(("محذوف", rel))
    return changed


def safe_workspace_path(rel: str) -> Path:
    """مسار داخل مساحة العمل فقط — يرفض الهروب منها."""
    ws = workspace().resolve()
    target = (ws / rel).resolve()
    if ws != target and ws not in target.parents:
        raise ValueError(f"مسار خارج مساحة العمل مرفوض: {rel}")
    return target
