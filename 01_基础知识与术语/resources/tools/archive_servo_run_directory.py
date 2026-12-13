#!/usr/bin/env python3
"""Create and verify a read-only archive of one completed servo run directory.

The source is never modified. An existing lock sidecar must be present and an
exclusive non-blocking flock is held for the entire snapshot operation.
"""
from __future__ import annotations
import argparse, hashlib, json, os, stat, tarfile, tempfile
from pathlib import Path, PurePosixPath
try:
    import fcntl
except ImportError:
    fcntl = None

MANIFEST = "metadata/run.json"
CHECKPOINT = "checkpoint/bootstrap-checkpoint.json"
OUTPUT = "output/result.json"
LOCK = "checkpoint/bootstrap-checkpoint.json.lock"

def sha256(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024), b""): h.update(block)
    return h.hexdigest()

def safe_files(root):
    result=[]
    for base, dirs, files in os.walk(root, followlinks=False):
        basep=Path(base)
        for name in list(dirs):
            p=basep/name
            if p.is_symlink(): raise ValueError(f"symlink directory rejected: {p.relative_to(root)}")
            if not p.is_dir(): raise ValueError(f"non-directory entry rejected: {p.relative_to(root)}")
        for name in files:
            p=basep/name
            st=p.lstat()
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                raise ValueError(f"non-regular or multiply-linked file rejected: {p.relative_to(root)}")
            result.append(p)
    return sorted(result, key=lambda p:p.relative_to(root).as_posix())

def completed_evidence(root):
    def read(rel):
        p=root/rel
        if p.is_symlink() or not p.is_file(): raise ValueError(f"required regular file missing: {rel}")
        return json.loads(p.read_text(encoding="utf-8"))
    manifest=read(MANIFEST); checkpoint=read(CHECKPOINT); output=read(OUTPUT)
    if manifest.get("format")!="servo-run-directory-manifest" or manifest.get("version")!=1:
        raise ValueError("unsupported run manifest")
    if manifest.get("run_directory_id")!=root.name: raise ValueError("manifest run id mismatch")
    input_path=root/"input/case.json"
    if input_path.is_symlink() or not input_path.is_file(): raise ValueError("input case file missing or unsafe")
    if manifest.get("input_json_sha256") != sha256(input_path):
        raise ValueError("manifest input_json_sha256 mismatch")
    if checkpoint.get("status")!="COMPLETED": raise ValueError("checkpoint is not COMPLETED")
    cp=output.get("checkpointing")
    if not isinstance(cp,dict) or cp.get("status")!="COMPLETED":
        raise ValueError("output is not COMPLETED")
    if cp.get("checkpoint_path")!=str((root/CHECKPOINT).resolve()):
        raise ValueError("output checkpoint_path does not match source checkpoint")
    return manifest

def verify_tar(archive, expected):
    with tarfile.open(archive,"r:") as tf:
        members=tf.getmembers()
        names=[]
        for m in members:
            p=PurePosixPath(m.name)
            if p.is_absolute() or ".." in p.parts or not m.isfile():
                raise ValueError(f"unsafe archive member: {m.name}")
            names.append(m.name)
        if sorted(names)!=sorted(expected): raise ValueError("archive member list mismatch")
        for m in members:
            src=tf.extractfile(m)
            h=hashlib.sha256()
            for b in iter(lambda:src.read(1024*1024),b""): h.update(b)
            if h.hexdigest()!=expected[m.name]["sha256"]: raise ValueError(f"hash mismatch: {m.name}")

