#!/usr/bin/env python3
"""Create a separately relocated copy of a restored servo run directory.

Only output.checkpointing.checkpoint_path is rewritten. The source and the
byte-identical restore rehearsal are never modified. Checkpoint v2 integrity
is verified with the producer's canonical JSON SHA-256 convention.
"""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, stat, tempfile
from pathlib import Path, PurePosixPath
try:
    import fcntl
except ImportError:
    fcntl = None

MANIFEST="metadata/run.json"
INPUT="input/case.json"
CHECKPOINT="checkpoint/bootstrap-checkpoint.json"
OUTPUT="output/result.json"
LOCK="checkpoint/bootstrap-checkpoint.json.lock"

def canonical_sha256(value):
    payload=json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()

def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()

def safe_inventory(root):
    entries={}
    for base,dirs,files in os.walk(root,followlinks=False):
        basep=Path(base)
        for name in dirs:
            p=basep/name
            if p.is_symlink() or not p.is_dir():
                raise ValueError(f"unsafe directory entry: {p.relative_to(root)}")
        for name in files:
            p=basep/name
            st=p.lstat()
            if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
                raise ValueError(f"unsafe file entry: {p.relative_to(root)}")
            rel=p.relative_to(root).as_posix()
            entries[rel]={"size_bytes":st.st_size,"sha256":sha256_bytes(p.read_bytes())}
    return dict(sorted(entries.items()))

def validate_run(root, expected_checkpoint_path, expected_run_id=None):
    def read(rel):
        p=root/rel
        if p.is_symlink() or not p.is_file(): raise ValueError(f"required file missing or unsafe: {rel}")
        return json.loads(p.read_text(encoding="utf-8"))
    manifest=read(MANIFEST); case_path=root/INPUT
    if manifest.get("format")!="servo-run-directory-manifest" or manifest.get("version")!=1:
        raise ValueError("unsupported run manifest")
    if manifest.get("run_directory_id")!=(expected_run_id or root.name): raise ValueError("run id does not match expected directory identity")
    if sha256_bytes(case_path.read_bytes())!=manifest.get("input_json_sha256"):
        raise ValueError("input digest does not match run manifest")
    checkpoint=read(CHECKPOINT)
    if checkpoint.get("format")!="servo-motor-thermal-bootstrap-checkpoint" or checkpoint.get("format_version")!=2:
        raise ValueError("unsupported checkpoint format")
    if checkpoint.get("status")!="COMPLETED": raise ValueError("checkpoint is not COMPLETED")
    integrity=checkpoint.get("integrity_sha256")
    payload=dict(checkpoint); payload.pop("integrity_sha256",None)
    if not isinstance(integrity,str) or integrity!=canonical_sha256(payload):
        raise ValueError("checkpoint integrity_sha256 mismatch")
    output=read(OUTPUT); cp=output.get("checkpointing")
    if not isinstance(cp,dict) or cp.get("status")!="COMPLETED":
        raise ValueError("output checkpoint status is not COMPLETED")
    if cp.get("checkpoint_path")!=str(expected_checkpoint_path):
        raise ValueError("output checkpoint_path mismatch")
    return manifest,checkpoint,output

