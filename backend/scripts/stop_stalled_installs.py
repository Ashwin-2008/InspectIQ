import psutil, time
victims=[]
for p in psutil.process_iter(["pid","name","cmdline"]):
    try:
        cl=" ".join(p.info["cmdline"] or [])
        if "-m pip" in cl and "src.training.train" not in cl:
            victims.append(p)
    except Exception:
        pass
print("stopping", [p.pid for p in victims])
for p in victims:
    try: p.terminate()
    except Exception as e: print("term", p.pid, e)
time.sleep(3)
for p in victims:
    try:
        if p.is_running(): p.kill()
    except Exception as e: print("kill", p.pid, e)
print("remaining", [p.pid for p in victims if p.is_running()])