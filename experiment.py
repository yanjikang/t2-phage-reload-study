import json, os, pathlib, shutil, socket, sqlite3, subprocess, sys, time, urllib.request
MODEL="qwen2.5:3b"
def api(base, path, params=None, stream=False):
    req=urllib.request.Request(base+path, None if params is None else json.dumps(params).encode(), {"Content-Type":"application/json"})
    res=urllib.request.urlopen(req,timeout=180)
    if stream: return res
    with res: return json.load(res)
def loaded(base):
    return MODEL in [m["name"] for m in api(base,"/api/ps")["models"]]
def command(base, mode):
    api(base,"/api/generate",{"model":MODEL,"stream":False,"keep_alive":0 if mode=="unload" else "15m","options":{"num_thread":2,"num_gpu":0}})
    assert loaded(base)==(mode=="load"),mode
def connect(db):
    con=sqlite3.connect(db,timeout=30,isolation_level=None)
    con.execute("PRAGMA synchronous=FULL")
    con.execute("CREATE TABLE IF NOT EXISTS run (id INTEGER PRIMARY KEY CHECK(id=1), phase TEXT, confirms INTEGER, deadline REAL)")
    con.execute("CREATE TABLE IF NOT EXISTS journal (seq INTEGER PRIMARY KEY, event TEXT)")
    return con
def record(con,event):
    con.execute("INSERT INTO journal(event) VALUES (?)",(event,))
def worker(db,base,policy,phase,active):
    con=connect(db)
    # A single experiment controller owns this isolated model service. No automatic lease transfer.
    if phase=="confirm":
        row=con.execute("SELECT phase FROM run").fetchone()
        if row is None or row[0]=="busy_closed":
            con.execute("INSERT INTO run VALUES (1,'waiting',1,?) ON CONFLICT(id) DO UPDATE SET phase='waiting',confirms=confirms+1,deadline=excluded.deadline",(time.time()+300,))
        if active and policy=="baseline":
            con.execute("UPDATE run SET phase='busy_closed'")
            print("busy_closed",flush=True);return
        if active:
            print("waiting",flush=True);return
    row=con.execute("SELECT phase,deadline FROM run").fetchone()
    if not row or row[0] in ("busy_closed","done"): return
    if active: return
    if row[0]=="waiting":
        if time.time()>=row[1]: return
        con.execute("UPDATE run SET phase='unload_pending'")
        if phase=="before_unload": os._exit(71)
    if con.execute("SELECT phase FROM run").fetchone()[0]=="unload_pending":
        if loaded(base):
            record(con,"unload_sent");command(base,"unload")
        if phase=="after_unload": os._exit(72)
        con.execute("UPDATE run SET phase='load_pending'")
    if con.execute("SELECT phase FROM run").fetchone()[0]=="load_pending":
        if not loaded(base):
            record(con,"load_sent");command(base,"load")
        if phase=="after_load": os._exit(73)
        con.execute("UPDATE run SET phase='done'")
    print("done",flush=True)
