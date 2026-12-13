import json, unittest
from pathlib import Path
import servo_motor_thermal_profile_bootstrap_precision as production
import servo_motor_thermal_profile_bootstrap as bootstrap
from test_servo_motor_thermal_profile_bootstrap_checkpoint import _case as replicate_case
from preflight_servo_bootstrap_checkpoint import preflight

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
