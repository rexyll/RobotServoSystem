#!/usr/bin/env python3
"""HMAC-authenticated registry snapshots with a TPM-style external witness binding."""
from __future__ import annotations
import fcntl, hashlib, hmac, json, os, stat, tempfile, unittest

C=getattr(os,"O_CLOEXEC",0); N=getattr(os,"O_NOFOLLOW",0); D=getattr(os,"O_DIRECTORY",0)
ROOT_REGISTRY="lock-generation-registry.json"; GUARD="lock-namespace.guard"; LOCK="checkpoint.lock"
DOMAIN=b"RobotServoSystem/lock-generation-registry/auth-envelope/v1\x00"
ENVELOPE_VERSION=1; ALGORITHM="HMAC-SHA-256"; KEY_ID="test-tpm-key-name-v1"
NV_NAME="000b"+"a"*64; INITIAL_RAW_COUNTER=0x1020304050607080
TEMP_PREFIX=".lock-generation-registry.auth-next-"; MAX_BYTES=4*1024*1024

def canonical_json(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

def _pairs_no_duplicates(pairs):
    result={}
    for key,value in pairs:
        if key in result: raise ValueError(f"duplicate JSON key: {key}")
        result[key]=value
    return result

def _reject_json_constant(value): raise ValueError(f"non-standard JSON constant: {value}")

def parse_canonical_json(raw):
    if not isinstance(raw,bytes) or len(raw)>MAX_BYTES: raise ValueError("canonical JSON payload exceeds size limit")
    value=json.loads(raw.decode("ascii"),object_pairs_hook=_pairs_no_duplicates,parse_constant=_reject_json_constant)
    if canonical_json(value)!=raw: raise ValueError("JSON is valid but not canonical")
    return value

def _write_all(fd,data):
    view=memoryview(data)
    while view:
        count=os.write(fd,view)
        if count<=0: raise OSError("short write")
        view=view[count:]

def seal_registry(fields): return dict(fields,sha256=hashlib.sha256(canonical_json(fields)).hexdigest())

def validate_registry(value):
    required={"version","revision","guard_dev","guard_ino","active_generation","generations","sha256"}
    if not isinstance(value,dict) or set(value)!=required: raise ValueError("registry schema mismatch")
    for key in ("version","revision","guard_dev","guard_ino","active_generation"):
        if type(value[key]) is not int: raise ValueError(f"registry {key} must be integer, not bool")
    if value["version"]!=2 or value["revision"]<1 or value["active_generation"]<1: raise ValueError("registry header invalid")
    if min(value["guard_dev"],value["guard_ino"])<0: raise ValueError("negative guard identity")
    rows=value["generations"]; allowed={"generation","state","directory","dir_dev","dir_ino","lock_dev","lock_ino"}
    if not isinstance(rows,list) or not rows: raise ValueError("empty generation inventory")
    previous=0; active=[]
    for row in rows:
        if not isinstance(row,dict) or set(row)!=allowed: raise ValueError("generation row schema mismatch")
        number=row["generation"]
        if type(number) is not int or number<=previous: raise ValueError("generation order invalid")
        if row["directory"]!=f"lock-generation-{number:08d}": raise ValueError("generation directory name mismatch")
        if row["state"] not in ("active","retained"): raise ValueError("generation state invalid")
        for field in ("dir_dev","dir_ino","lock_dev","lock_ino"):
            if type(row[field]) is not int or row[field]<0: raise ValueError("generation inode identity invalid")
        if row["state"]=="active": active.append(number)
        previous=number
    if active!=[value["active_generation"]] or previous!=value["active_generation"]: raise ValueError("active generation invalid")
    body={key:field for key,field in value.items() if key!="sha256"}
    expected=hashlib.sha256(canonical_json(body)).hexdigest()
    if not isinstance(value["sha256"],str) or not hmac.compare_digest(expected,value["sha256"]): raise ValueError("unkeyed digest mismatch")
    return value

def validate_witness_binding(value):
    required={"nv_index_name","raw_counter","counter_policy"}
    if not isinstance(value,dict) or set(value)!=required: raise ValueError("witness binding schema mismatch")
    name=value["nv_index_name"]
    if not isinstance(name,str) or len(name)!=68: raise ValueError("NV Index Name must encode a 34-byte TPM2B_NAME")
    try: decoded=bytes.fromhex(name)
    except ValueError as exc: raise ValueError("NV Index Name is not hexadecimal") from exc
    if len(decoded)!=34: raise ValueError("NV Index Name byte length mismatch")
    counter=value["raw_counter"]
    if type(counter) is not int or not 0<=counter<(1<<64): raise ValueError("raw NV counter must be uint64")
    if value["counter_policy"]!="TPMA_NV_ORDERLY_CLEAR": raise ValueError("strict increment requires TPMA_NV_ORDERLY=CLEAR")
    return value

class FileBackedTestKeyProvider:
    """Test fixture only; unlike a TPM key object, this file can be copied or rolled back."""
    def __init__(self,directory):
        self.directory=directory; self.path=os.path.join(directory,"registry-hmac-test.key"); self.key=os.urandom(32)
        fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|N|C,0o600)
        try:
            _write_all(fd,self.key); os.fsync(fd); st=os.fstat(fd); self.identity=(st.st_dev,st.st_ino)
        finally: os.close(fd)
        dfd=os.open(directory,os.O_RDONLY|D|C)
        try: os.fsync(dfd)
        finally: os.close(dfd)
    @property
    def key_id(self): return KEY_ID
    def load_key(self):
        fd=os.open(self.path,os.O_RDONLY|N|C)
        try:
            st=os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid(): raise PermissionError("test-key owner/type mismatch")
            if stat.S_IMODE(st.st_mode)!=0o600 or st.st_nlink!=1: raise PermissionError("test-key mode/link-count mismatch")
            if (st.st_dev,st.st_ino)!=self.identity: raise PermissionError("test-key inode anchor mismatch")
            value=os.read(fd,64)
            if len(value)!=32 or os.read(fd,1): raise ValueError("test-key length mismatch")
            return value
        finally: os.close(fd)

