import json, os, tempfile, unittest
from unittest import mock
import fcntl
from pathlib import Path
import servo_motor_thermal_profile_bootstrap_precision as production
import servo_motor_thermal_profile_bootstrap as bootstrap
from test_servo_motor_thermal_profile_bootstrap_checkpoint import _case as replicate_case
from preflight_servo_bootstrap_checkpoint import preflight, _locked_checkpoint_snapshot

def _case():
    return {"operation":"bootstrap_profile_precision_assessment","case_id":"PREFLIGHT-READONLY-TEST",
        "bootstrap_replicate_schedule":[20,40],"random_seeds":[101,202],"endpoint_stability_tolerance":0.01}

def _checkpoint(case):
    checkpoint,_=production._load_or_create_checkpoint(Path("unused.json"),case)
    checkpoint["integrity_sha256"]=production._canonical_sha256(checkpoint)
    return checkpoint

class ReadOnlyCheckpointPreflightTests(unittest.TestCase):
    def test_eligible_is_read_only_and_does_not_increment_resume_count(self):
        case=_case(); checkpoint=_checkpoint(case)
        before=json.dumps(checkpoint,sort_keys=True,separators=(",",":"))
        result=preflight(case,checkpoint)
        self.assertEqual(result["validation_status"],"RESUME_ELIGIBLE")
        self.assertTrue(result["read_only"]); self.assertFalse(result["restore_executed"])
        self.assertEqual(checkpoint["resume_count"],0)
        self.assertEqual(before,json.dumps(checkpoint,sort_keys=True,separators=(",",":")))
    def test_run_definition_mismatch_is_incompatible(self):
        result=preflight(dict(_case(),endpoint_stability_tolerance=0.02),_checkpoint(_case()))
        self.assertEqual(result["validation_status"],"RESUME_INCOMPATIBLE")
        self.assertIn("run-definition fingerprint mismatch",result["reasons"][0])
    def test_integrity_mismatch_is_incompatible(self):
        checkpoint=_checkpoint(_case()); checkpoint["resume_count"]=9
        result=preflight(_case(),checkpoint)
        self.assertEqual(result["validation_status"],"RESUME_INCOMPATIBLE")
        self.assertIn("integrity digest mismatch",result["reasons"][0])
    def test_writer_exclusive_lock_blocks_read_only_preflight(self):
        case=_case()
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"checkpoint.json"
            path.with_name(path.name+".lock").touch()
            checkpoint=_checkpoint(case)
            production._save_checkpoint_atomic(path,checkpoint)
            with production._checkpoint_lock(path,case):
                with self.assertRaisesRegex(RuntimeError,"locked by a writer"):
                    with _locked_checkpoint_snapshot(path):
                        self.fail("preflight must not enter while writer owns exclusive lock")

    def test_checkpoint_replaced_after_preflight_is_detected_and_loader_rejects(self):
        case=_case()
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"checkpoint.json"
            path.with_name(path.name+".lock").touch()
            checkpoint=_checkpoint(case)
            production._save_checkpoint_atomic(path,checkpoint)
            with _locked_checkpoint_snapshot(path) as (snapshot_checkpoint,snapshot):
                result=preflight(case,snapshot_checkpoint)
                self.assertEqual(result["validation_status"],"RESUME_ELIGIBLE")
                original_inode=snapshot["checkpoint_inode"]
            changed=json.loads(path.read_text(encoding="utf-8"))
            changed["run_definition_sha256"]="f"*64
            production._save_checkpoint_atomic(path,changed)
            self.assertNotEqual(os.stat(path).st_ino,original_inode)
            with production._checkpoint_lock(path,case) as parent_fd:
                with self.assertRaisesRegex(ValueError,"does not match the current run definition"):
                    production._load_or_create_checkpoint(path,case,parent_dir_fd=parent_fd)

    def test_lock_symlink_and_hardlink_are_rejected(self):
        case=_case()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); path=root/"checkpoint.json"
            lock=path.with_name(path.name+".lock")
            production._save_checkpoint_atomic(path,_checkpoint(case)); lock.touch()
            lock.unlink(); target=root/"other"; target.write_text("x",encoding="utf-8")
            lock.symlink_to(target)
            with self.assertRaises((OSError,RuntimeError,ValueError)):
                with _locked_checkpoint_snapshot(path): pass
            lock.unlink(); lock.write_text("",encoding="utf-8")
            alias=root/"lock-alias"; os.link(lock,alias)
            with self.assertRaisesRegex(RuntimeError,"hard link"):
                with _locked_checkpoint_snapshot(path): pass

    def test_lock_replacement_after_open_is_detected(self):
        case=_case()
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"checkpoint.json"; lock=path.with_name(path.name+".lock")
            production._save_checkpoint_atomic(path,_checkpoint(case)); lock.touch()
            real_flock=fcntl.flock
            def replace_then_lock(fd, operation):
                if operation == (fcntl.LOCK_SH | fcntl.LOCK_NB):
                    replacement=lock.with_suffix(".replacement")
                    replacement.write_text("",encoding="utf-8")
                    os.replace(replacement,lock)
                return real_flock(fd,operation)
            with mock.patch("preflight_servo_bootstrap_checkpoint.fcntl.flock",side_effect=replace_then_lock):
                with self.assertRaisesRegex(RuntimeError,"sidecar path changed"):
                    with _locked_checkpoint_snapshot(path): pass

    def test_parent_directory_replacement_after_open_is_detected(self):
        case=_case()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); parent=root/"run"; parent.mkdir()
            path=parent/"checkpoint.json"; lock=path.with_name(path.name+".lock")
            production._save_checkpoint_atomic(path,_checkpoint(case)); lock.touch()
            real_flock=fcntl.flock
            moved=root/"run-original"
            def move_parent_then_lock(fd, operation):
                result=real_flock(fd,operation)
                if operation == (fcntl.LOCK_SH | fcntl.LOCK_NB):
                    parent.rename(moved); parent.mkdir()
                return result
            with mock.patch("preflight_servo_bootstrap_checkpoint.fcntl.flock",side_effect=move_parent_then_lock):
                with self.assertRaisesRegex(RuntimeError,"parent directory changed"):
                    with _locked_checkpoint_snapshot(path): pass

    def test_invalid_rng_state_is_incompatible(self):
        checkpoint=_checkpoint(_case())
        cache_state={}
        bootstrap.calibrate_profile_likelihood_thresholds_incremental(replicate_case(20),cache_state)
        cache_state["rng_state"][0]=999
        checkpoint["replicate_cache"]={"a"*64:cache_state}
        checkpoint["integrity_sha256"]=production._canonical_sha256(
            {k:v for k,v in checkpoint.items() if k!="integrity_sha256"})
        result=preflight(_case(),checkpoint)
        self.assertEqual(result["validation_status"],"RESUME_INCOMPATIBLE")
        self.assertIn("not a valid PRNG state",result["reasons"][0])

if __name__=="__main__": unittest.main()
