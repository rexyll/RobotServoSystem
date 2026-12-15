#!/usr/bin/env python3
"""Persistent atomic inventory for immutable lock generations."""
from __future__ import annotations
import fcntl, hashlib, json, os, select, signal, stat, subprocess, sys, tempfile, time, unittest
C=getattr(os,'O_CLOEXEC',0); N=getattr(os,'O_NOFOLLOW',0); D=getattr(os,'O_DIRECTORY',0)
G='lock-namespace.guard'; R='lock-generation-registry.json'; L='checkpoint.lock'
def ident(fd):
 s=os.fstat(fd); return s.st_dev,s.st_ino
def write(fd,data):
 v=memoryview(data)
 while v:
  n=os.write(fd,v)
  if n<=0: raise OSError('short write')
  v=v[n:]
def seal(fields):
 raw=json.dumps(fields,sort_keys=True,separators=(',',':')).encode()
 return dict(fields,sha256=hashlib.sha256(raw).hexdigest())
def validate(r):
 keys={'version','revision','guard_dev','guard_ino','active_generation','generations','sha256'}
 if not isinstance(r,dict) or set(r)!=keys: raise ValueError('registry schema')
 for k in ('version','revision','guard_dev','guard_ino','active_generation'):
  if type(r[k]) is not int: raise ValueError('registry integer')
 if r['version']!=2 or r['revision']<1 or min(r['guard_dev'],r['guard_ino'])<0 or r['active_generation']<1: raise ValueError('registry header')
 rows=r['generations']; allowed={'generation','state','directory','dir_dev','dir_ino','lock_dev','lock_ino'}
 if not isinstance(rows,list) or not rows: raise ValueError('empty generations')
 prev=0; active=[]
 for x in rows:
  if not isinstance(x,dict) or set(x)!=allowed: raise ValueError('entry schema')
  n=x['generation']
  if type(n) is not int or n<=prev or x['directory']!=f'lock-generation-{n:08d}' or x['state'] not in ('active','retained'): raise ValueError('entry order/state')
  if any(type(x[k]) is not int or x[k]<0 for k in ('dir_dev','dir_ino','lock_dev','lock_ino')): raise ValueError('entry identity')
  if x['state']=='active': active.append(n)
  prev=n
 if active!=[r['active_generation']] or prev!=r['active_generation']: raise ValueError('active generation mismatch')
 body={k:v for k,v in r.items() if k!='sha256'}
 digest=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 if not isinstance(r['sha256'],str) or digest!=r['sha256']: raise ValueError('registry digest')
 return r
def read_registry(root):
 fd=os.open(R,os.O_RDONLY|N|C,dir_fd=root)
 try:
  st=os.fstat(fd)
  if not stat.S_ISREG(st.st_mode) or st.st_mode&0o077: raise ValueError('registry permissions/type')
  chunks=[]
  while True:
   b=os.read(fd,65536)
   if not b: break
   chunks.append(b)
  obj=validate(json.loads(b''.join(chunks)))
 finally: os.close(fd)
 g=os.open(G,os.O_RDONLY|N|C,dir_fd=root)
 try:
  if ident(g)!=(obj['guard_dev'],obj['guard_ino']): raise PermissionError('guard inode mismatch')
 finally: os.close(g)
 return obj
def temp_registry(root,obj):
 validate(obj); name=f'.{R}.next-{obj["revision"]}'
 fd=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|N|C,0o600,dir_fd=root)
 try: write(fd,json.dumps(obj,sort_keys=True,separators=(',',':')).encode()); os.fsync(fd)
 finally: os.close(fd)
 return name
def publish(root,oldrev,obj):
 if read_registry(root)['revision']!=oldrev: raise RuntimeError('stale revision')
 if obj['revision']!=oldrev+1: raise ValueError('revision increment')
 name=temp_registry(root,obj); os.replace(name,R,src_dir_fd=root,dst_dir_fd=root); os.fsync(root)