def relocate_run(restored_dir,target_root):
    if fcntl is None: raise RuntimeError("flock unsupported; fail closed")
    raw=restored_dir.expanduser()
    if raw.is_symlink(): raise ValueError("restored directory symlink is not accepted")
    source=raw.resolve(strict=True)
    if not source.is_dir(): raise ValueError("restored_dir must be a directory")
    target_root=target_root.expanduser().resolve()
    if target_root==source or source in target_root.parents or target_root in source.parents:
        raise ValueError("target root must be separate from source tree")
    lock=source/LOCK
    if lock.is_symlink() or not lock.is_file(): raise ValueError("existing regular lock sidecar required")
    fd=os.open(str(lock),os.O_RDONLY|getattr(os,"O_NOFOLLOW",0))
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1: raise ValueError("unsafe lock sidecar")
        try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError("restored run is locked; relocation refused")
        source_inventory=safe_inventory(source)
        archived_output=json.loads((source/OUTPUT).read_text(encoding="utf-8"))
        archived_cp=archived_output.get("checkpointing",{}).get("checkpoint_path")
        if not isinstance(archived_cp,str) or not Path(archived_cp).is_absolute():
            raise ValueError("archived output must contain an absolute checkpoint_path")
        archived_cp_path=Path(archived_cp)
        if archived_cp_path.parts[-3:]!=(source.name,"checkpoint","bootstrap-checkpoint.json"):
            raise ValueError("archived checkpoint_path does not identify this run's canonical checkpoint location")
        manifest,checkpoint,output=validate_run(source,archived_cp_path)
        target_root.mkdir(parents=True,exist_ok=True)
        target=target_root/source.name
        record_path=target_root/(source.name+".relocation.json")
        if target.exists() or target.is_symlink(): raise FileExistsError(f"target exists: {target}")
        if record_path.exists() or record_path.is_symlink(): raise FileExistsError(f"relocation record exists: {record_path}")
        staging=Path(tempfile.mkdtemp(prefix=".servo-relocate-",dir=target_root))
        try:
            for rel in source_inventory:
                src=source/PurePosixPath(rel)
                dest=staging/PurePosixPath(rel)
                dest.parent.mkdir(parents=True,exist_ok=True)
                flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0)
                out_fd=os.open(str(dest),flags,0o600)
                try:
                    with src.open("rb") as stream:
                        for block in iter(lambda:stream.read(1024*1024),b""):
                            view=memoryview(block)
                            while view:
                                n=os.write(out_fd,view)
                                if n<=0: raise OSError("no progress writing relocated file")
                                view=view[n:]
                    os.fsync(out_fd)
                finally: os.close(out_fd)
            relocated_checkpoint=staging/CHECKPOINT
            relocated_output=staging/OUTPUT
            data=json.loads(relocated_output.read_text(encoding="utf-8"))
            data["checkpointing"]["checkpoint_path"]=str((target/CHECKPOINT).resolve())
            rendered=(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode("utf-8")
            relocated_output.write_bytes(rendered)
            # Validate the new output reference and the unchanged checkpoint integrity.
            _,new_checkpoint,new_output=validate_run(staging, (target/CHECKPOINT).resolve(), expected_run_id=manifest["run_directory_id"])
            if new_checkpoint!=checkpoint: raise ValueError("checkpoint bytes/semantics changed during relocation")
            if new_output["checkpointing"]["checkpoint_path"]!=str((target/CHECKPOINT).resolve()):
                raise ValueError("relocated output path validation failed")
            relocated_inventory=safe_inventory(staging)
            os.replace(staging,target)
        except Exception:
            shutil.rmtree(staging,ignore_errors=True)
            raise
        record={
          "format":"servo-run-relocation-record","version":1,
          "source_restore_directory":str(source),"relocated_run_directory":str(target),
          "run_directory_id":manifest["run_directory_id"],
          "original_checkpoint_path":str(archived_cp_path),
          "relocated_checkpoint_path":str((target/CHECKPOINT).resolve()),
          "input_json_sha256":manifest["input_json_sha256"],
          "checkpoint_integrity_sha256":checkpoint["integrity_sha256"],
          "source_inventory_sha256":canonical_sha256(source_inventory),
          "relocated_inventory_sha256":canonical_sha256(relocated_inventory),
          "output_checkpoint_path_rewritten":True,
          "checkpoint_payload_modified":False,
          "source_mutated":False,
          "validation_status":"PATH_REMAP_AND_EVIDENCE_VALIDATED",
          "production_resume_validated":False
        }
        tmp=record_path.with_name(record_path.name+".tmp")
        tmp.write_text(json.dumps(record,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
        os.replace(tmp,record_path)
        return {"relocated_run_directory":str(target),"relocation_record":str(record_path),
                "validation_status":record["validation_status"],"source_mutated":False,
                "checkpoint_payload_modified":False,"production_resume_validated":False}
    finally:
        try: fcntl.flock(fd,fcntl.LOCK_UN)
        finally: os.close(fd)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--restored-dir",type=Path,required=True)
    p.add_argument("--target-root",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(relocate_run(a.restored_dir,a.target_root),ensure_ascii=False,indent=2,sort_keys=True))
if __name__=="__main__": main()
