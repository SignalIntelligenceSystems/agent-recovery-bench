"""Container-side ARB public-view worker. No grader, case roster or expected outcomes."""
import base64,json,sys
from policies import builtin
if __name__=='__main__':
 if len(sys.argv)!=3 or sys.argv[1] not in ('payment-first','blind-retry'):raise SystemExit(2)
 view=json.loads(base64.b64decode(sys.argv[2],validate=True))
 if view is None:print('null')
 else:
  result=builtin(sys.argv[1])(view)
  if type(result) is not str or result not in view['actions']:raise SystemExit(2)
  print(json.dumps(result,separators=(',',':')))
