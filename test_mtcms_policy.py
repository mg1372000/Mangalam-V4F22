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


    def test_normalizes_reminder_days(self):
        _, settings, _ = _clean_policy({}, {"reminders_days":[7,30,7,0]}, [])
        self.assertEqual(settings["reminders_days"], [30,7,0])

    def test_rejects_invalid_max_attempts_and_validity(self):
        with self.assertRaises(ApiError): _clean_policy({}, {"max_attempts":0}, [])
        with self.assertRaises(ApiError): _clean_policy({}, {"validity_days":3651}, [])

    def test_rejects_non_boolean_approval_flags(self):
        with self.assertRaises(ApiError): _clean_policy({}, {"qa_approval":"yes"}, [])

    def test_rejects_unknown_resource_or_invalid_operation_code(self):
        with self.assertRaises(ApiError):
            _clean_policy({}, {}, [{"operation":"Reactor Start","resource_type":"reactor","training_programme_id":"TRN-1"}])
        with self.assertRaises(ApiError):
            _clean_policy({}, {}, [{"operation":"reactor.batch.start","resource_type":"tank","training_programme_id":"TRN-1"}])

    def test_accepts_all_supported_resource_types(self):
        resources = ["reactor","column","flaker","batch","sample","qc","bmr"]
        rules = [{"operation":"task.run."+resource,"resource_type":resource,
                  "training_programme_id":"TRN-"+resource.upper()} for resource in resources]
        _, _, cleaned = _clean_policy({}, {}, rules)
        self.assertEqual([r["resource_type"] for r in cleaned], resources)

    def test_rejects_employee_scopes_not_present_in_v4f22_source(self):
        with self.assertRaises(ApiError): _clean_policy({"sub_department":["Operations"]}, {}, [])
        with self.assertRaises(ApiError): _clean_policy({"shift":["A"]}, {}, [])

if __name__ == "__main__": unittest.main()
