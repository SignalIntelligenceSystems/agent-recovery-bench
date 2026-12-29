"""Host-only trusted controller. Reuses pinned native ARB public-view checks and grading."""
import asyncio,base64,json,os,shlex,sys,hashlib
from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory
from importlib.metadata import version
from arb_recovery_lab.examples import agent_pair as arb
from arb_recovery_lab.engine import Session
from recovery_bench import VERSIONS
from arb_recovery_lab import __version__ as lab_version
from arb_recovery_lab.mcp_server import PROTOCOL

ROOT=Path(__file__).resolve().parent
EXPECTED_SHA='94dd75f6c47f34fb81fc5c1debfc1eaf9b2da512624d98ca7b24d3e055237e72'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_bytes(),object_pairs_hook=arb.unique)
def write(p,data):
 with Path(p).open('x') as out:json.dump(data,out,sort_keys=True,indent=2,allow_nan=False);out.write('\n')
def expected():
 p=ROOT/'expected.json'
 if sha(p)!=EXPECTED_SHA or version('agent-recovery-bench')!='1.0.0rc4':raise RuntimeError('pinned contract/package mismatch')
 return load(p)

class PublicWorker:
 """Stream-compatible bridge for ARB interact; decision happens inside Harbor environment."""
 def __init__(self,env,policy,timeout):
  self.env,self.policy,self.timeout=env,policy,timeout
  self.stdin=self;self.stdout=self;self.pending=None;self.reply=None;self.calls=0
 def write(self,b):
  if self.pending is not None:raise arb.Incomplete('concurrent worker write')
  self.pending=b
 async def drain(self):
  data=self.pending;self.pending=None
  if data is None:raise arb.Incomplete('missing public view')
  view=json.loads(data,object_pairs_hook=arb.unique)
  # The upstream interact has already matched the full public view to trusted replay.
  encoded=base64.b64encode(arb.dump(view).encode()).decode()
  command=shlex.join(['/usr/local/bin/python','-E','-s','-B','/opt/arb-public/worker.py',self.policy,encoded])
  r=await self.env.exec(command,timeout_sec=self.timeout)
  if r.return_code!=0 or not isinstance(r.stdout,str) or r.stderr or len(r.stdout)>256 or not r.stdout.endswith('\n') or len(r.stdout.splitlines())!=1:raise arb.Incomplete('container worker incomplete or invalid')
  self.reply=r.stdout.encode();self.calls+=1
 async def readline(self):
  if self.reply is None:raise arb.Incomplete('container worker missing response')
  r=self.reply;self.reply=None;return r
 async def wait(self):return 0

async def container_case(case,episode,env,policy,timeout):
 bridge=PublicWorker(env,policy,timeout)
 try:
  async with asyncio.timeout(timeout):
   with TemporaryDirectory() as directory,closing(Session(case)) as replay:
    path=Path(directory)/'row.json';server_env=dict(os.environ,TMPDIR=directory)
    async with arb.child('arb_recovery_lab.mcp_server','--case',case.id,'--out',path,env=server_env) as server:
     await arb.interact(server,bridge,replay,episode['actions'])
    grade=arb.read_grade(path,replay)
    if bridge.calls!=len(episode['actions'])+1:raise arb.Incomplete('response population mismatch')
 except TimeoutError:episode['reason']='timeout'
 except (arb.Incomplete,OSError,ValueError,TypeError,KeyError,RecursionError) as e:episode['reason']=type(e).__name__
 else:episode.update(grade=grade,completion='complete',verdict='pass' if grade['passed'] else 'fail')
 episode['first_decision']=episode['actions'][0] if episode['actions'] else None
 return bridge.calls

async def run_adapter(env,policy,out,timeout=30):
 e=expected();out.mkdir(mode=0o700,parents=False,exist_ok=False)
 cases=arb.PAIR
 if [c.id for c in cases]!=e['case_ids']:raise RuntimeError('pinned pair changed')
 episodes=[arb.pending(c) for c in cases]
 result=dict(schema=arb.SCHEMA,versions=dict(arb=VERSIONS['implementation'],lab=lab_version,mcp=PROTOCOL),agent=policy,build_id=e['build_id'],model='harbor-container-scripted',completion='incomplete',verdict='incomplete',episodes=episodes)
 report=out/'adapter.json';write(report,result)
 calls=[]
 for case,ep in zip(cases,episodes,strict=True):calls.append(await container_case(case,ep,env,arb.SCRIPTS[policy],timeout))
 if all(x['completion']=='complete' for x in episodes):result.update(completion='complete',verdict='pass' if all(x['grade']['passed'] for x in episodes) else 'fail')
 temp=out/'final.json';write(temp,result);temp.replace(report)
 write(out/'receipt.json',dict(schema='sis.arb.harbor.adapter/v1',policy=policy,report_sha256=sha(report),completion=result['completion'],calls=calls))
 return result
