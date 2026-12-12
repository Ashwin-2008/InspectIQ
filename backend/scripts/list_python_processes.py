import psutil
for p in psutil.process_iter(["pid","name","cmdline","cpu_percent"]):
    try:
        cl=" ".join(p.info["cmdline"] or [])
        if p.info["name"] and "python" in p.info["name"].lower():
            print(p.info["pid"], round(p.info["cpu_percent"],1), cl[:240])
    except Exception:
        pass