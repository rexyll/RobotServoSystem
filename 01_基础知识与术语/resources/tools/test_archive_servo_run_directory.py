import hashlib, json, os, tempfile, unittest
from pathlib import Path
from archive_servo_run_directory import archive_run

class ArchiveRunTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name); self.root=self.base/"runs"; self.run=self.root/"run-1"
        for d in ("input","checkpoint","output","logs","metadata"): (self.run/d).mkdir(parents=True,exist_ok=True)
        cp=self.run/"checkpoint/bootstrap-checkpoint.json"
        cp.write_text(json.dumps({"status":"COMPLETED"}))
        input_bytes=b'{"x":1}'
        (self.run/"input/case.json").write_bytes(input_bytes)
        (self.run/"logs/stdout.log").write_text("ok")
        (self.run/"logs/stderr.log").write_text("")
        (self.run/"metadata/run.json").write_text(json.dumps({
          "format":"servo-run-directory-manifest","version":1,"run_directory_id":"run-1",
          "input_json_sha256":hashlib.sha256(input_bytes).hexdigest()}))
        (self.run/"output/result.json").write_text(json.dumps({
          "checkpointing":{"status":"COMPLETED","checkpoint_path":str(cp.resolve())}}))
        (self.run/"checkpoint/bootstrap-checkpoint.json.lock").write_text("")
        self.archive=self.base/"archives"; self.restore=self.base/"restores"
    def go(self): return archive_run(self.run,self.archive,self.restore)
    def test_archive_and_restore_are_byte_verified_and_source_unchanged(self):
        before={p.relative_to(self.run).as_posix():p.read_bytes() for p in self.run.rglob("*") if p.is_file()}
        result=self.go()
        self.assertEqual(result["restore_rehearsal"],"BYTE_IDENTICAL_PATH_RELOCATION_REQUIRED")
        self.assertFalse(result["source_mutated"])
        after={p.relative_to(self.run).as_posix():p.read_bytes() for p in self.run.rglob("*") if p.is_file()}
        self.assertEqual(before,after)
        self.assertEqual((self.restore/"run-1/output/result.json").read_bytes(),before["output/result.json"])
    def test_refuses_held_lock(self):
        import fcntl
        path=self.run/"checkpoint/bootstrap-checkpoint.json.lock"
        with path.open("r") as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            try:
                with self.assertRaises(RuntimeError): self.go()
            finally: fcntl.flock(f,fcntl.LOCK_UN)
    def test_refuses_missing_lock_sidecar(self):
        (self.run/"checkpoint/bootstrap-checkpoint.json.lock").unlink()
        with self.assertRaises(ValueError): self.go()
    def test_refuses_incomplete_checkpoint(self):
        (self.run/"checkpoint/bootstrap-checkpoint.json").write_text('{"status":"IN_PROGRESS"}')
        with self.assertRaises(ValueError): self.go()
    def test_refuses_output_checkpoint_path_mismatch(self):
        p=self.run/"output/result.json"; d=json.loads(p.read_text()); d["checkpointing"]["checkpoint_path"]="/elsewhere"
        p.write_text(json.dumps(d))
        with self.assertRaises(ValueError): self.go()
    def test_refuses_symlinked_file(self):
        (self.run/"logs/linked.log").symlink_to(self.run/"logs/stdout.log")
        with self.assertRaises(ValueError): self.go()
    def test_refuses_archive_collision(self):
        self.archive.mkdir(); (self.archive/"run-1.tar").write_text("occupied")
        with self.assertRaises(FileExistsError): self.go()

if __name__=="__main__": unittest.main()
