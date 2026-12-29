"""Separate Harbor custom provider: rootless Podman static network-none only.
No standard Podman modifications. No compose, no dynamic network policy, no mounts,
no arbitrary task support. Specifically scoped to the pinned ARB public worker task.
"""
import asyncio,hashlib,json,shutil,uuid,os
from pathlib import Path
from harbor.environments.base import BaseEnvironment,ExecResult
from harbor.environments.capabilities import EnvironmentCapabilities,EnvironmentResourceCapabilities
from harbor.models.task.config import NetworkMode,TaskOS
from .controller import write,sha
ROOT=Path(__file__).resolve().parents[1]
BASE='docker.io/library/python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2'
PROBE='import json,socket;print(json.dumps({"interfaces":[n for _,n in socket.if_nameindex()],"routes":open("/proc/net/route").read().splitlines()[1:]}))'
# Podman 4.9.3 represents its native no-network namespace as an empty descriptor.
# Only this exact, typed marker or absent/empty network list is accepted.
NONE_SENTINEL={'none':{'EndpointID':'','Gateway':'','IPAddress':'','IPPrefixLen':0,'IPv6Gateway':'','GlobalIPv6Address':'','GlobalIPv6PrefixLen':0,'MacAddress':'','NetworkID':'none','DriverOpts':None,'IPAMConfig':None,'Links':None}}
def normalize_networks(raw):
 if raw is None or (type(raw) is dict and not raw):return {}
 if json.dumps(raw,sort_keys=True,separators=(',',':'))==json.dumps(NONE_SENTINEL,sort_keys=True,separators=(',',':')):return {}
 raise RuntimeError('unexpected network attachment')
def validate_isolation_receipt(receipt):
 if (receipt.get('network_mode')!='none' or receipt.get('privileged') is not False or receipt.get('readonly_rootfs') is not True or receipt.get('rootless') is not True or receipt.get('interfaces')!=['lo'] or receipt.get('ipv4_routes')!=[] or type(receipt.get('mount_types')) is not list or 'bind' in receipt['mount_types'] or receipt.get('network_attachments')!={} or 'raw_networks' not in receipt or normalize_networks(receipt['raw_networks'])!={} or receipt.get('policy')!='static-no-network' or not receipt.get('container_id') or not receipt.get('image')):raise RuntimeError('isolation receipt invalid')
 return receipt