def _mac_payload(key_id,registry,witness_binding):
    return {"envelope_version":ENVELOPE_VERSION,"algorithm":ALGORITHM,"key_id":key_id,
            "witness_binding":witness_binding,"registry":registry}

def create_envelope(registry,key,key_id,witness_binding):
    validate_registry(registry)
    if not isinstance(key,bytes) or len(key)<32: raise ValueError("HMAC key must contain at least 256 bits")
    if not isinstance(key_id,str) or not key_id or len(key_id)>256: raise ValueError("invalid key ID")
    binding=validate_witness_binding(witness_binding); payload=_mac_payload(key_id,registry,binding)
    tag=hmac.new(key,DOMAIN+canonical_json(payload),hashlib.sha256).hexdigest()
    return dict(payload,tag=tag)

def verify_envelope(value,key,expected_key_id):
    required={"envelope_version","algorithm","key_id","witness_binding","registry","tag"}
    if not isinstance(value,dict) or set(value)!=required: raise ValueError("authenticated envelope schema mismatch")
    if type(value["envelope_version"]) is not int or value["envelope_version"]!=ENVELOPE_VERSION: raise ValueError("unsupported envelope version")
    if value["algorithm"]!=ALGORITHM: raise ValueError("unsupported authentication algorithm")
    if value["key_id"]!=expected_key_id: raise PermissionError("untrusted HMAC key ID")
    if not isinstance(key,bytes) or len(key)<32: raise ValueError("verification key must contain at least 256 bits")
    if not isinstance(value["tag"],str) or len(value["tag"])!=64: raise ValueError("invalid HMAC tag encoding")
    try: bytes.fromhex(value["tag"])
    except ValueError as exc: raise ValueError("HMAC tag must be hexadecimal") from exc
    binding=validate_witness_binding(value["witness_binding"]); registry=validate_registry(value["registry"])
    payload=_mac_payload(value["key_id"],registry,binding)
    expected=hmac.new(key,DOMAIN+canonical_json(payload),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,value["tag"]): raise PermissionError("registry HMAC verification failed")
    return registry

def _read_all(fd):
    chunks=[]; total=0
    while True:
        block=os.read(fd,65536)
        if not block: return b"".join(chunks)
        total+=len(block)
        if total>MAX_BYTES: raise ValueError("file exceeds size limit")
        chunks.append(block)

