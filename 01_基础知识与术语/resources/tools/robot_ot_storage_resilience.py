#!/usr/bin/env python3
"""Bounded SQLite/WAL storage resilience tests for synthetic robot OT data."""
from __future__ import annotations
import hashlib, json, shutil, sqlite3, tempfile, time
from pathlib import Path

def connect(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    c=sqlite3.connect(str(path), timeout=2.0, isolation_level=None)
    c.execute("PRAGMA busy_timeout=2000")
    c.execute("PRAGMA foreign_keys=ON")
    mode=c.execute("PRAGMA journal_mode=WAL").fetchone()[0]
    if str(mode).lower()!="wal":
        c.close()
        raise RuntimeError(f"WAL unavailable: {mode}")
    c.execute("PRAGMA synchronous=FULL")
    c.execute("PRAGMA wal_autocheckpoint=0")
    return c

def integrity(c):
    try:
        rows=[str(r[0]) for r in c.execute("PRAGMA integrity_check")]
        return {"ok": rows==["ok"], "messages": rows}
    except sqlite3.DatabaseError as e:
        return {"ok":False,"messages":[f"{type(e).__name__}: {e}"]}

def sha256(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    return h.hexdigest()

def capacity_probe(path, max_pages=20, payload_bytes=4096, max_rows=256):
    """Use SQLite's bounded page cap; never fill or resize the host filesystem."""
    if not 8<=max_pages<=256 or not 256<=payload_bytes<=16384 or not 1<=max_rows<=4096:
        raise ValueError("capacity probe limits are outside the safe test bounds")
    c=connect(Path(path))
    try:
        c.execute("CREATE TABLE capacity_probe(id INTEGER PRIMARY KEY,payload BLOB NOT NULL)")
        initial=int(c.execute("PRAGMA page_count").fetchone()[0])
        limit=int(c.execute(f"PRAGMA max_page_count={int(max_pages)}").fetchone()[0])
        inserted=0; full=False; error=None
        for _ in range(max_rows):
            try:
                c.execute("INSERT INTO capacity_probe(payload) VALUES (?)",(b"R"*payload_bytes,))
                inserted+=1
            except sqlite3.OperationalError as e:
                code=getattr(e,"sqlite_errorcode",None)
                full=isinstance(code,int) and (code & 0xFF)==sqlite3.SQLITE_FULL
                error=f"{type(e).__name__}: {e}"
                break
        pages=int(c.execute("PRAGMA page_count").fetchone()[0])
        rows=int(c.execute("SELECT COUNT(*) FROM capacity_probe").fetchone()[0])
        return {"mechanism":"PRAGMA max_page_count on disposable SQLite DB",
                "max_page_count_requested":max_pages,"max_page_count_applied":limit,
                "initial_page_count":initial,"final_page_count":pages,"payload_bytes":payload_bytes,
                "inserted_rows":inserted,"row_count_after_full":rows,"sqlite_full_observed":full,
                "error":error,"integrity_check":integrity(c),"host_disk_fill_attempted":False}
    finally: c.close()

def checkpoint_probe(path):
    """Pin an old read snapshot, observe PASSIVE checkpoint, then release and TRUNCATE."""
    db=Path(path); w=connect(db); r=None
    try:
        w.execute("CREATE TABLE checkpoint_probe(id INTEGER PRIMARY KEY,value TEXT NOT NULL)")
        for i in range(12): w.execute("INSERT INTO checkpoint_probe(value) VALUES (?)",(f"seed-{i}",))
        r=sqlite3.connect(str(db),timeout=1.0,isolation_level=None)
        r.execute("PRAGMA busy_timeout=1000"); r.execute("BEGIN")
        snapshot=int(r.execute("SELECT COUNT(*) FROM checkpoint_probe").fetchone()[0])
        for i in range(64): w.execute("INSERT INTO checkpoint_probe(value) VALUES (?)",(f"append-{i}",))
        wal=Path(str(db)+"-wal"); before=wal.stat().st_size if wal.exists() else 0
        passive=tuple(int(x) for x in w.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone())
        r.execute("ROLLBACK"); r.close(); r=None
        trunc=tuple(int(x) for x in w.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone())
        after=wal.stat().st_size if wal.exists() else 0
        count=int(w.execute("SELECT COUNT(*) FROM checkpoint_probe").fetchone()[0])
        return {"reader_snapshot_rows":snapshot,"rows_after_append":count,
                "passive_result_busy_log_checkpointed":list(passive),
                "passive_log_frames":passive[1],"passive_checkpointed_frames":passive[2],
                "reader_held_during_passive":True,"reader_released_before_truncate":True,
                "truncate_result_busy_log_checkpointed":list(trunc),
                "wal_bytes_before_checkpoint":before,"wal_bytes_after_truncate":after,
                "truncate_completed_without_busy":trunc[0]==0,"wal_file_truncated_to_zero":after==0,
                "integrity_check":integrity(w),
                "checkpoint_metrics_semantics":["busy","log_frames","checkpointed_frames"]}
    finally:
        if r is not None:
            try:r.execute("ROLLBACK")
            except sqlite3.DatabaseError:pass
            r.close()
        w.close()

def backup_probe(source_path, backup_path, corrupt_path, restore_path):
    """Backup via sqlite3.Connection.backup; corrupt only a copy; restore known-good source."""
    src=connect(Path(source_path))
    try:
        src.execute("CREATE TABLE evidence(id INTEGER PRIMARY KEY,event_id TEXT UNIQUE,payload TEXT NOT NULL)")
        for i in range(50):
            src.execute("INSERT INTO evidence(event_id,payload) VALUES (?,?)",
                (f"synthetic-{i:04d}",json.dumps({"sample":i,"origin":"SYNTHETIC"},sort_keys=True)))
        dst=sqlite3.connect(str(backup_path),isolation_level=None)
        try: src.backup(dst)
        finally: dst.close()
    finally: src.close()
    b=sqlite3.connect(str(backup_path),isolation_level=None)
    try:
        backup_check=integrity(b); backup_rows=int(b.execute("SELECT COUNT(*) FROM evidence").fetchone()[0])
    finally:b.close()
    hash_before=sha256(backup_path)
    shutil.copy2(backup_path,corrupt_path)
    # Damage the 16-byte SQLite magic header in a separate disposable copy only.
    with Path(corrupt_path).open("r+b") as f:
        f.seek(0); f.write(b"X"*16); f.flush()
    bad=sqlite3.connect(str(corrupt_path),isolation_level=None)
    try:
        bad_check=integrity(bad); corruption_detected=not bad_check["ok"]
        corruption_error="; ".join(bad_check["messages"]) if corruption_detected else None
    finally:bad.close()
    restore=sqlite3.connect(str(restore_path),isolation_level=None)
    good=sqlite3.connect(str(backup_path),isolation_level=None)
    try:good.backup(restore)
    finally:restore.close(); good.close()
    restored=sqlite3.connect(str(restore_path),isolation_level=None)
    try:
        restore_check=integrity(restored)
        restore_rows=int(restored.execute("SELECT COUNT(*) FROM evidence").fetchone()[0])
        sample=[x[0] for x in restored.execute("SELECT event_id FROM evidence ORDER BY id LIMIT 3")]
    finally:restored.close()
    hash_after=sha256(backup_path)
    return {"backup_api":"sqlite3.Connection.backup","source_rows":50,"backup_rows":backup_rows,
            "backup_integrity_check":backup_check,"backup_sha256_before_restore":hash_before,
            "backup_sha256_after_restore":hash_after,"backup_unchanged":hash_before==hash_after,
            "corruption_injected_into_copy_only":True,
            "corruption_method":"overwrite SQLite 16-byte magic header in disposable copy",
            "corruption_detected":corruption_detected,"corruption_error":corruption_error,
            "restore_rows":restore_rows,"restore_integrity_check":restore_check,
            "restored_sample_event_ids":sample,
            "restore_matches_backup":restore_rows==backup_rows and restore_check["ok"]}

def run_demo(output_path):
    output=Path(output_path); output.parent.mkdir(parents=True,exist_ok=True); started=time.time()
    with tempfile.TemporaryDirectory(prefix="robot-ot-storage-56-169-") as tmp:
        root=Path(tmp)
        cap=capacity_probe(root/"capacity.sqlite")
        chk=checkpoint_probe(root/"checkpoint.sqlite")
        bkp=backup_probe(root/"source.sqlite",root/"backup.sqlite",root/"corrupt-copy.sqlite",root/"restored.sqlite")
        assertions={
            "sqlite_full_reached_with_bounded_page_limit":cap["sqlite_full_observed"],
            "capacity_probe_integrity_preserved":cap["integrity_check"]["ok"],
            "no_host_disk_fill_attempted":not cap["host_disk_fill_attempted"],
            "passive_checkpoint_recorded":len(chk["passive_result_busy_log_checkpointed"])==3,
            "truncate_checkpoint_completed":chk["truncate_completed_without_busy"],
            "wal_truncated_after_reader_release":chk["wal_file_truncated_to_zero"],
            "checkpoint_database_integrity_preserved":chk["integrity_check"]["ok"],
            "online_backup_integrity_ok":bkp["backup_integrity_check"]["ok"],
            "corrupt_copy_detected":bkp["corruption_detected"],
            "backup_remained_unchanged":bkp["backup_unchanged"],
            "restore_matches_verified_backup":bkp["restore_matches_backup"]}
        report={"schema_version":"1.0","task_id":"56.169","generated_at_epoch":started,
            "data_origin":"SYNTHETIC","evidence_class":"synthetic",
            "scope":"local disposable SQLite databases; process-local software checks",
            "host_disk_fill_attempted":False,"network_calls":0,"control_write_count":0,
            "production_storage_claim":False,"physical_power_loss_test":False,
            "capacity":cap,"checkpoint":chk,"backup_corruption_restore":bkp,
            "assertions":assertions,"all_expected_behaviors_observed":all(assertions.values()),
            "limitations":[
             "PRAGMA max_page_count exercises SQLite SQLITE_FULL in a disposable DB; it is not filesystem ENOSPC, inode exhaustion, quota, container-volume or device-level failure.",
             "WAL checkpoint is a local synthetic observation, not a production latency or storage-I/O benchmark.",
             "Corruption damages only a copy's SQLite header; it does not model arbitrary page corruption, media bit rot or controller failure.",
             "Local online backup does not test off-host copies, immutable retention, encryption, keys or disaster recovery.",
             "No OTel Collector, bbolt file_storage, broker, network, robot, servo cycle or functional-safety function is exercised."]}
    output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return report