class NativeNoneEnvironment(BaseEnvironment):
 @staticmethod
 def type():return 'sis-arb-native-rootless-none'
 @property
 def capabilities(self):return EnvironmentCapabilities(disable_internet=True)
 @classmethod
 def resource_capabilities(cls):return EnvironmentResourceCapabilities(cpu_limit=True,memory_limit=True,fractional_cpus=True)
 @classmethod
 def preflight(cls,kwargs=None):
  if not shutil.which('podman'):raise RuntimeError('rootless Podman required')
 def __init__(self,*args,**kwargs):
  self.container='sis-arb-none-'+uuid.uuid4().hex;self.image=self.container+':local';self.started=False;self.created=False;self.built=False
  super().__init__(*args,**kwargs)
  if self._host_mounts or self._persistent_env or self.task_env_config.env or self.task_env_config.mcp_servers or self.extra_docker_compose_paths:raise ValueError('no mounts, env, MCP, compose allowed')
  self.host_receipts=self.trial_paths.trial_dir.resolve()/'arb-runtime'
 def validate_network_policy_support(self,network_policy=None):
  p=network_policy or self.network_policy
  if p.network_mode!=NetworkMode.NO_NETWORK or p.allowed_hosts:raise ValueError('static network-none only; no alternate policy')
  super().validate_network_policy_support(p)
 def _validate_definition(self):
  if self.task_env_config.os!=TaskOS.LINUX or self.environment_dir.resolve()!=(ROOT/'task/environment').resolve():raise ValueError('only exact private ARB public worker task supported')
  directory=self.environment_dir
  if set(p.name for p in directory.iterdir() if p.name!='__pycache__')!={'Dockerfile','worker.py','policies.py'}:raise ValueError('unexpected image context')
  if (directory/'Dockerfile').read_text().splitlines()[0]!='FROM '+BASE or sha(directory/'Dockerfile')!='2145c81930620cf60eab791d4467ea7f81032ea958ccea4a066cd101e9b5415b' or sha(directory/'worker.py')!='76782cc7cc60ac204bdf5585293f2bb7ef87c0a55ab2f3530af8210d09d465ca':raise ValueError('wrong pinned image definition or worker')
  if sha(directory/'policies.py')!='a3c60692e62b05db64713af413c5008736b5f5fae523457efce97774dd9f4603':raise ValueError('wrong policy bytes')
 async def _invoke(self,*args,timeout=60,check=True):
  p=await asyncio.create_subprocess_exec('podman',*map(str,args),stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
  try:so,se=await asyncio.wait_for(p.communicate(),timeout)
  except (TimeoutError,asyncio.CancelledError):
   if p.returncode is None:p.kill();await p.wait()
   raise
  r=ExecResult(stdout=so.decode(errors='replace'),stderr=se.decode(errors='replace'),return_code=p.returncode)
  if check and p.returncode!=0:raise RuntimeError('Podman '+args[0]+': '+(r.stderr or r.stdout or 'failed')[-2000:])
  return r
 async def start(self,force_build):
  self.host_receipts.mkdir(mode=0o700,parents=False,exist_ok=False)
  rootless=await self._invoke('info','--format','{{.Host.Security.Rootless}}')
  if rootless.stdout.strip()!='true':raise RuntimeError('rootless engine required')
  # Refuse any implicit image pull; prefetch only the previously authorized pinned image.
  await self._invoke('image','inspect',BASE)
  await self._invoke('build','--pull=never','--network=none','-t',self.image,str(self.environment_dir),timeout=300);self.built=True
  self.created=True
  await self._invoke('run','-d','--name',self.container,'--pull=never','--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--user=65534:65534','--cpus',str(self._effective_cpus or 1),'--memory',str(self._effective_memory_mb or 512)+'m','--pids-limit=64','--tmpfs','/logs:rw,noexec,nosuid,nodev,size=16m,mode=1777',self.image,'sh','-c','mkdir -p /logs/agent /logs/verifier /logs/artifacts; exec sleep 3600');self.started=True
  await self.check_isolation('start')
 async def check_isolation(self,phase):
  if not self.started:raise RuntimeError('not started')
  row=json.loads((await self._invoke('inspect',self.container)).stdout)[0]
  hc=row['HostConfig'];mounts=row.get('Mounts') or [];network=row.get('NetworkSettings') or {}
  probe=json.loads((await self._invoke('exec','--user','65534:65534',self.container,'/usr/local/bin/python','-I','-B','-c',PROBE)).stdout)
  raw_networks=network.get('Networks');attachments=normalize_networks(raw_networks)
  if hc.get('NetworkMode')!='none' or hc.get('Privileged') is not False or hc.get('ReadonlyRootfs') is not True or any(m.get('Type')=='bind' for m in mounts) or probe['interfaces']!=['lo'] or probe['routes'] or attachments:raise RuntimeError('static no-network isolation not established')
  # Direct host evidence; never upload it into the container.
  write(self.host_receipts/(phase+'.json'),{'network_mode':hc['NetworkMode'],'privileged':hc['Privileged'],'readonly_rootfs':hc['ReadonlyRootfs'],'rootless':True,'interfaces':probe['interfaces'],'ipv4_routes':probe['routes'],'network_attachments':attachments,'raw_networks':raw_networks,'mount_types':[m.get('Type') for m in mounts],'container_id':row['Id'],'image':row.get('Image'),'policy':'static-no-network'})
 async def exec(self,command,cwd=None,env=None,timeout_sec=None,user=None):
  if not self.started:raise RuntimeError('not started')
  if env:raise ValueError('no injected environment variables')
  # All execution stays non-root, even if a generic Harbor helper asks for root.
  if user not in (None,65534,'65534','65534:65534','nobody','root',0):raise ValueError('unsupported user')
  args=['exec','--user','65534:65534']
  if cwd:args+=['--workdir',cwd]
  return await self._invoke(*args,self.container,'sh','-c',command,timeout=timeout_sec or 60,check=False)
 async def upload_file(self,source_path,target_path):raise ValueError('file upload disabled for this fixed public task')
 async def upload_dir(self,source_dir,target_dir):
  # The worker produces no agent logs. Never upload trusted host directories.
  if Path(source_dir).resolve()!=self.trial_paths.agent_dir.resolve() or target_dir!='/logs/agent' or any(Path(source_dir).iterdir()):raise ValueError('only empty agent-log sync supported')
 async def download_file(self,source_path,target_path):raise ValueError('file download disabled for this fixed public task')
 async def download_dir(self,source_dir,target_dir):
  # Explicitly confirm empty output dirs; host controller writes all evidence outside them.
  if source_dir not in ('/logs/agent','/logs/verifier','/logs/artifacts'):raise ValueError('unexpected log directory')
  r=await self._invoke('exec','--user','65534:65534',self.container,'sh','-c',f'test -d {source_dir} && test -z "$(ls -A {source_dir})"')
  Path(target_dir).mkdir(parents=True,exist_ok=True)
 async def stop(self,delete):
  # Always remove only the random private container/image. No broad prune.
  if self.created:await self._invoke('rm','-f',self.container,check=False)
  self.started=False
  if self.built:await self._invoke('rmi',self.image,check=False)
