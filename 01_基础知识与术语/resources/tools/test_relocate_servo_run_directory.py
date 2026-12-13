import hashlib,json,tempfile,unittest
from pathlib import Path
from relocate_servo_run_directory import canonical_sha256,relocate_run

class RelocateRunTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
  self.base=Path(self.tmp.name); self.source=self.base/"restore"/"run-1"
  for d in ("input","checkpoint","output","logs","metadata"): (self.source/d).mkdir(parents=True,exist_ok=True)
  inp=b'{"case_id":"case-1"}'; (self.source/"input/case.json").write_bytes(inp)
  (self.source/"metadata/run.json").write_text(json.dumps({"format":"servo-run-directory-manifest","version":1,"run_directory_id":"run-1","input_json_sha256":hashlib.sha256(inp).hexdigest()}))
  cp={"format":"servo-motor-thermal-bootstrap-checkpoint","format_version":2,"status":"COMPLETED","resume_count":0}
  cp["integrity_sha256"]=canonical_sha256(cp)
  (self.source/"checkpoint/bootstrap-checkpoint.json").write_text(json.dumps(cp))
  (self.source/"checkpoint/bootstrap-checkpoint.json.lock").write_text("")
  original_cp=self.base/"original"/"run-1"/"checkpoint"/"bootstrap-checkpoint.json"
  (self.source/"output/result.json").write_text(json.dumps({"checkpointing":{"status":"COMPLETED","checkpoint_path":str(original_cp.resolve())}}))
  (self.source/"logs/stdout.log").write_text("ok"); (self.source/"logs/stderr.log").write_text("")
  self.target_root=self.base/"relocated"
 def test_relocation_rewrites_only_output_and_keeps_source_unchanged(self):
  before={p.relative_to(self.source).as_posix():p.read_bytes() for p in self.source.rglob("*") if p.is_file()}
  result=relocate_run(self.source,self.target_root)
  target=Path(result["relocated_run_directory"])
  self.assertEqual(result["validation_status"],"PATH_REMAP_AND_EVIDENCE_VALIDATED")
  self.assertFalse(result["source_mutated"]); self.assertFalse(result["checkpoint_payload_modified"])
  after={p.relative_to(self.source).as_posix():p.read_bytes() for p in self.source.rglob("*") if p.is_file()}
  self.assertEqual(before,after)
  cp=json.loads((target/"checkpoint/bootstrap-checkpoint.json").read_text())
  out=json.loads((target/"output/result.json").read_text())
  self.assertEqual(cp["integrity_sha256"],canonical_sha256({k:v for k,v in cp.items() if k!="integrity_sha256"}))
  self.assertEqual(out["checkpointing"]["checkpoint_path"],str((target/"checkpoint/bootstrap-checkpoint.json").resolve()))
  self.assertEqual((target/"input/case.json").read_bytes(),before["input/case.json"])
 def test_refuses_bad_checkpoint_integrity(self):
  p=self.source/"checkpoint/bootstrap-checkpoint.json"; d=json.loads(p.read_text()); d["resume_count"]=4; p.write_text(json.dumps(d))
  with self.assertRaises(ValueError): relocate_run(self.source,self.target_root)
 def test_refuses_input_digest_mismatch(self):
  (self.source/"input/case.json").write_text("{}")
  with self.assertRaises(ValueError): relocate_run(self.source,self.target_root)
 def test_refuses_held_lock(self):
  import fcntl
  with (self.source/"checkpoint/bootstrap-checkpoint.json.lock").open("r") as f:
   fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
   try:
    with self.assertRaises(RuntimeError): relocate_run(self.source,self.target_root)
   finally: fcntl.flock(f,fcntl.LOCK_UN)
 def test_refuses_existing_target(self):
  (self.target_root/"run-1").mkdir(parents=True)
  with self.assertRaises(FileExistsError): relocate_run(self.source,self.target_root)
 def test_refuses_symlink_member(self):
  (self.source/"logs/link").symlink_to(self.source/"logs/stdout.log")
  with self.assertRaises(ValueError): relocate_run(self.source,self.target_root)

if __name__=="__main__": unittest.main()