def archive_run(run_dir, archive_root, restore_root):
    if fcntl is None: raise RuntimeError("flock unsupported; fail closed")
    raw_root=run_dir.expanduser()
    if raw_root.is_symlink(): raise ValueError("run_dir symlink is not accepted")
    root=raw_root.resolve(strict=True)
    if not root.is_dir(): raise ValueError("run_dir must be a real directory")
    archive_root=archive_root.expanduser().resolve()
    restore_root=restore_root.expanduser().resolve()
    if archive_root==root or root in archive_root.parents or archive_root in root.parents:
        raise ValueError("archive root must be outside source run directory")
    if restore_root==root or root in restore_root.parents or restore_root in root.parents:
        raise ValueError("restore root must be outside source run directory")
    lock_path=root/LOCK
    if lock_path.is_symlink() or not lock_path.is_file():
        raise ValueError("existing regular lock sidecar required")
    fd=os.open(str(lock_path),os.O_RDONLY|getattr(os,"O_NOFOLLOW",0))
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1: raise ValueError("unsafe lock sidecar")
        try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError("run lock is held; archive refused")
        completed_evidence(root)
        files=safe_files(root)
        entries={}
        for p in files:
            rel=p.relative_to(root).as_posix()
            entries[rel]={"size_bytes":p.stat().st_size,"sha256":sha256(p)}
        archive_root.mkdir(parents=True,exist_ok=True)
        restore_root.mkdir(parents=True,exist_ok=True)
        archive=root.name+".tar"
        target=archive_root/archive
        sidecar=archive_root/(archive+".manifest.json")
        if target.exists() or sidecar.exists(): raise FileExistsError("archive destination collision")
        fd_tmp,tmp_name=tempfile.mkstemp(prefix=".servo-archive-",dir=archive_root)
        os.close(fd_tmp)
        try:
            with tarfile.open(tmp_name,"w",format=tarfile.PAX_FORMAT) as tf:
                for p in files:
                    info=tf.gettarinfo(str(p),arcname=p.relative_to(root).as_posix())
                    info.uid=info.gid=0; info.uname=info.gname=""; info.mtime=0
                    with p.open("rb") as stream: tf.addfile(info,stream)
            verify_tar(Path(tmp_name),entries)
            os.replace(tmp_name,target)
        finally:
            if os.path.exists(tmp_name): os.unlink(tmp_name)
        metadata={"format":"servo-run-archive-manifest","version":1,
                  "source_run_directory_id":root.name,"archive_file":archive,
                  "archive_sha256":sha256(target),"files":entries,
                  "file_count":len(entries),"source_mutated":False,
                  "restore_rehearsal":"not_started"}
        side_tmp=sidecar.with_name(sidecar.name+".tmp")
        side_tmp.write_text(json.dumps(metadata,indent=2,sort_keys=True)+"\\n",encoding="utf-8")
        os.replace(side_tmp,sidecar)
        verify_tar(target,entries)
        restore=restore_root/root.name
        if restore.exists(): raise FileExistsError(f"restore destination exists: {restore}")
        staging=Path(tempfile.mkdtemp(prefix=".servo-restore-",dir=restore_root))
        try:
            with tarfile.open(target,"r:") as tf:
                for m in tf.getmembers():
                    dest=(staging/PurePosixPath(m.name)).resolve()
                    if staging.resolve() not in dest.parents: raise ValueError("restore path traversal")
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    src=tf.extractfile(m)
                    with dest.open("xb") as out:
                        for block in iter(lambda:src.read(1024*1024),b""): out.write(block)
            restored={p.relative_to(staging).as_posix():{"size_bytes":p.stat().st_size,"sha256":sha256(p)}
                      for p in safe_files(staging)}
            if restored!=entries: raise ValueError("restored file inventory/hash mismatch")
            # The output embeds the original absolute checkpoint path; no path rewrite is performed.
            metadata["restore_rehearsal"]="BYTE_IDENTICAL_PATH_RELOCATION_REQUIRED"
            metadata["restore_destination"]=str(restore)
            metadata["restore_files_verified"]=len(restored)
            os.replace(staging,restore)
        except Exception:
            import shutil; shutil.rmtree(staging,ignore_errors=True); raise
        side_tmp.write_text(json.dumps(metadata,indent=2,sort_keys=True)+"\\n",encoding="utf-8")
        os.replace(side_tmp,sidecar)
        return {"archive":str(target),"archive_manifest":str(sidecar),
                "restore_destination":str(restore),"file_count":len(entries),
                "archive_sha256":metadata["archive_sha256"],
                "restore_rehearsal":metadata["restore_rehearsal"],"source_mutated":False}
    finally:
        try: fcntl.flock(fd,fcntl.LOCK_UN)
        finally: os.close(fd)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-dir",type=Path,required=True)
    p.add_argument("--archive-root",type=Path,required=True)
    p.add_argument("--restore-root",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(archive_run(a.run_dir,a.archive_root,a.restore_root),indent=2,sort_keys=True))
if __name__=="__main__": main()