def create_gen(root,n):
 name=f'lock-generation-{n:08d}'; os.mkdir(name,0o700,dir_fd=root); d=os.open(name,os.O_RDONLY|D|N|C,dir_fd=root)
 try:
  f=os.open(L,os.O_CREAT|os.O_EXCL|os.O_RDWR|N|C,0o600,dir_fd=d)
  try: write(f,f'generation={n}\n'.encode()); os.fsync(f); li=ident(f)
  finally: os.close(f)
  os.fsync(d); di=ident(d)
 finally: os.close(d)
 os.fsync(root)
 return {'generation':n,'state':'active','directory':name,'dir_dev':di[0],'dir_ino':di[1],'lock_dev':li[0],'lock_ino':li[1]}
def verify(root,x):
 d=os.open(x['directory'],os.O_RDONLY|D|N|C,dir_fd=root)
 try:
  if not stat.S_ISDIR(os.fstat(d).st_mode) or ident(d)!=(x['dir_dev'],x['dir_ino']): raise PermissionError('directory identity')
  f=os.open(L,os.O_RDONLY|N|C,dir_fd=d)
  try:
   if not stat.S_ISREG(os.fstat(f).st_mode) or ident(f)!=(x['lock_dev'],x['lock_ino']): raise PermissionError('sidecar identity')
  finally: os.close(f)
 finally: os.close(d)
def gc_candidates(root):
 g=os.open(G,os.O_RDWR|N|C,dir_fd=root)
 try:
  fcntl.flock(g,fcntl.LOCK_EX); r=read_registry(root); active=next(x for x in r['generations'] if x['state']=='active'); verify(root,active)
  out=[]
  for x in r['generations']:
   if x['state']=='retained': verify(root,x); out.append(x)
  return out
 finally: fcntl.flock(g,fcntl.LOCK_UN); os.close(g)
def bootstrap(root):
 g=os.open(G,os.O_CREAT|os.O_EXCL|os.O_RDWR|N|C,0o600,dir_fd=root)
 try: write(g,b'namespace-guard\n'); os.fsync(g); gid=ident(g)
 finally: os.close(g)
 x=create_gen(root,1); obj=seal({'version':2,'revision':1,'guard_dev':gid[0],'guard_ino':gid[1],'active_generation':1,'generations':[x]})
 tmp=temp_registry(root,obj); os.replace(tmp,R,src_dir_fd=root,dst_dir_fd=root); os.fsync(root)
def child(path,phase):
 root=os.open(path,os.O_RDONLY|D|C); g=os.open(G,os.O_RDWR|N|C,dir_fd=root)
 try:
  fcntl.flock(g,fcntl.LOCK_EX); old=read_registry(root); n=old['active_generation']+1; x=create_gen(root,n)
  rows=[dict(y,state='retained') for y in old['generations']]+[x]
  obj=seal({'version':2,'revision':old['revision']+1,'guard_dev':old['guard_dev'],'guard_ino':old['guard_ino'],'active_generation':n,'generations':rows}); tmp=temp_registry(root,obj)
  if phase=='before-replace': print(json.dumps({'temp':tmp,'active':old['active_generation']}),flush=True)
  elif phase=='after-replace': os.replace(tmp,R,src_dir_fd=root,dst_dir_fd=root); print(json.dumps({'active':n}),flush=True)
  else: raise ValueError(phase)
  while True: time.sleep(60)
 finally: os.close(g); os.close(root)
class RegistryTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix='servo-registry-'); self.addCleanup(self.tmp.cleanup); self.root=os.open(self.tmp.name,os.O_RDONLY|D|C); self.addCleanup(os.close,self.root); bootstrap(self.root)
 def crash(self,phase):
  p=subprocess.Popen([sys.executable,os.path.abspath(__file__),'--child',self.tmp.name,phase],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,close_fds=True)
  try:
   ready,_,_=select.select([p.stdout],[],[],10); self.assertTrue(ready); meta=json.loads(p.stdout.readline()); p.send_signal(signal.SIGKILL); self.assertEqual(p.wait(timeout=5),-signal.SIGKILL); return meta
  finally:
   if p.poll() is None: p.kill(); p.wait(timeout=5)
   for f in (p.stdout,p.stderr):
    if f and not f.closed: f.close()
 def test_atomic_snapshot_gc_uses_only_registered_entries(self):
  old=read_registry(self.root); x=create_gen(self.root,2); rows=[dict(old['generations'][0],state='retained'),x]
  new=seal({'version':2,'revision':2,'guard_dev':old['guard_dev'],'guard_ino':old['guard_ino'],'active_generation':2,'generations':rows})
  g=os.open(G,os.O_RDWR|N,dir_fd=self.root)
  try: fcntl.flock(g,fcntl.LOCK_EX); publish(self.root,1,new)
  finally: fcntl.flock(g,fcntl.LOCK_UN); os.close(g)
  self.assertEqual((read_registry(self.root)['revision'],read_registry(self.root)['active_generation']),(2,2)); self.assertEqual([x['generation'] for x in gc_candidates(self.root)],[1])
  orphan=create_gen(self.root,3); self.assertEqual([x['generation'] for x in gc_candidates(self.root)],[1]); self.assertNotIn(orphan['generation'],[x['generation'] for x in read_registry(self.root)['generations']])
 def test_sigkill_before_replace_keeps_old_active_orphan_unregistered(self):
  m=self.crash('before-replace'); r=read_registry(self.root); self.assertEqual((r['revision'],r['active_generation']),(1,1)); self.assertTrue(os.path.exists(os.path.join(self.tmp.name,m['temp']))); self.assertEqual(gc_candidates(self.root),[])
 def test_sigkill_after_replace_keeps_new_active_and_recovers_root_sync(self):
  m=self.crash('after-replace'); r=read_registry(self.root); self.assertEqual(m['active'],2); self.assertEqual((r['revision'],r['active_generation']),(2,2)); x=next(x for x in r['generations'] if x['state']=='active'); verify(self.root,x); os.fsync(self.root); self.assertEqual(read_registry(self.root)['active_generation'],2)
 def test_schema_digest_and_version_fail_closed(self):
  r=read_registry(self.root)
  for field,val in [('active_generation',99),('version',1),('extra',True)]:
   bad=dict(r); bad[field]=val
   with self.assertRaises(ValueError): validate(bad)
  f=os.open(R,os.O_WRONLY|os.O_TRUNC,dir_fd=self.root)
  try: write(f,b'{"version":2}'); os.fsync(f)
  finally: os.close(f)
  with self.assertRaises((ValueError,json.JSONDecodeError)): read_registry(self.root)
 def test_generation_directory_inode_replacement_blocks_use_and_gc(self):
  x=read_registry(self.root)['generations'][0]; name=x['directory']; os.rename(name,name+'.saved',src_dir_fd=self.root,dst_dir_fd=self.root); os.mkdir(name,0o700,dir_fd=self.root); d=os.open(name,os.O_RDONLY|D,dir_fd=self.root)
  try: f=os.open(L,os.O_CREAT|os.O_EXCL|os.O_RDWR,0o600,dir_fd=d); os.close(f)
  finally: os.close(d)
  with self.assertRaises(PermissionError): verify(self.root,x)
  with self.assertRaises(PermissionError): gc_candidates(self.root)
 def test_namespace_guard_inode_replacement_blocks_registry_read_and_gc(self):
  os.rename(G,G+'.saved',src_dir_fd=self.root,dst_dir_fd=self.root); fd=os.open(G,os.O_CREAT|os.O_EXCL|os.O_RDWR,0o600,dir_fd=self.root); os.close(fd)
  with self.assertRaises(PermissionError): read_registry(self.root)
  with self.assertRaises(PermissionError): gc_candidates(self.root)
 def test_stale_revision_is_rejected_before_replace(self):
  old=read_registry(self.root); x=create_gen(self.root,2); new=seal({'version':2,'revision':2,'guard_dev':old['guard_dev'],'guard_ino':old['guard_ino'],'active_generation':2,'generations':[dict(old['generations'][0],state='retained'),x]})
  with self.assertRaises(RuntimeError): publish(self.root,0,new)
  self.assertEqual(read_registry(self.root)['active_generation'],1)
if __name__=='__main__':
 if len(sys.argv)==4 and sys.argv[1]=='--child': raise SystemExit(child(sys.argv[2],sys.argv[3]))
 unittest.main(verbosity=2)
