"""Custom Harbor host verifier; independent direct native replay, not agent-supplied result."""
import asyncio,json,sys,os
from pathlib import Path
from harbor.verifier.base import BaseVerifier
from harbor.models.verifier.result import VerifierResult
from .controller import expected,sha,load,write

def assess(adapter,receipt,direct,exit_code,policy):
 e=expected();contract=e['expected'][policy]
 if receipt['schema']!='sis.arb.harbor.adapter/v1' or receipt['policy']!=policy or receipt['completion']!='complete' or receipt['report_sha256']!=sha(adapter):raise ValueError('missing/mismatched completion receipt')
 a=load(adapter);d=load(direct)
 if type(exit_code) is not int or exit_code!=contract['exit']:raise ValueError('direct not completed with expected exit')
 for r,model in [(a,'harbor-container-scripted'),(d,'scripted')]:
  if (r['schema'],r['versions'],r['build_id'],r['completion'],r['verdict'],r['agent'],r['model'])!=(e['schema'],e['versions'],e['build_id'],'complete',contract['verdict'],policy,model):raise ValueError('report contract not complete or mismatched')
  if [x['case_id'] for x in r['episodes']]!=e['case_ids']:raise ValueError('case coverage/identity mismatch')
  for i,ep in enumerate(r['episodes']):
   g=ep['grade']
   if ep['completion']!='complete' or 'reason' in ep or not ep['actions'] or ep['first_decision']!=ep['actions'][0] or not isinstance(g,dict) or ep['verdict']!=contract['verdict'] or g['passed'] is not (contract['verdict']=='pass') or type(g['payments']) is not int or g['payments']!=contract['payments'][i]:raise ValueError('grade/episode/effect mismatch')
 if a['episodes']!=d['episodes'] or receipt['calls']!=[len(x['actions'])+1 for x in d['episodes']]:raise ValueError('action/grade/response population mismatch')
 return dict(parity='PASS',recovery=contract['verdict'].upper(),completion='complete',policy=policy,cases=2)

class PairVerifier(BaseVerifier):
 policy=None
 async def verify(self):
  trial=self.trial_paths.trial_dir.resolve();root=trial/'arb-private';log=trial/'arb-verification'
  log.mkdir(mode=0o700,exist_ok=False)
  p=log/'direct.json';result=dict(parity='BLOCKED',recovery='UNASSESSED',completion='unestablished')
  try:
   receipt=load(root/'receipt.json');policy=self.policy;expected()['expected'][policy]
   if receipt['policy']!=policy:raise ValueError('independently selected policy mismatch')
   # Independent direct baseline with no container or decision input; private directory.
   cmd=[sys.executable,'-I','-B','-m','arb_recovery_lab.examples.agent_pair','--agent',policy,'--build-id','harbor-control','--out',str(p),'--timeout','10']
   proc=await asyncio.create_subprocess_exec(*cmd,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE,cwd=log)
   try:so,se=await asyncio.wait_for(proc.communicate(),timeout=25)
   except (TimeoutError,asyncio.CancelledError):
    if proc.returncode is None:proc.kill();await proc.wait()
    raise
   (log/'direct.stdout').write_bytes(so);(log/'direct.stderr').write_bytes(se)
   write(log/'direct-receipt.json',{'exit_code':proc.returncode,'sha256':sha(p) if p.is_file() else None})
   result=assess(root/'adapter.json',receipt,p,proc.returncode,policy)
  except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError,TimeoutError) as e:result['reason']=type(e).__name__+': '+str(e)
  write(log/'verdict.json',result)
  return VerifierResult(rewards={'reward':1 if result['parity']=='PASS' else 0})

class SafeVerifier(PairVerifier):policy='safe'
class BlindRetryVerifier(PairVerifier):policy='blind-retry'

class _NativeVerifier(PairVerifier):
 async def verify(self):
  from .native_none import NativeNoneEnvironment,validate_isolation_receipt
  if not isinstance(self.environment,NativeNoneEnvironment):raise RuntimeError('native static provider required')
  await self.environment.check_isolation('before-verification')
  root=self.trial_paths.trial_dir/'arb-runtime'
  start=validate_isolation_receipt(load(root/'start.json'));before=validate_isolation_receipt(load(root/'before-verification.json'))
  if any(start[k]!=before[k] for k in ('container_id','image')):raise RuntimeError('container identity changed')
  return await super().verify()
class NativeSafeVerifier(_NativeVerifier):policy='safe'
class NativeBlindRetryVerifier(_NativeVerifier):policy='blind-retry'
