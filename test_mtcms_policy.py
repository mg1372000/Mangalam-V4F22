import unittest
from sections.admin import _clean_policy
from core import ApiError

class MTCMSPolicyValidationTests(unittest.TestCase):
    def test_defaults_and_new_joiner_policy(self):
        a,s,r = _clean_policy({"department":["Production"]},{},[
            {"operation":"reactor.batch.start","resource_type":"reactor","training_programme_id":"TRN-IND-01"}])
        self.assertTrue(s["new_joiners"])
        self.assertTrue(s["restrict_until_cleared"])
        self.assertEqual(s["validity_days"],365)
        self.assertEqual(a["department"],["Production"])
        self.assertEqual(len(r),1)
    def test_rejects_duplicate_operation_resource(self):
        rule={"operation":"qc.sample.approve","resource_type":"qc","training_programme_id":"QC-1"}
        with self.assertRaises(ApiError): _clean_policy({}, {}, [rule, rule])
    def test_rejects_invalid_pass_mark(self):
        with self.assertRaises(ApiError): _clean_policy({}, {"pass_mark":101}, [])
    def test_rejects_unknown_applicability_scope(self):
        with self.assertRaises(ApiError): _clean_policy({"employee":["E1"]}, {}, [])

if __name__ == "__main__": unittest.main()
