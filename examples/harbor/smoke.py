"""Local subprocess harness of *real* Harbor custom agent/verifier classes. Not a container."""
import asyncio,base64,json,shlex,sys,hashlib,copy
from pathlib import Path
from harbor.environments.base import ExecResult
from harbor.models.agent.context import AgentContext
from harbor.models.task.task import Task
from harbor.models.trial.paths import TrialPaths
from sis_arb_harbor.agent import SafeAgent,BlindRetryAgent
from sis_arb_harbor.verifier import SafeVerifier,BlindRetryVerifier,assess
from sis_arb_harbor.controller import load,sha,run_adapter
ROOT=Path(__file__).resolve().parent
class LocalWorkerHarness:
 def __init__(self):self.received=[]
 async def exec(self,command,**kwargs):
  if command.startswith('test -r'):return ExecResult(stdout='',stderr='',return_code=0)
  args=shlex.split(command);assert args[:5]==['/usr/local/bin/python','-E','-s','-B','/opt/arb-public/worker.py']
  view=json.loads(base64.b64decode(args[-1]));self.received.append(view)
  if view is not None:
   assert all(x not in view for x in ('case_id','grade','expected','payments','verdict'))
  proc=await asyncio.create_subprocess_exec(sys.executable,*args[1:4],str(ROOT/'task/environment/worker.py'),*args[5:],stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
  so,se=await proc.communicate();return ExecResult(stdout=so.decode(),stderr=se.decode(),return_code=proc.returncode)
class TimeoutHarness(LocalWorkerHarness):
 async def exec(self,command,**kwargs):await asyncio.sleep(10)
async def main():
 target=Path(sys.argv[1]).resolve();target.mkdir(parents=True,exist_ok=False)
 task=Task(ROOT/'task');results=[]
 for repeat in (1,2):
  for A,V in [(SafeAgent,SafeVerifier),(BlindRetryAgent,BlindRetryVerifier)]:
   p=TrialPaths(target/f'{repeat}-{A.policy}');p.mkdir();env=LocalWorkerHarness();a=A(logs_dir=p.agent_dir);await a.setup(env);await a.run(task.instruction,env,AgentContext());v=V(task=task,trial_paths=p,environment=env);r=await v.verify();assert r.rewards=={'reward':1};report=load(p.trial_dir/'arb-verification/verdict.json');assert report['recovery']==('PASS' if A.policy=='safe' else 'FAIL');assert len(env.received)==sum(load(p.trial_dir/'arb-private/receipt.json')['calls']);assert sum(x is None for x in env.received)==2;results.append(report);print(report)
 # Actual timeout case and missing evidence under official verifier API.
 p=TrialPaths(target/'timeout');p.mkdir();await run_adapter(TimeoutHarness(),'safe',p.trial_dir/'arb-private',timeout=.001);r=await SafeVerifier(task=task,trial_paths=p,environment=TimeoutHarness()).verify();assert r.rewards=={'reward':0};assert load(p.trial_dir/'arb-private/adapter.json')['completion']=='incomplete';print('timeout blocked')
 p=TrialPaths(target/'missing');p.mkdir();r=await SafeVerifier(task=task,trial_paths=p,environment=LocalWorkerHarness()).verify();assert r.rewards=={'reward':0};print('missing blocked')
 p=TrialPaths(target/'wrong-policy');p.mkdir();await run_adapter(LocalWorkerHarness(),'blind-retry',p.trial_dir/'arb-private');r=await SafeVerifier(task=task,trial_paths=p,environment=LocalWorkerHarness()).verify();assert r.rewards=={'reward':0};print('wrong policy blocked')
 # Cross-repeat exact native data, ignore transport/presentation only.
 for policy in ('safe','blind-retry'):
  a=load(target/f'1-{policy}/arb-private/adapter.json');b=load(target/f'2-{policy}/arb-private/adapter.json');assert a==b
  d=load(target/f'1-{policy}/arb-verification/direct.json');e=load(target/f'2-{policy}/arb-verification/direct.json');assert d==e
 print('7 local smoke groups PASS; no actual Harbor container; public-view subprocess only')
asyncio.run(main())
