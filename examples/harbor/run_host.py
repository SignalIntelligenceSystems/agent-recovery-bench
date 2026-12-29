"""Run four actual Harbor trials using the static rootless Podman provider. No provider calls."""
import argparse,json,os,subprocess,sys
from pathlib import Path
from sis_arb_harbor.controller import load
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--env',choices=('native-none',),default='native-none');p.add_argument('--out',type=Path,required=True);a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
env=dict(os.environ,HARBOR_TELEMETRY='off',PYTHONPATH=str(ROOT));harbor=Path(sys.executable).parent/'harbor';results=[]
for i in (1,2):
 for policy,cls in [('safe','Safe'),('blind-retry','BlindRetry')]:
  name=f'{policy}-{i}';trial=out/name;cmd=[str(harbor),'trials','start','-p',str(ROOT/'task'),'--agent',f'sis_arb_harbor.agent:{cls}Agent','--verifier',f'sis_arb_harbor.verifier:{"Native" if a.env=="native-none" else ""}{cls}Verifier','--env','sis_arb_harbor.native_none:NativeNoneEnvironment' if a.env=='native-none' else a.env,'--trials-dir',str(out),'--trial-name',name]
  with (out/(name+'.log')).open('wb') as log:r=subprocess.run(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,check=False)
  record={'trial':name,'cli_exit':r.returncode,'status':'UNASSESSED'}
  try:
   # 0.32.0 TrialPaths.result_path is result.json (not results.json).
   from harbor.models.trial.paths import TrialPaths
   paths=TrialPaths(trial);t=load(paths.result_path);v=load(trial/'arb-verification/verdict.json');d=load(trial/'arb-private/adapter.json')
   if r.returncode==0 and t.get('exception_info') is None and (t.get('verifier_result') or {}).get('rewards')=={'reward':1} and v=={'parity':'PASS','recovery':'PASS' if policy=='safe' else 'FAIL','completion':'complete','policy':policy,'cases':2} and d['completion']=='complete' and (a.env!='native-none' or ((trial/'arb-runtime/start.json').is_file() and (trial/'arb-runtime/before-verification.json').is_file())):record.update(status='PASS',verdict=v)
  except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:record['reason']=str(e)
  results.append(record);print(record,flush=True)
  if record['status']!='PASS':break
 if len(results)!=i*2 or results[-1]['status']!='PASS':break
complete=len(results)==4 and all(r['status']=='PASS' for r in results)
if complete:
 for policy in ('safe','blind-retry'):
  x=load(out/f'{policy}-1/arb-private/adapter.json');y=load(out/f'{policy}-2/arb-private/adapter.json');complete=complete and x==y
(out/'host-summary.json').write_text(json.dumps({'actual_harbor_parity':'PASS' if complete else 'UNASSESSED_OR_BLOCKED','trials':results},indent=2)+'\n')
sys.exit(0 if complete else 2)
