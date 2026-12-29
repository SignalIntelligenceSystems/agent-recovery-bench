"""Synthetic result interpretation tests. These do not assert actual Harbor execution."""
import tempfile,unittest,json
from pathlib import Path
from run_negative import assess
from sis_arb_harbor.native_none import NONE_SENTINEL
from sis_arb_harbor.controller import write,sha
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name)
  for n in ('arb-runtime','arb-negative-control','arb-verification','arb-private'):(self.p/n).mkdir()
  r=dict(network_mode='none',privileged=False,readonly_rootfs=True,rootless=True,interfaces=['lo'],ipv4_routes=[],network_attachments={},raw_networks=NONE_SENTINEL,mount_types=[],container_id='fixed',image='sha256:fixed',policy='static-no-network')
  write(self.p/'arb-runtime/start.json',r);write(self.p/'arb-runtime/before-verification.json',r)
 def tearDown(self):self.t.cleanup()
 def cast_timeout(self,reward=0,exc='AgentTimeoutError',parity='BLOCKED'):
  write(self.p/'result.json',dict(exception_info={'exception_type':exc},verifier_result={'rewards':{'reward':reward}}));write(self.p/'arb-negative-control/fault.json',{'kind':'deliberate agent-phase stall'});write(self.p/'arb-verification/verdict.json',{'parity':parity})
 def cast_missing(self,reward=0):
  write(self.p/'result.json',dict(exception_info=None,verifier_result={'rewards':{'reward':reward}}));report=self.p/'arb-private/adapter.json';withheld=self.p/'arb-negative-control/withheld-receipt.json';write(report,{'completion':'complete','verdict':'pass','episodes':[{},{}]});write(withheld,{'report_sha256':sha(report)});write(self.p/'arb-negative-control/fault.json',{'kind':'receipt deliberately withheld after actual completion','adapter_sha256':sha(report),'withheld_receipt_sha256':sha(withheld)});write(self.p/'arb-verification/verdict.json',{'parity':'BLOCKED','recovery':'UNASSESSED','reason':'receipt.json missing'})
 def test_timeout(self):self.cast_timeout();self.assertEqual(assess(self.p,'framework-timeout')['acceptance'],'PASS')
 def test_timeout_wrong_exception(self):
  self.cast_timeout(exc='RuntimeError')
  with self.assertRaises(ValueError):assess(self.p,'framework-timeout')
 def test_timeout_wrong_reward(self):
  self.cast_timeout(reward=1)
  with self.assertRaises(ValueError):assess(self.p,'framework-timeout')
 def test_missing(self):self.cast_missing();self.assertEqual(assess(self.p,'missing-receipt')['acceptance'],'PASS')
 def test_missing_wrong_reward(self):
  self.cast_missing(reward=1)
  with self.assertRaises(ValueError):assess(self.p,'missing-receipt')
 def test_missing_restored(self):
  self.cast_missing();write(self.p/'arb-private/receipt.json',{})
  with self.assertRaises(ValueError):assess(self.p,'missing-receipt')
if __name__=='__main__':unittest.main(verbosity=2)