def run():
    root=pathlib.Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
    repetitions=int(sys.argv[2]);port=int(os.getenv("T2_EXPERIMENT_PORT","51439"));base=f"http://127.0.0.1:{port}"
    with socket.socket() as s: s.bind(("127.0.0.1",port))
    env=os.environ|{"OLLAMA_HOST":f"127.0.0.1:{port}","OLLAMA_NUM_PARALLEL":"1","OLLAMA_MAX_LOADED_MODELS":"1","OLLAMA_NO_CLOUD":"1","OLLAMA_NOPRUNE":"1","OLLAMA_CONTEXT_LENGTH":"1024","OLLAMA_VULKAN":"0","CUDA_VISIBLE_DEVICES":"-1"}
    with (root/"ollama.log").open("wb") as log:
        binary=os.getenv("T2_OLLAMA_BIN") or shutil.which("ollama"); assert binary, "Set T2_OLLAMA_BIN or put ollama on PATH"
        server=subprocess.Popen([binary,"serve"],env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:
            for _ in range(100):
                if server.poll() is not None: raise RuntimeError("isolated Ollama exited")
                try: version=api(base,"/api/version");break
                except OSError:time.sleep(.15)
            else: raise RuntimeError("isolated Ollama unavailable")
            assert MODEL in [m["name"] for m in api(base,"/api/tags")["models"]]
            command(base,"load")
            print("WARM",version,api(base,"/api/ps")["models"][0]["digest"],flush=True)
            for i in range(repetitions):
                for policy,fault in ([("baseline","normal"),("candidate","normal"),("candidate","before_unload"),("candidate","after_unload"),("candidate","after_load")] if i%2==0 else [("candidate","after_load"),("candidate","after_unload"),("candidate","before_unload"),("candidate","normal"),("baseline","normal")]):
                    backend_log=root/"ollama.log"
                    def start_count():
                        return sum("loaded runners" in line and "count=1" in line for line in backend_log.read_text(encoding="utf8",errors="replace").splitlines())
                    before=start_count()
                    token_budget=80 if os.getenv("T2_EXPERIMENT_FIXED_LENGTH")=="1" else (48,80,112,80,48)[i%5]
                    label=f"{i:02}-{policy}-{fault}"; db=root/(label+".sqlite")
                    if db.exists(): raise FileExistsError(db)
                    con=connect(db)
                    def call_cmd(phase,busy=0,code=0):
                        proc=subprocess.run([sys.executable,__file__,"worker",str(db),base,policy,phase,str(busy)],capture_output=True,text=True,timeout=390)
                        assert proc.returncode==code,(phase,proc.returncode,proc.stderr,proc.stdout)
                    last=None;start=time.monotonic()
                    # Waiting for the first real token proves inference is in flight. Pause reading only
                    # briefly; the longer prompt budget and not-done stream status are separately checked.
                    with api(base,"/api/generate",{"model":MODEL,"prompt":"Write a very long numbered list of simple facts about mathematics, one per line, with at least 150 facts.","stream":True,"keep_alive":"15m","options":{"num_predict":token_budget,"temperature":0,"seed":31,"num_thread":2,"num_gpu":0}},True) as stream:
                        for line in stream:
                            data=json.loads(line)
                            if data.get("response") and not data.get("done"):
                                call_cmd("confirm",1)
                                assert loaded(base)
                                assert con.execute("SELECT COUNT(*) FROM journal").fetchone()[0]==0
                                break
                        else: raise AssertionError("no first token")
                        for line in stream: last=json.loads(line)
                    assert last and last.get("done") and last.get("eval_count",0)>=20,last
                    generation_seconds=round(time.monotonic()-start,3)
                    assert last.get("eval_count",0)==token_budget,(last.get("done_reason"),last.get("eval_count"),token_budget)
                    recovery_start=time.monotonic()
                    if policy=="baseline":
                        call_cmd("resume")
                        assert con.execute("SELECT phase FROM run").fetchone()[0]=="busy_closed"
                        call_cmd("confirm")
                    elif fault=="normal": call_cmd("resume")
                    else:
                        call_cmd(fault,code={"before_unload":71,"after_unload":72,"after_load":73}[fault])
                        assert loaded(base)==(fault!="after_unload")
                        call_cmd("resume")
                    call_cmd("resume");assert loaded(base)
                    assert con.execute("SELECT phase FROM run").fetchone()[0]=="done"
                    confirms=con.execute("SELECT confirms FROM run").fetchone()[0]
                    events=[x[0] for x in con.execute("SELECT event FROM journal ORDER BY seq")]
                    assert events==["unload_sent","load_sent"],events
                    assert confirms==(2 if policy=="baseline" else 1),confirms
                    probe=api(base,"/api/generate",{"model":MODEL,"prompt":"Say hello.","stream":False,"options":{"num_predict":6,"num_thread":2,"num_gpu":0}})
                    assert probe.get("response","").strip()
                    actual_starts=start_count()-before
                    assert actual_starts==1, ("unexpected physical model starts",actual_starts,label)
                    result=dict(token_budget=token_budget, generation_seconds=generation_seconds, recovery_seconds=round(time.monotonic()-recovery_start,3), finish_reason=last.get("done_reason"), physical_runner_starts=actual_starts,case=label,policy=policy,fault=fault,confirmations=confirms,interrupted=0,unload_commands=events.count("unload_sent"),load_commands=events.count("load_sent"),post_reload_tokens=probe.get("eval_count"),inflight_tokens=last["eval_count"],seconds=round(time.monotonic()-start,3))
                    con.close()
                    with (root/"results.jsonl").open("a",encoding="utf8") as out: print(json.dumps(result),file=out)
                    print(json.dumps(result),flush=True)
        finally:
            if server.poll() is None:
                try:
                    if loaded(base):command(base,"unload")
                finally:
                    server.terminate()
                    try:server.wait(timeout=20)
                    except subprocess.TimeoutExpired:server.kill();server.wait()
if __name__=="__main__":
    if sys.argv[1]=="worker": worker(*sys.argv[2:6], bool(int(sys.argv[6])))
    else: run()

