"""Domain logic unit tests for all 9 isolated engineering tools."""

from __future__ import annotations

import unittest

from tools.domain import (
    ComplianceIntakeStore,
    PostgresComplianceStore,
    PostgresEstimateStore,
    PostgresJobStore,
    PostgresScheduleStore,
    acl_search_documents,
    analyze_schedule,
    build_extractive_answer,
    calculate_estimate,
    evaluate_vm_entitlement,
    export_schedule_csv_safe,
    fetch_equipment_reports,
    run_allowlisted_job,
)
from tools.pptx_builder import build_proposal_pptx
from tools.proposal_engine import PROPOSAL_TEMPLATES, calculate_proposal, export_proposal_csv_safe


class _FakeCursor:
    def __init__(self, rows):
        self._rows = rows

    def execute(self, _sql):
        return None

    def fetchall(self):
        return self._rows

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _FakeConn:
    def __init__(self, rows):
        self._rows = rows

    def cursor(self):
        return _FakeCursor(self._rows)

    def close(self):
        return None


class DomainToolTests(unittest.TestCase):
    def test_schedule_import_cycles_capacity_and_safe_export(self) -> None:
        tasks = [
            {"id": "A", "title": "=CMD|' /C calc'!A0", "owner_team": "mech", "week": 1, "hours": 30, "depends_on": ["B"]},
            {"id": "B", "title": "Task B", "owner_team": "mech", "week": 1, "hours": 20, "depends_on": ["A"]},
        ]
        res = analyze_schedule(tasks, weekly_capacity_hours=40)
        self.assertTrue(res["has_cycles"])
        self.assertEqual(len(res["capacity_warnings"]), 1)
        csv_text = export_schedule_csv_safe(tasks)
        self.assertIn("'=CMD", csv_text)

    def test_estimator_integrity_and_reconciliation(self) -> None:
        res = calculate_estimate(
            [{"code": "X", "qty": 3, "unit_cost": "10.00"}],
            contingency_pct="10",
            claimed_total="33.00",
        )
        self.assertEqual(res["computed_total"], "33.00")
        self.assertTrue(res["reconciled"])
        tampered = calculate_estimate(
            [{"code": "X", "qty": 3, "unit_cost": "10.00"}],
            contingency_pct="10",
            claimed_total="5.00",
        )
        self.assertFalse(tampered["reconciled"])
        self.assertEqual(tampered["reconciliation_delta"], "-28.00")

    def test_compliance_durable_intake_and_traceability(self) -> None:
        st = ComplianceIntakeStore()
        with self.assertRaises(ValueError):
            st.submit_intake({"project_code": "P1"}, actor_username="alice")
        rec = st.submit_intake(
            {
                "project_code": "SYN-1",
                "requirement_id": "REQ-9",
                "control_family": "Audit",
                "summary": "Check append-only audit.",
                "owner_team": "sec",
            },
            actor_username="alice",
        )
        self.assertEqual(len(rec["receipt_sha256"]), 64)
        matrix = st.traceability_matrix()
        self.assertGreaterEqual(matrix["total_records"], 2)
        self.assertIn("REQ-9", matrix["requirements"])

    def test_acl_retrieval_and_extractive_assistant(self) -> None:
        emp_docs = acl_search_documents("audit retention admin", role="employee")
        self.assertFalse(any(d["doc_id"] == "ADM-901" for d in emp_docs))
        adm_docs = acl_search_documents("audit retention admin", role="platform_admin")
        self.assertTrue(any(d["doc_id"] == "ADM-901" for d in adm_docs))
        ans = build_extractive_answer("torque value bolts", acl_search_documents("torque bolts", role="employee"))
        self.assertEqual(ans["mode"], "extractive_only")
        self.assertIn("85 Nm", ans["answer"])
        self.assertEqual(ans["citations"][0]["doc_id"], "SOP-101")

    def test_allowlisted_job_runner(self) -> None:
        res = run_allowlisted_job("validate_bom", actor_username="carol.owner", actor_role="app_owner")
        self.assertEqual(res["status"], "completed")
        with self.assertRaises(ValueError):
            run_allowlisted_job("rm -rf /", actor_username="carol.owner", actor_role="app_owner")
        with self.assertRaises(PermissionError):
            run_allowlisted_job("validate_bom", actor_username="alice.eng", actor_role="employee")

    def test_reporting_isolation_and_vm_entitlements(self) -> None:
        rows = [("PUMP-1", "Site-A", "Area-1", "running", 75.5, True, "2026-12-21T00:00:00Z")]
        rep = fetch_equipment_reports(lambda: _FakeConn(rows))
        self.assertEqual(rep["db_role"], "ewp_reporting_ro")
        self.assertEqual(rep["count"], 1)
        self.assertFalse(evaluate_vm_entitlement(role="employee")["entitled"])
        self.assertTrue(evaluate_vm_entitlement(role="app_owner")["entitled"])

    def test_pg_compliance_and_job_stores_set_rls_context(self) -> None:
        calls: list[str] = []

        class _RecCur:
            def execute(self, sql, _params=None):
                calls.append(" ".join(sql.split()))

            def fetchall(self):
                return []

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        class _RecConn:
            def cursor(self):
                return _RecCur()

            def commit(self):
                return None

            def rollback(self):
                return None

            def close(self):
                return None

        PostgresComplianceStore(lambda: _RecConn()).traceability_matrix(
            actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_role="employee"
        )
        self.assertIn("set_config('app.current_user_id'", calls[0])
        self.assertIn("set_config('app.current_role'", calls[1])
        self.assertIn("FROM compliance.intakes", calls[2])

        calls.clear()
        PostgresJobStore(lambda: _RecConn()).list_runs(
            actor_user_id="22222222-2222-4222-8222-2222222222c3", actor_role="app_owner"
        )
        self.assertIn("set_config('app.current_user_id'", calls[0])
        self.assertIn("set_config('app.current_role'", calls[1])
        self.assertIn("FROM automation.job_runs", calls[2])

        calls.clear()
        PostgresEstimateStore(lambda: _RecConn()).list_estimates(
            actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_role="employee"
        )
        self.assertIn("set_config('app.current_user_id'", calls[0])
        self.assertIn("set_config('app.current_role'", calls[1])
        self.assertIn("FROM estimator.saved_estimates", calls[2])

        calls.clear()
        PostgresScheduleStore(lambda: _RecConn()).list_schedules(
            actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_role="employee"
        )
        self.assertIn("set_config('app.current_user_id'", calls[0])
        self.assertIn("set_config('app.current_role'", calls[1])
        self.assertIn("FROM work.saved_schedules", calls[2])

    def test_proposal_engine_and_pptx_deck_generation(self) -> None:
        import io, zipfile

        tpl = dict(PROPOSAL_TEMPLATES["biopharma_cooling"])
        tpl.update(
            {
                "proposal_code": "PROP-TEST-1",
                "revision": 2,
                "client_name": "Acme Bio",
                "project_title": "Cooling Loop Retrofit",
                "pricing_method": "staff_loading",
                "contingency_pct": "10",
                "target_margin_pct": "20",
                "freight_pct": "4",
            }
        )
        calc = calculate_proposal(tpl)
        self.assertEqual(calc["pricing_method"], "staff_loading")
        self.assertGreater(float(calc["sell_price"]), float(calc["direct_cost"]))
        csv_text = export_proposal_csv_safe(tpl, calc)
        self.assertIn("FINAL CLIENT SELL PRICE", csv_text)

        # Verify Method 1 (WBS norms) also computes cleanly
        tpl["pricing_method"] = "wbs_norms"
        calc2 = calculate_proposal(tpl)
        self.assertEqual(calc2["pricing_method"], "wbs_norms")
        self.assertGreater(float(calc2["total_hours"]), 0)

        # Verify real valid 6-slide OpenXML .pptx archive
        raw_pptx = build_proposal_pptx(tpl, calc)
        self.assertGreater(len(raw_pptx), 1500)
        with zipfile.ZipFile(io.BytesIO(raw_pptx), "r") as zf:
            names = set(zf.namelist())
            self.assertIn("[Content_Types].xml", names)
            self.assertIn("ppt/presentation.xml", names)
            for idx in range(1, 7):
                self.assertIn(f"ppt/slides/slide{idx}.xml", names)
            s1 = zf.read("ppt/slides/slide1.xml").decode("utf-8")
            self.assertIn("PROP-TEST-1", s1)


if __name__ == "__main__":
    unittest.main()
