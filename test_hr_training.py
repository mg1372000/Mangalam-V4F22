"""Disposable PostgreSQL integration tests for the HR Training backend.

Run with:
  DB_HOST=127.0.0.1 DB_PORT=5433 DB_USER=pgtest DB_PASSWORD=pgtest \
  TDB=mangalam_hr_training python test_hr_training.py

This test module must never be pointed at production.
"""
import base64
from concurrent.futures import ThreadPoolExecutor
import os
import sys
import unittest

os.environ.update(
    DB_HOST=os.environ.get("DB_HOST", "127.0.0.1"),
    DB_PORT=os.environ.get("DB_PORT", "5433"),
    DB_USER=os.environ.get("DB_USER", "pgtest"),
    DB_PASSWORD=os.environ.get("DB_PASSWORD", "pgtest"),
    DB_NAME=os.environ.get("TDB", "mangalam_hr_training"),
    SECRET_KEY=os.environ.get("SECRET_KEY", "hr-training-test-only"),
    DB_POOL_ENABLED="0",
)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import psycopg  # noqa: E402
import app as A  # noqa: E402

def login(uid, password):
    client = A.app.test_client()
    response = client.post("/api/login", json={"id": uid, "password": password})
    assert response.status_code == 200, (uid, response.status_code, response.json)
    if response.json["user"].get("mustChange"):
        new_password = password + "A9x"
        changed = client.post("/api/change-password", json={"old": password, "new": new_password})
        assert changed.status_code == 200, (uid, changed.status_code, changed.json)
        client = A.app.test_client()
        response = client.post("/api/login", json={"id": uid, "password": new_password})
        assert response.status_code == 200 and not response.json["user"]["mustChange"], (
            uid, response.status_code, response.json
        )
    return client


class HRTrainingIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.admin = login("admin", "admin123")
        response = cls.admin.post(
            "/api/hr/companies",
            json={"code": "MGT", "name": "Mangalam Training Test"}
        )
        assert response.status_code == 201, response.json
        cls.company_id = response.json["company"]["id"]

        cls._add_employee("learner1", "Learner One", "employee", "Production")
        cls.learner1 = login("learner1", "Welcome123")
        cls._add_employee("manager1", "Department Manager", "manager", "Production")
        cls._add_employee("qa1", "Quality Approver", "qa", "Quality")
        cls.manager = login("manager1", "Welcome123")
        cls.qa = login("qa1", "Welcome123")

        with psycopg.connect(
            host=os.environ["DB_HOST"],
            port=int(os.environ["DB_PORT"]),
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            dbname=os.environ["DB_NAME"],
        ) as conn:
            conn.execute(
                "INSERT INTO manager_depts(user_id,department) VALUES (%s,%s) "
                "ON CONFLICT DO NOTHING",
                ("manager1", "Production"),
            )

    @classmethod
    def _add_employee(cls, uid, name, role, department):
        response = cls.admin.post(
            "/api/hr/employees",
            json={
                "userId": uid,
                "temporaryPassword": "Welcome123",
                "applicationRole": role,
                "companyId": cls.company_id,
                "name": name,
                "designation": "Test Role",
                "department": department,
                "plant": "Khopoli",
                "joiningDate": "2027-01-02",
            },
        )
        assert response.status_code == 201, (uid, response.status_code, response.json)

    def _create_course(self, *, code, title, category="General", competency=False, assessment=True):
        response = self.admin.post(
            "/api/hr/training/courses",
            json={
                "companyId": self.company_id,
                "code": code,
                "title": title,
                "category": category,
                "description": "Integration test course",
                "deliveryMode": "BOTH",
                "accessMode": "BOTH",
                "mandatory": True,
                "requiresAssessment": assessment,
                "passMark": 70,
                "maxAttempts": 2,
                "requiresCompetency": competency,
            },
        )
        self.assertEqual(response.status_code, 201, response.json)
        return response.json["courseId"]

    def _add_text_material(self, course_id):
        response = self.admin.post(
            "/api/hr/training/courses/%s/materials" % course_id,
            json={"title": "Training notes", "resourceType": "TEXT", "body": "Read the approved training notes."},
        )
        self.assertEqual(response.status_code, 201, response.json)
        return response.json["materialId"]

    def _add_question(self, course_id):
        response = self.admin.post(
            "/api/hr/training/courses/%s/questions" % course_id,
            json={
                "question": "Which option is correct?",
                "options": ["Incorrect option", "Correct option"],
                "correctOptionIndex": 1,
                "points": 1,
                "required": True,
            },
        )
        self.assertEqual(response.status_code, 201, response.json)
        return response.json["questionId"]

    def _publish(self, course_id):
        response = self.admin.post("/api/hr/training/courses/%s/publish" % course_id, json={})
        self.assertEqual(response.status_code, 200, response.json)

    def test_common_induction_auto_enrolment_assessment_and_competency_approvals(self):
        course_id = self._create_course(
            code="IND-001", title="Common New-Joinee Induction",
            category="Induction", competency=True, assessment=True
        )
        material_id = self._add_text_material(course_id)
        self._add_question(course_id)
        self._publish(course_id)

        invalid_schedule = self.admin.post(
            "/api/hr/training/induction-programs",
            json={
                "companyId": self.company_id,
                "courseId": course_id,
                "title": "Invalid Common Induction",
                "durationDays": 1,
                "daySchedule": [
                    {"day": 1, "title": "Invalid material reference", "materialIds": [99999999]}
                ],
                "assessmentSettings": {"requiresAssessment": True, "passMark": 70},
                "active": False,
            },
        )
        self.assertEqual(invalid_schedule.status_code, 400, invalid_schedule.json)

        invalid_assessment = self.admin.post(
            "/api/hr/training/induction-programs",
            json={
                "companyId": self.company_id,
                "courseId": course_id,
                "title": "Invalid Assessment Settings",
                "durationDays": 1,
                "daySchedule": [{"day": 1, "title": "Assessment"}],
                "assessmentSettings": {"requiresAssessment": "false", "passMark": 70},
                "active": False,
            },
        )
        self.assertEqual(invalid_assessment.status_code, 400, invalid_assessment.json)

        program = self.admin.post(
            "/api/hr/training/induction-programs",
            json={
                "companyId": self.company_id,
                "courseId": course_id,
                "title": "Common Induction - 2027",
                "durationDays": 3,
                "daySchedule": [
                    {
                        "day": 1,
                        "title": "Company and safety induction",
                        "description": "Introduce the company, site rules and essential safety requirements.",
                        "topics": ["Company overview", "Emergency procedures"],
                        "materialIds": [material_id],
                    },
                    {"day": 2, "title": "Policies and quality basics", "topics": ["Quality basics"]},
                    {"day": 3, "title": "Assessment and review"},
                ],
                "assessmentSettings": {"requiresAssessment": True, "passMark": 70},
                "active": True,
            },
        )
        self.assertEqual(program.status_code, 201, program.json)
        program_id = program.json["programId"]

        # Creating a new HR employee must create the common induction assignment
        # in the same transaction when an active programme exists.
        self._add_employee("learner2", "New Joiner", "employee", "Production")
        learner = login("learner2", "Welcome123")
        mine = learner.get("/api/hr/training/my")
        self.assertEqual(mine.status_code, 200, mine.json)
        self.assertEqual(len(mine.json["assignments"]), 1)
        assignment = mine.json["assignments"][0]
        self.assertEqual(assignment["targetScope"], "NEW_JOINER")
        self.assertEqual(assignment["contextType"], "INDUCTION")
        self.assertEqual(assignment["courseId"], course_id)
        self.assertIsNotNone(assignment["inductionProgram"])
        induction = assignment["inductionProgram"]
        self.assertEqual(induction["title"], "Common Induction - 2027")
        self.assertEqual(induction["durationDays"], 3)
        self.assertEqual(induction["daySchedule"][0]["day"], 1)
        self.assertEqual(induction["daySchedule"][0]["description"],
                         "Introduce the company, site rules and essential safety requirements.")
        self.assertEqual(induction["daySchedule"][0]["topics"],
                         ["Company overview", "Emergency procedures"])
        self.assertEqual(induction["daySchedule"][0]["materialIds"], [material_id])
        self.assertTrue(induction["assessmentSettings"]["requiresAssessment"])
        self.assertEqual(induction["assessmentSettings"]["passMark"], 70.0)
        assignment_id = assignment["id"]

        materials = learner.get(
            "/api/hr/training/courses/%s/materials?assignmentId=%s" % (course_id, assignment_id)
        )
        self.assertEqual(materials.status_code, 200, materials.json)
        self.assertEqual(materials.json["materials"][0]["title"], "Training notes")

        # The learner can see assessment options but never the answer key.
        first = learner.post(
            "/api/hr/training/assignments/%s/assessment/start" % assignment_id, json={}
        )
        self.assertEqual(first.status_code, 201, first.json)
        question = first.json["questions"][0]
        self.assertNotIn("correctOptionIndex", question)

        failed = learner.post(
            "/api/hr/training/attempts/%s/submit" % first.json["attemptId"],
            json={"answers": {str(question["id"]): 0}},
        )
        self.assertEqual(failed.status_code, 200, failed.json)
        self.assertFalse(failed.json["passed"])
        self.assertEqual(failed.json["status"], "IN_PROGRESS")

        second = learner.post(
            "/api/hr/training/assignments/%s/assessment/start" % assignment_id, json={}
        )
        self.assertEqual(second.status_code, 201, second.json)
        question2 = second.json["questions"][0]
        passed = learner.post(
            "/api/hr/training/attempts/%s/submit" % second.json["attemptId"],
            json={"answers": {str(question2["id"]): 1}},
        )
        self.assertEqual(passed.status_code, 200, passed.json)
        self.assertTrue(passed.json["passed"])
        self.assertEqual(passed.json["status"], "COMPLETED")

        requested = learner.post(
            "/api/hr/training/assignments/%s/competency" % assignment_id,
            json={"evidence": {"observation": "Practical demonstration completed."}},
        )
        self.assertEqual(requested.status_code, 201, requested.json)
        competency_id = requested.json["competencyId"]

        department = self.manager.post(
            "/api/hr/training/competencies/%s/department-review" % competency_id,
            json={"decision": "APPROVE", "remarks": "Department competency verified."},
        )
        self.assertEqual(department.status_code, 200, department.json)
        self.assertEqual(department.json["status"], "PENDING_QA")

        qa = self.qa.post(
            "/api/hr/training/competencies/%s/qa-review" % competency_id,
            json={"decision": "APPROVE", "remarks": "QA competency approval."},
        )
        self.assertEqual(qa.status_code, 200, qa.json)
        self.assertEqual(qa.json["status"], "APPROVED")

        history = learner.get("/api/hr/training/history")
        self.assertEqual(history.status_code, 200, history.json)
        event_types = [event["type"] for event in history.json["events"]]
        self.assertIn("INDUCTION_ASSIGNED", event_types)
        self.assertIn("DEPARTMENT_APPROVE", event_types)
        self.assertIn("QA_APPROVE", event_types)

        # An ordinary employee cannot list the company-wide assignment register.
        forbidden = learner.get("/api/hr/training/assignments")
        self.assertEqual(forbidden.status_code, 403)

    def test_optional_self_service_course_and_protected_local_pdf(self):
        course_id = self._create_course(
            code="SELF-001", title="Optional Employee Learning",
            category="General", competency=False, assessment=False
        )
        self._add_text_material(course_id)

        pdf = b"%PDF-1.4\n%Minimal test PDF header\n"
        uploaded = self.admin.post(
            "/api/hr/training/courses/%s/materials" % course_id,
            json={
                "title": "Local reference PDF",
                "resourceType": "PDF",
                "sourceType": "LOCAL",
                "filename": "training-note.pdf",
                "contentBase64": base64.b64encode(pdf).decode("ascii"),
            },
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.json)
        material_id = uploaded.json["materialId"]
        self._publish(course_id)

        learner = self.learner1
        library = learner.get("/api/hr/training/courses")
        self.assertEqual(library.status_code, 200, library.json)
        course_row = next(row for row in library.json["courses"] if row["id"] == course_id)
        self.assertEqual(course_row["createdBy"], "admin")

        enrolled = learner.post("/api/hr/training/courses/%s/enrol" % course_id, json={})
        self.assertEqual(enrolled.status_code, 201, enrolled.json)
        assignment_id = enrolled.json["assignmentId"]

        materials = learner.get(
            "/api/hr/training/courses/%s/materials?assignmentId=%s" % (course_id, assignment_id)
        )
        self.assertEqual(materials.status_code, 200, materials.json)
        download = learner.get("/api/hr/training/materials/%s/download" % material_id)
        self.assertEqual(download.status_code, 200)
        self.assertTrue(download.data.startswith(b"%PDF-"))

    def test_manager_competency_queue_and_reports_are_department_scoped(self):
        self._add_employee(
            "outside1", "Other Department Employee", "employee", "Human Resources"
        )
        outside = login("outside1", "Welcome123")

        course_id = self._create_course(
            code="OUT-001", title="Other Department Training",
            category="Departmental", competency=True, assessment=False
        )
        self._add_text_material(course_id)
        self._publish(course_id)

        assigned = self.admin.post(
            "/api/hr/training/assignments",
            json={
                "courseId": course_id,
                "target": {"scope": "INDIVIDUAL", "employeeIds": ["outside1"]},
                "mandatory": True,
            },
        )
        self.assertEqual(assigned.status_code, 201, assigned.json)
        assignment_id = assigned.json["created"][0]

        completed = outside.post(
            "/api/hr/training/assignments/%s/complete" % assignment_id,
            json={},
        )
        self.assertEqual(completed.status_code, 200, completed.json)
        requested = outside.post(
            "/api/hr/training/assignments/%s/competency" % assignment_id,
            json={"evidence": {"observation": "Practical demonstration recorded."}},
        )
        self.assertEqual(requested.status_code, 201, requested.json)

        manager_competencies = self.manager.get("/api/hr/training/competencies")
        self.assertEqual(manager_competencies.status_code, 200, manager_competencies.json)
        self.assertNotIn(
            "outside1",
            [row["employeeUserId"] for row in manager_competencies.json["competencies"]],
        )

        admin_missing_company = self.admin.get("/api/hr/training/competencies")
        self.assertEqual(admin_missing_company.status_code, 400, admin_missing_company.json)
        admin_competencies = self.admin.get(
            "/api/hr/training/competencies?companyId=%s" % self.company_id
        )
        self.assertEqual(admin_competencies.status_code, 200, admin_competencies.json)
        self.assertIn(
            "outside1",
            [row["employeeUserId"] for row in admin_competencies.json["competencies"]],
        )

        manager_reports = self.manager.get("/api/hr/training/reports")
        self.assertEqual(manager_reports.status_code, 200, manager_reports.json)
        self.assertNotIn(
            "OUT-001",
            [row["code"] for row in manager_reports.json["reports"]],
        )

        admin_reports = self.admin.get(
            "/api/hr/training/reports?companyId=%s" % self.company_id
        )
        self.assertEqual(admin_reports.status_code, 200, admin_reports.json)
        outside_report = next(
            row for row in admin_reports.json["reports"] if row["code"] == "OUT-001"
        )
        self.assertEqual(outside_report["assigned"], 1)
        self.assertEqual(outside_report["completed"], 1)

    def test_parallel_assessment_starts_respect_max_attempts(self):
        course_id = self._create_course(
            code="CONCUR-001", title="Concurrent Assessment Starts",
            category="Departmental", competency=False, assessment=True
        )
        self._add_text_material(course_id)
        self._add_question(course_id)
        self._publish(course_id)
        assigned = self.admin.post(
            "/api/hr/training/assignments",
            json={
                "courseId": course_id,
                "target": {"scope": "INDIVIDUAL", "employeeIds": ["learner1"]},
                "mandatory": True,
            },
        )
        self.assertEqual(assigned.status_code, 201, assigned.json)
        assignment_id = assigned.json["created"][0]

        def start_attempt(_):
            learner = login("learner1", "Welcome123A9x")
            return learner.post(
                "/api/hr/training/assignments/%s/assessment/start" % assignment_id,
                json={},
            ).status_code

        with ThreadPoolExecutor(max_workers=3) as pool:
            statuses = list(pool.map(start_attempt, range(3)))

        self.assertEqual(statuses.count(201), 2, statuses)
        self.assertEqual(statuses.count(409), 1, statuses)

    def test_any_employee_can_prepare_a_draft_but_cannot_publish_it(self):
        learner = self.learner1
        created = learner.post(
            "/api/hr/training/courses",
            json={
                "companyId": self.company_id,
                "code": "DRAFT-001",
                "title": "Employee Training Proposal",
                "category": "Safety",
                "deliveryMode": "BOTH",
                "accessMode": "ASSIGNED",
                "requiresAssessment": False,
            },
        )
        self.assertEqual(created.status_code, 201, created.json)
        course_id = created.json["courseId"]
        material = learner.post(
            "/api/hr/training/courses/%s/materials" % course_id,
            json={"title": "Proposal notes", "resourceType": "TEXT", "body": "Draft training material."},
        )
        self.assertEqual(material.status_code, 201, material.json)

        published = learner.post("/api/hr/training/courses/%s/publish" % course_id, json={})
        self.assertEqual(published.status_code, 403, published.json)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(HRTrainingIntegrationTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
