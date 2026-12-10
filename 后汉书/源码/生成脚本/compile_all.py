# -*- coding: utf-8 -*-
r"""《后汉书》130 篇单篇全量编译：严格串行、ASCII jobname、每篇两遍。
复用《汉书》compile_all.py 的零删除方案（中间产物隔离到 compile_logs）。"""
import io, os, json, shutil, subprocess, datetime

ROOT = r"C:\Users\Administrator\Desktop\LaTex\后汉书"
OUT = os.path.join(ROOT, "后汉书定稿")
BUILD = os.path.join(ROOT, "_build")
LOGS = os.path.join(BUILD, "compile_logs")
os.makedirs(LOGS, exist_ok=True)

SJ = r"C:\Users\Administrator\Desktop\LaTex\史记\史记定稿"
for f in ("zhvt-classic.cls", "yshs.png"):
    for d in (OUT, LOGS):
        dst = os.path.join(d, f)
        if not os.path.exists(dst):
            shutil.copy2(os.path.join(SJ, f), dst)

meta = json.load(io.open(os.path.join(BUILD, "houhanshu_meta.json"), encoding="utf-8"))
begin = datetime.datetime.now()
ok = skip = fail = 0
for m in meta:
    job = "hh%03d" % m["no"]
    pdf = os.path.join(OUT, m["file"] + "_竖排_印章.pdf")
    if os.path.exists(pdf) and os.path.getsize(pdf) > 8000:
        skip += 1
        continue
    tex = m["file"] + ".tex"
    rc_all = 0
    for rnd in (1, 2):
        r = subprocess.run(
            ["xelatex", "-jobname=" + job, "-output-directory=" + LOGS,
             "-interaction=nonstopmode", "-halt-on-error", tex],
            cwd=OUT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = r.stdout.decode("utf-8", errors="replace")
        if r.returncode != 0 or "Output written" not in log:
            io.open(os.path.join(LOGS, job + "_stdout.log"), "w",
                    encoding="utf-8").write(log)
            rc_all = 1
            break
    tmp = os.path.join(LOGS, job + ".pdf")
    if rc_all or not os.path.exists(tmp):
        print("[FAIL] %3d %s" % (m["no"], m["file"]), flush=True)
        fail += 1
        continue
    shutil.copy2(tmp, pdf)
    ok += 1
    if ok % 10 == 0:
        print("[%s] %3d/130 完成  %s" % (datetime.datetime.now().strftime("%H:%M:%S"),
                                          ok + skip, m["file"]), flush=True)
print("DONE 成功 %d / 跳过 %d / 失败 %d，耗时 %s" %
      (ok, skip, fail, datetime.datetime.now() - begin), flush=True)
