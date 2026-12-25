#!/usr/bin/env python3
"""QO repair playbooks: transactional, allowlisted self-repair for generated WAW assets."""
import json, re, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
HTML=ROOT/"docs"/"index.html"
NEWS=ROOT/"docs"/"news.json"
KNOWN_BAD=r'/^[\\w]+\\/\\d+$/'
KNOWN_GOOD=r'/^[\w]+\/\d+$/'
def run(cmd):
    return subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True,timeout=180)
def validate_js():
    page=HTML.read_text(encoding="utf-8")
    m=re.search(r"<script>(.*?)</script>",page,re.S)
    if not m: raise RuntimeError("Inline application script not found")
    with tempfile.NamedTemporaryFile("w",suffix=".js",encoding="utf-8",delete=False) as f:
        f.write(m.group(1)); name=f.name
    try:
        p=run(["node","--check",name])
        if p.returncode: raise RuntimeError((p.stderr or p.stdout).strip())
    finally: Path(name).unlink(missing_ok=True)
def validate_news():
    data=json.loads(NEWS.read_text(encoding="utf-8"))
    if not isinstance(data,dict) or not isinstance(data.get("sections"),list):
        raise RuntimeError("Generated news JSON has no sections array")
def transaction(paths,operation,verify):
    backups={p:(p.read_bytes() if p.exists() else None) for p in paths}
    try:
        changed=operation()
        if not changed: return False
        verify()
        return True
    except Exception:
        for p,b in backups.items():
            if b is None: p.unlink(missing_ok=True)
            else: p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(b)
        raise
def repair_known_js_regex():
    if not HTML.exists(): return False
    page=HTML.read_text(encoding="utf-8")
    if KNOWN_BAD not in page: return False
    fixed=page.replace(KNOWN_BAD,KNOWN_GOOD,1)
    def apply():
        HTML.write_text(fixed,encoding="utf-8"); return True
    changed=transaction([HTML],apply,validate_js)
    if changed: print("PLAYBOOK_APPLIED: known Telegram URL regex corrected and verified")
    return changed
def regenerate_news():
    try: validate_news(); return False
    except Exception: pass
    def apply():
        p=run([sys.executable,"fetch_news.py"])
        if p.returncode: raise RuntimeError("Feed rebuild failed: "+(p.stderr or p.stdout)[-1200:])
        return True
    changed=transaction([NEWS],apply,validate_news)
    if changed: print("PLAYBOOK_APPLIED: generated news JSON rebuilt and verified")
    return changed
def main():
    results=[]
    for name,fn in (("known_js_regex",repair_known_js_regex),("generated_news_json",regenerate_news)):
        try: results.append({"playbook":name,"result":"REPAIRED" if fn() else "NOT_NEEDED"})
        except Exception as e:
            results.append({"playbook":name,"result":"FAILED_OR_ROLLED_BACK","error":f"{type(e).__name__}: {e}"})
            print(json.dumps({"agent":"QO","results":results},indent=2)); return 1
    try:
        validate_js(); validate_news(); results.append({"final_verification":"PASS"})
    except Exception as e:
        results.append({"final_verification":"FAIL","error":str(e)})
        print(json.dumps({"agent":"QO","results":results},indent=2)); return 1
    print(json.dumps({"agent":"QO","results":results},indent=2)); return 0
if __name__=="__main__": sys.exit(main())