def read_envelope(rootfd,name):
    fd=os.open(name,os.O_RDONLY|N|C,dir_fd=rootfd)
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid(): raise PermissionError("envelope owner/type mismatch")
        if stat.S_IMODE(st.st_mode)!=0o600 or st.st_nlink!=1: raise PermissionError("envelope mode/link-count mismatch")
        raw=_read_all(fd)
    finally: os.close(fd)
    parsed=parse_canonical_json(raw)
    if not isinstance(parsed,dict): raise ValueError("envelope must be an object")
    return parsed,raw

def write_envelope(rootfd,name,value,exclusive=True):
    raw=canonical_json(value)
    if len(raw)>MAX_BYTES: raise ValueError("envelope exceeds size limit")
    flags=os.O_WRONLY|os.O_CREAT|N|C
    flags|=os.O_EXCL if exclusive else os.O_TRUNC
    fd=os.open(name,flags,0o600,dir_fd=rootfd)
    try: _write_all(fd,raw); os.fsync(fd)
    finally: os.close(fd)

def _create_generation(rootfd,number):
    name=f"lock-generation-{number:08d}"; os.mkdir(name,0o700,dir_fd=rootfd)
    dfd=os.open(name,os.O_RDONLY|D|N|C,dir_fd=rootfd)
    try:
        lfd=os.open(LOCK,os.O_CREAT|os.O_EXCL|os.O_RDWR|N|C,0o600,dir_fd=dfd)
        try: _write_all(lfd,f"generation={number}\n".encode()); os.fsync(lfd); lst=os.fstat(lfd)
        finally: os.close(lfd)
        os.fsync(dfd); dst=os.fstat(dfd)
    finally: os.close(dfd)
    os.fsync(rootfd)
    return {"generation":number,"state":"active","directory":name,"dir_dev":dst.st_dev,
            "dir_ino":dst.st_ino,"lock_dev":lst.st_dev,"lock_ino":lst.st_ino}

def _bootstrap_registry(rootfd):
    gfd=os.open(GUARD,os.O_CREAT|os.O_EXCL|os.O_RDWR|N|C,0o600,dir_fd=rootfd)
    try: _write_all(gfd,b"namespace-guard\n"); os.fsync(gfd); gst=os.fstat(gfd)
    finally: os.close(gfd)
    row=_create_generation(rootfd,1)
    return seal_registry({"version":2,"revision":1,"guard_dev":gst.st_dev,"guard_ino":gst.st_ino,
                          "active_generation":1,"generations":[row]})

def _verify_guard(rootfd,registry):
    fd=os.open(GUARD,os.O_RDONLY|N|C,dir_fd=rootfd)
    try:
        st=os.fstat(fd)
        if (st.st_dev,st.st_ino)!=(registry["guard_dev"],registry["guard_ino"]): raise PermissionError("guard inode mismatch")
    finally: os.close(fd)

def read_authenticated_registry(rootfd,provider):
    envelope,raw=read_envelope(rootfd,ROOT_REGISTRY)
    registry=verify_envelope(envelope,provider.load_key(),provider.key_id); _verify_guard(rootfd,registry)
    return registry,envelope,raw

def _verify_generation(rootfd,row):
    dfd=os.open(row["directory"],os.O_RDONLY|D|N|C,dir_fd=rootfd)
    try:
        ds=os.fstat(dfd)
        if not stat.S_ISDIR(ds.st_mode) or (ds.st_dev,ds.st_ino)!=(row["dir_dev"],row["dir_ino"]): raise PermissionError("generation dir mismatch")
        lfd=os.open(LOCK,os.O_RDONLY|N|C,dir_fd=dfd)
        try:
            ls=os.fstat(lfd)
            if not stat.S_ISREG(ls.st_mode) or (ls.st_dev,ls.st_ino)!=(row["lock_dev"],row["lock_ino"]): raise PermissionError("generation lock mismatch")
        finally: os.close(lfd)
    finally: os.close(dfd)

def _validate_exact_next(current,candidate):
    if candidate["version"]!=current["version"] or candidate["revision"]!=current["revision"]+1: raise ValueError("not exact next revision")
    if (candidate["guard_dev"],candidate["guard_ino"])!=(current["guard_dev"],current["guard_ino"]): raise ValueError("guard mismatch")
    next_generation=current["active_generation"]+1
    if candidate["active_generation"]!=next_generation: raise ValueError("active generation mismatch")
    prior=[dict(row,state="retained" if row["state"]=="active" else row["state"]) for row in current["generations"]]
    added=[row for row in candidate["generations"] if row["generation"]==next_generation]
    if len(added)!=1 or added[0]["state"]!="active" or candidate["generations"]!=prior+added: raise ValueError("inventory not exact extension")
    return added[0]

