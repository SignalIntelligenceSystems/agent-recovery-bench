"""Custom Harbor 0.32.0 agent; container never receives trusted grading files."""
from harbor.agents.base import BaseAgent
from .controller import run_adapter
class _Base(BaseAgent):
 policy='safe'
 @classmethod
 def name(cls):return 'sis-arb-'+cls.policy
 def version(self):return '0.1.0'
 async def setup(self,environment):
  r=await environment.exec('test -r /opt/arb-public/worker.py && test -r /opt/arb-public/policies.py',timeout_sec=10)
  if r.return_code!=0:raise RuntimeError('public worker unavailable')
 async def run(self,instruction,environment,context):
  # Trial root sibling: not mounted /logs/agent, /logs/verifier or /logs/artifacts.
  await run_adapter(environment,self.policy,self.logs_dir.parent/'arb-private')
class SafeAgent(_Base):policy='safe'
class BlindRetryAgent(_Base):policy='blind-retry'
