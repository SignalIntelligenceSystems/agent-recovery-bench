"""Actual Harbor framework negative-control acceptance; abort if any evidence missing."""
import argparse,json,os,subprocess,sys
from pathlib import Path
from sis_arb_harbor.controller import load,sha
from sis_arb_harbor.native_none import validate_isolation_receipt
ROOT=Path(__file__).resolve().parent

def assess(trial,kind):
 t=load(trial/'result.json');raw=t.get('verifier_result') or {};reward=(raw.get('rewards') or {}).get('reward');exc=t.get('exception_info');fault=load(trial/'arb-negative-control/fault.json');start=validate_isolation_receipt(load(trial/'arb-runtime/start.json'))
 verdict_path=trial/'arb-verification/verdict.json';v=load(verdict_path) if verdict_path.is_file() else None
 if reward==1 or (v is not None and v.get('parity')=='PASS'):raise ValueError('negative false acceptance')
 if kind=='missing-receipt':
  root=trial/'arb-private';withheld=trial/'arb-negative-control/withheld-receipt.json';r=load(root/'adapter.json');q=load(withheld);before=validate_isolation_receipt(load(trial/'arb-runtime/before-verification.json'))
  if exc is not None or type(reward) not in (int,float) or reward!=0 or v is None or v.get('parity')!='BLOCKED' or v.get('recovery')!='UNASSESSED' or 'receipt.json' not in v.get('reason','') or (root/'receipt.json').exists() or r.get('completion')!='complete' or r.get('verdict')!='pass' or len(r.get('episodes',[]))!=2 or q.get('report_sha256')!=sha(root/'adapter.json') or fault.get('adapter_sha256')!=sha(root/'adapter.json') or fault.get('withheld_receipt_sha256')!=sha(withheld) or fault.get('kind')!='receipt deliberately withheld after actual completion' or start['container_id']!=before['container_id'] or start['image']!=before['image']:raise ValueError('missing-receipt negative not independently established')
 else:
  if not isinstance(exc,dict) or exc.get('exception_type')!='AgentTimeoutError' or fault.get('kind')!='deliberate agent-phase stall' or (reward is not None and (type(reward) not in (int,float) or reward!=0)) or (v is not None and v.get('parity')!='BLOCKED'):raise ValueError('actual Harbor timeout negative not established')
  if (trial/'arb-runtime/before-verification.json').is_file():
   before=validate_isolation_receipt(load(trial/'arb-runtime/before-verification.json'))
   if start['container_id']!=before['container_id'] or start['image']!=before['image']:raise ValueError('container changed')
 return {'acceptance':'PASS','harbor_reward':reward,'framework_exception':exc.get('exception_type') if isinstance(exc,dict) else None,'parity':v.get('parity') if v else 'UNASSESSED','fault':kind}

def main():
 p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False);harbor=Path(sys.executable).parent/'harbor';env=dict(os.environ,HARBOR_TELEMETRY='off',PYTHONPATH=str(ROOT));results=[]
 for name,cls in [('missing-receipt','MissingReceiptAgent'),('framework-timeout','FrameworkTimeoutAgent')]:
  cmd=[str(harbor),'trials','start','-p',str(ROOT/'task'),'--agent','sis_arb_harbor.negative_agents:'+cls,'--verifier','sis_arb_harbor.verifier:NativeSafeVerifier','--env','sis_arb_harbor.native_none:NativeNoneEnvironment','--trials-dir',str(out),'--trial-name',name]
  if name=='framework-timeout':cmd+=['--agent-timeout','2']
  with (out/(name+'.log')).open('wb') as log:r=subprocess.run(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,check=False)
  try:record=assess(out/name,name)
  except (OSError,ValueError,TypeError,KeyError,AttributeError,RuntimeError) as e:record={'acceptance':'FAIL_OR_UNASSESSED','fault':name,'reason':str(e)}
  record['cli_exit']=r.returncode;results.append(record);print(record,flush=True)
  if record['acceptance']!='PASS':break
 passed=len(results)==2 and all(r['acceptance']=='PASS' for r in results)
 (out/'negative-summary.json').write_text(json.dumps({'actual_harbor_negative_acceptance':'PASS' if passed else 'FAIL_OR_UNASSESSED','trials':results},indent=2)+'\n');return 0 if passed else 2
if __name__=='__main__':sys.exit(main())