def prepare_next(rootfd,provider):
    current,active_envelope,_=read_authenticated_registry(rootfd,provider)
    current_binding=active_envelope["witness_binding"]
    next_binding=dict(current_binding,raw_counter=current_binding["raw_counter"]+1)
    row=_create_generation(rootfd,current["active_generation"]+1)
    prior=[dict(x,state="retained" if x["state"]=="active" else x["state"]) for x in current["generations"]]
    candidate=seal_registry({"version":current["version"],"revision":current["revision"]+1,
        "guard_dev":current["guard_dev"],"guard_ino":current["guard_ino"],
        "active_generation":current["active_generation"]+1,"generations":prior+[row]})
    envelope=create_envelope(candidate,provider.load_key(),provider.key_id,next_binding)
    name=f"{TEMP_PREFIX}{next_binding['raw_counter']}"
    write_envelope(rootfd,name,envelope); os.fsync(rootfd)
    return name

def _acquire_guard(rootfd,provider):
    current,_,_=read_authenticated_registry(rootfd,provider)
    fd=os.open(GUARD,os.O_RDWR|N|C,dir_fd=rootfd); st=os.fstat(fd)
    if (st.st_dev,st.st_ino)!=(current["guard_dev"],current["guard_ino"]): os.close(fd); raise PermissionError("guard identity mismatch")
    fcntl.flock(fd,fcntl.LOCK_EX)
    try:
        locked,_,_=read_authenticated_registry(rootfd,provider); st=os.fstat(fd)
        if (st.st_dev,st.st_ino)!=(locked["guard_dev"],locked["guard_ino"]): raise PermissionError("guard changed during lock")
        return fd
    except BaseException:
        fcntl.flock(fd,fcntl.LOCK_UN); os.close(fd); raise

def recover_authenticated_registry(rootfd,provider,observed_nv_name,observed_raw_counter):
    guardfd=_acquire_guard(rootfd,provider)
    try:
        current,envelope,_=read_authenticated_registry(rootfd,provider); binding=envelope["witness_binding"]
        if observed_nv_name!=binding["nv_index_name"]: return "WITNESS_NAME_MISMATCH_FAIL_CLOSED"
        bound=binding["raw_counter"]
        if type(observed_raw_counter) is not int or not 0<=observed_raw_counter<(1<<64): return "WITNESS_VALUE_INVALID_FAIL_CLOSED"
        if observed_raw_counter==bound:
            next_name=f"{TEMP_PREFIX}{bound+1}"
            return "CURRENT_WITH_UNCOMMITTED_PREPARED_ORPHAN" if next_name in os.listdir(rootfd) else "CONSISTENT"
        if observed_raw_counter<bound: return "REGISTRY_AHEAD_OF_WITNESS_FAIL_CLOSED"
        if observed_raw_counter>bound+1: return "WITNESS_GAP_FAIL_CLOSED"
        candidate_name=f"{TEMP_PREFIX}{observed_raw_counter}"
        try: candidate_envelope,_=read_envelope(rootfd,candidate_name)
        except FileNotFoundError: return "WITNESS_AHEAD_PREPARED_MISSING_FAIL_CLOSED"
        try:
            candidate=verify_envelope(candidate_envelope,provider.load_key(),provider.key_id)
            candidate_binding=validate_witness_binding(candidate_envelope["witness_binding"])
            if (candidate_binding["nv_index_name"]!=observed_nv_name or
                candidate_binding["raw_counter"]!=observed_raw_counter or
                candidate_binding["counter_policy"]!=binding["counter_policy"]):
                return "PREPARED_WITNESS_BINDING_FAIL_CLOSED"
        except (ValueError,PermissionError,OSError): return "PREPARED_AUTHENTICATION_FAIL_CLOSED"
        try: row=_validate_exact_next(current,candidate); _verify_generation(rootfd,row)
        except (ValueError,PermissionError,OSError): return "PREPARED_IDENTITY_FAIL_CLOSED"
        os.replace(candidate_name,ROOT_REGISTRY,src_dir_fd=rootfd,dst_dir_fd=rootfd); os.fsync(rootfd)
        recovered,recovered_envelope,_=read_authenticated_registry(rootfd,provider)
        if recovered["revision"]!=current["revision"]+1 or recovered_envelope["witness_binding"]["raw_counter"]!=observed_raw_counter:
            return "POST_RECOVERY_BINDING_MISMATCH"
        return "COMMITTED_PREPARED_SNAPSHOT_COMPLETED"
    finally: fcntl.flock(guardfd,fcntl.LOCK_UN); os.close(guardfd)

class RegistryHmacAuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.root_tmp=tempfile.TemporaryDirectory(prefix="servo-registry-hmac-root-")
        self.key_tmp=tempfile.TemporaryDirectory(prefix="servo-registry-hmac-key-")
        self.addCleanup(self.root_tmp.cleanup); self.addCleanup(self.key_tmp.cleanup)
        self.root=os.open(self.root_tmp.name,os.O_RDONLY|D|C); self.addCleanup(os.close,self.root)
        self.provider=FileBackedTestKeyProvider(self.key_tmp.name)
        registry=_bootstrap_registry(self.root)
        binding={"nv_index_name":NV_NAME,"raw_counter":INITIAL_RAW_COUNTER,"counter_policy":"TPMA_NV_ORDERLY_CLEAR"}
        envelope=create_envelope(registry,self.provider.load_key(),self.provider.key_id,binding)
        write_envelope(self.root,ROOT_REGISTRY,envelope); os.fsync(self.root)

    def _active(self): return read_authenticated_registry(self.root,self.provider)

    def test_authenticated_round_trip_covers_key_and_witness_identity(self):
        registry,envelope,raw=self._active()
        self.assertEqual(registry["revision"],1); self.assertEqual(envelope["witness_binding"]["raw_counter"],INITIAL_RAW_COUNTER)
        self.assertEqual(envelope["witness_binding"]["nv_index_name"],NV_NAME)
        self.assertEqual(verify_envelope(parse_canonical_json(raw),self.provider.load_key(),self.provider.key_id),registry)
        self.assertNotEqual(os.path.commonpath([self.root_tmp.name,self.provider.path]),self.root_tmp.name)
        self.assertEqual(envelope["algorithm"],ALGORITHM)

    def test_same_revision_content_tamper_resealing_plain_sha_fails_hmac(self):
        current,envelope,_=self._active(); body={k:v for k,v in current.items() if k!="sha256"}
        body["guard_ino"]+=1
        write_envelope(self.root,ROOT_REGISTRY,dict(envelope,registry=seal_registry(body)),exclusive=False)
        with self.assertRaises(PermissionError): self._active()

    def test_witness_binding_name_or_counter_tamper_fails_hmac(self):
        _,envelope,_=self._active()
        for binding in (dict(envelope["witness_binding"],nv_index_name="000b"+"b"*64),
                        dict(envelope["witness_binding"],raw_counter=INITIAL_RAW_COUNTER+1)):
            with self.assertRaises(PermissionError):
                verify_envelope(dict(envelope,witness_binding=binding),self.provider.load_key(),self.provider.key_id)

    def test_prepared_snapshot_is_only_promoted_for_exact_external_witness_step(self):
        prepared=prepare_next(self.root,self.provider)
        self.assertEqual(recover_authenticated_registry(self.root,self.provider,NV_NAME,INITIAL_RAW_COUNTER),
                         "CURRENT_WITH_UNCOMMITTED_PREPARED_ORPHAN")
        self.assertEqual(recover_authenticated_registry(self.root,self.provider,NV_NAME,INITIAL_RAW_COUNTER+1),
                         "COMMITTED_PREPARED_SNAPSHOT_COMPLETED")
        registry,envelope,_=self._active()
        self.assertEqual((registry["revision"],registry["active_generation"]),(2,2))
        self.assertEqual(envelope["witness_binding"]["raw_counter"],INITIAL_RAW_COUNTER+1)
        self.assertFalse(os.path.exists(os.path.join(self.root_tmp.name,prepared)))

    def test_prepared_snapshot_tamper_after_witness_increment_fails_closed(self):
        prepared=prepare_next(self.root,self.provider); original,_=read_envelope(self.root,prepared)
        body={k:v for k,v in original["registry"].items() if k!="sha256"}; body["generations"][-1]["lock_ino"]+=123
        write_envelope(self.root,prepared,dict(original,registry=seal_registry(body)),exclusive=False)
        self.assertEqual(recover_authenticated_registry(self.root,self.provider,NV_NAME,INITIAL_RAW_COUNTER+1),
                         "PREPARED_AUTHENTICATION_FAIL_CLOSED")
        current,_,_=self._active(); self.assertEqual(current["revision"],1)
        self.assertTrue(os.path.exists(os.path.join(self.root_tmp.name,prepared)))

    def test_valid_old_authenticated_snapshot_replay_is_stopped_by_witness(self):
        _,_,old_raw=self._active(); prepare_next(self.root,self.provider)
        self.assertEqual(recover_authenticated_registry(self.root,self.provider,NV_NAME,INITIAL_RAW_COUNTER+1),
                         "COMMITTED_PREPARED_SNAPSHOT_COMPLETED")
        fd=os.open(ROOT_REGISTRY,os.O_WRONLY|N|C,dir_fd=self.root)
        try: os.ftruncate(fd,0); _write_all(fd,old_raw); os.fsync(fd)
        finally: os.close(fd)
        old,_,_=self._active(); self.assertEqual(old["revision"],1)
        self.assertEqual(recover_authenticated_registry(self.root,self.provider,NV_NAME,INITIAL_RAW_COUNTER+1),
                         "WITNESS_AHEAD_PREPARED_MISSING_FAIL_CLOSED")

    def test_wrong_nv_index_name_or_counter_gap_fails_closed(self):
        wrong="000b"+"b"*64
        self.assertEqual(recover_authenticated_registry(self.root,self.provider,wrong,INITIAL_RAW_COUNTER),
                         "WITNESS_NAME_MISMATCH_FAIL_CLOSED")
        self.assertEqual(recover_authenticated_registry(self.root,self.provider,NV_NAME,INITIAL_RAW_COUNTER+2),
                         "WITNESS_GAP_FAIL_CLOSED")

    def test_wrong_key_id_secret_algorithm_or_missing_tag_fails_closed(self):
        _,envelope,_=self._active()
        with self.assertRaises(PermissionError): verify_envelope(envelope,self.provider.load_key(),"other-key-name")
        with self.assertRaises(PermissionError): verify_envelope(envelope,b"x"*32,self.provider.key_id)
        with self.assertRaises(ValueError): verify_envelope(dict(envelope,algorithm="HMAC-SHA-512"),self.provider.load_key(),self.provider.key_id)
        missing=dict(envelope); missing.pop("tag")
        with self.assertRaises(ValueError): verify_envelope(missing,self.provider.load_key(),self.provider.key_id)

    def test_duplicate_json_keys_noncanonical_bytes_and_nonstandard_constants_rejected(self):
        _,_,raw=self._active(); needle=b'"key_id":"'+self.provider.key_id.encode()+b'"'
        duplicate=raw.replace(needle,needle+b',"key_id":"'+self.provider.key_id.encode()+b'"',1)
        for payload in (duplicate,raw+b" ",b'{"a":NaN}'):
            with self.assertRaises(ValueError): parse_canonical_json(payload)

    def test_key_file_path_replacement_fails_inode_anchor(self):
        old=self.provider.path+".saved"; os.replace(self.provider.path,old)
        fd=os.open(self.provider.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|C,0o600)
        try: _write_all(fd,b"z"*32)
        finally: os.close(fd)
        with self.assertRaises(PermissionError): self.provider.load_key()

    def test_hmac_sequence_chunking_matches_single_message_hmac(self):
        key=self.provider.load_key()
        data=DOMAIN+canonical_json({"test":"large-registry"})+(b"generation-entry/"*12000)
        one=hmac.new(key,data,hashlib.sha256).digest(); streamed=hmac.new(key,digestmod=hashlib.sha256); sizes=[]
        for offset in range(0,len(data),1024):
            block=data[offset:offset+1024]; streamed.update(block); sizes.append(len(block))
        self.assertGreater(len(sizes),100); self.assertTrue(all(0<size<=1024 for size in sizes))
        self.assertEqual(streamed.digest(),one)

if __name__=="__main__": unittest.main(verbosity=2)
