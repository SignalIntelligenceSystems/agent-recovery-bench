"""Synthetic inspect marker tests; no container emulation or runtime claim."""
import copy,unittest
from sis_arb_harbor.native_none import NONE_SENTINEL,normalize_networks,validate_isolation_receipt
class Tests(unittest.TestCase):
 def test_no_network_forms(self):
  for x in (None,{},copy.deepcopy(NONE_SENTINEL)):self.assertEqual(normalize_networks(x),{})
 def test_reject_real_and_modified(self):
  for k,v in [('EndpointID','abc'),('Gateway','10.88.0.1'),('IPAddress','10.88.0.2'),('IPPrefixLen',24),('IPv6Gateway','fe80::1'),('GlobalIPv6Address','fc00::1'),('GlobalIPv6PrefixLen',64),('MacAddress','aa:bb:cc:dd:ee:ff'),('NetworkID','bridge'),('DriverOpts',{}),('IPAMConfig',{}),('Links',[]),('IPPrefixLen',False)]:
   x=copy.deepcopy(NONE_SENTINEL);x['none'][k]=v
   with self.subTest(field=k,value=v),self.assertRaises(RuntimeError):normalize_networks(x)
  for x in ({'podman':{'IPAddress':'10.88.0.2'}},{**NONE_SENTINEL,'podman':{}},{'none':{}},[],False,0,{'none':{**NONE_SENTINEL['none'],'Extra':None}}):
   with self.subTest(x=x),self.assertRaises(RuntimeError):normalize_networks(x)
 def test_receipt_requires_independent_evidence(self):
  r=dict(network_mode='none',privileged=False,readonly_rootfs=True,rootless=True,interfaces=['lo'],ipv4_routes=[],network_attachments={},raw_networks=copy.deepcopy(NONE_SENTINEL),mount_types=[],container_id='fixed',image='sha256:fixed',policy='static-no-network');self.assertEqual(validate_isolation_receipt(r),r)
  for k,v in [('network_mode','bridge'),('privileged',True),('readonly_rootfs',False),('rootless',False),('interfaces',['lo','eth0']),('ipv4_routes',['route']),('mount_types',['bind']),('network_attachments',{'podman':{}}),('raw_networks',{'podman':{}}),('container_id','')]:
   x=copy.deepcopy(r);x[k]=v
   with self.subTest(k=k),self.assertRaises(RuntimeError):validate_isolation_receipt(x)
  x=copy.deepcopy(r);del x['raw_networks']
  with self.assertRaises(RuntimeError):validate_isolation_receipt(x)
if __name__=='__main__':unittest.main(verbosity=2)
