"""Private negative-control agent variants; no changes to positive agent/provider/verifier."""
import asyncio
from .agent import SafeAgent
from .controller import load,write,sha
class MissingReceiptAgent(SafeAgent):
 @classmethod
 def name(cls):return 'sis-arb-negative-missing-receipt'
 async def run(self,instruction,environment,context):
  await super().run(instruction,environment,context)
  root=self.logs_dir.parent/'arb-private';report=root/'adapter.json';receipt=root/'receipt.json'
  r=load(report);q=load(receipt)
  if r['completion']!='complete' or r['verdict']!='pass' or q['report_sha256']!=sha(report):raise RuntimeError('negative-control prerequisite not complete')
  dest=self.logs_dir.parent/'arb-negative-control';dest.mkdir(mode=0o700,exist_ok=False)
  receipt.rename(dest/'withheld-receipt.json')
  write(dest/'fault.json',{'kind':'receipt deliberately withheld after actual completion','adapter_sha256':sha(report),'withheld_receipt_sha256':sha(dest/'withheld-receipt.json')})
class FrameworkTimeoutAgent(SafeAgent):
 @classmethod
 def name(cls):return 'sis-arb-negative-framework-timeout'
 async def run(self,instruction,environment,context):
  dest=self.logs_dir.parent/'arb-negative-control';dest.mkdir(mode=0o700,exist_ok=False)
  write(dest/'fault.json',{'kind':'deliberate agent-phase stall','requested_seconds':600})
  await asyncio.sleep(600)
  raise RuntimeError('unexpected: Harbor deadline did not cancel stall')
