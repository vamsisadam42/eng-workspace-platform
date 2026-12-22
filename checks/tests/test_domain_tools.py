"""Domain logic unit tests for all 9 isolated engineering tools."""

from __future__ import annotations

import unittest

from tools.assistant_engine import (
    _safe_http_url,
    build_hybrid_answer,
    search_company_data,
    search_web_duckduckgo,
    search_web_sources,
    search_web_wikipedia,
)
from tools.corporate_suite import (
    DEFAULT_ONBOARDING_STEPS,
    DEFAULT_TRAINING_TRACKS,
    PURDUE_SYSTEMS_MAP,
    VM_INVENTORY,
    PostgresOnboardingStore,
    PostgresSandboxStore,
    PostgresSharedDriveStore,
    PostgresVmRequestStore,
    sanitize_filename,
)
from tools.crm_engine import PostgresCrmStore, compute_crm_summary
from tools.fat_engine import (
    FAT_ENGINES,
    FAT_TEST_LIBRARY,
    PostgresFatStore,
    build_fat_report_markdown,
    compute_fat_summary,
    export_fat_csv_safe,
)
from tools.xlsx_reader import build_sample_xlsx_bytes, excel_serial_to_date_str, xlsx_bytes_to_csv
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
from tools.standards_engine import (
    PACKML_STATES,
    PostgresStandardsArtifactStore,
    assess_gamp5_category,
    build_isa88_recipe,
    build_isa95_model,
    build_standards_pack_zip,
    calculate_bud_and_release_tests,
    calculate_label_allowance,
    calculate_sampling_and_labels,
    classify_gmp_deviation,
    classify_iso_cleanroom,
    export_gamp5_rtm_csv_safe,
    generate_who_sop_pack,
    step_packml_state,
)
from tools.timesheet_engine import (
    PostgresTimesheetStore,
    SAMPLE_TIMESHEET_ROWS,
    classify_timesheet_row,
    compute_utilization_analytics,
    export_utilization_csv_safe,
    generate_sample_csv,
    normalize_entry,
    parse_replicon_csv,
)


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

    def test_gmp_gamp5_isa95_isa88_automation_engine(self) -> None:
        import io, zipfile

        # 1. FDA 503B Table D (sterile aseptic unpreserved: 6d RT / 9d frig / 45d frozen)
        b_rt = calculate_bud_and_release_tests({"sterile": True, "storage_temp": "rt", "preserved": False, "batch_units_6mo": 12000, "num_concentrations": 6, "beta_lactam": True})
        self.assertEqual(b_rt["default_bud_days"], 6)
        self.assertTrue(b_rt["reserve_sample_required"])
        self.assertEqual(b_rt["reserve_samples_per_6mo"], 12)
        self.assertEqual(b_rt["bracketing_plan"]["levels_to_test"], 3)
        self.assertTrue(any("211.42(d)" in w for w in b_rt["warnings"]))

        # Sterile completed passing sterility test preserved -> 42/42/45
        b_done = calculate_bud_and_release_tests({"sterile": True, "sterility_test_completed": True, "preserved": True, "storage_temp": "rt"})
        self.assertEqual(b_done["default_bud_days"], 42)

        # Non-sterile solid -> 180d; aw<=0.6 -> 90d; aqueous unpreserved -> 14d
        self.assertEqual(calculate_bud_and_release_tests({"sterile": False, "form_type": "solid"})["default_bud_days"], 180)
        self.assertEqual(calculate_bud_and_release_tests({"sterile": False, "form_type": "aqueous", "water_activity": 0.5})["default_bud_days"], 90)
        self.assertEqual(calculate_bud_and_release_tests({"sterile": False, "form_type": "aqueous", "water_activity": 0.9, "preserved": False})["default_bud_days"], 14)

        # ISO 14644-1:2015 Table 1 lookup
        self.assertEqual(classify_iso_cleanroom("ISO 5")["particles_05um_m3"], 3520)
        self.assertEqual(classify_iso_cleanroom("ISO 8")["particles_05um_m3"], 3520000)

        # WHO Annex 1 sampling & label allowances + reconciliation
        self.assertEqual(calculate_label_allowance(1000)["extra_allowance"], 15)
        self.assertEqual(calculate_label_allowance(10000)["extra_allowance"], 50)
        s_res = calculate_sampling_and_labels({"material_type": "active", "container_count": 30, "label_required": 1000, "labels_used": 995, "labels_damaged": 12, "labels_returned": 8})
        self.assertEqual(s_res["samples_to_pull"], 4)
        self.assertTrue(s_res["reconciliation"]["balanced"])

        # WHO Deviation & SOP + 5-Part Master Formula
        self.assertTrue(classify_gmp_deviation({"severity": "critical"})["capa_required"])
        sop = generate_who_sop_pack({"sop_number": "SOP-T1", "title": "Line Clearance", "iso_class": "ISO 7"})
        self.assertEqual(len(sop["sop_sections"]), 7)
        self.assertEqual(len(sop["master_formula_stages"]), 5)
        self.assertIn("single-line cross-out", sop["markdown"].lower())

        # GAMP 5 (2nd Ed.) classification + V-Model RTM + CSV injection safety
        g5 = assess_gamp5_category({"system_name": "TestApp", "custom_code": True, "gxp_impact": "high", "requirements": ["=CMD|calc", "Audit trail signature"]})
        self.assertEqual(g5["category"], "Category 5")
        self.assertEqual(g5["risk_level"], "High")
        self.assertEqual(len(g5["rtm"]), 2)
        csv_txt = export_gamp5_rtm_csv_safe(g5)
        self.assertIn("'=CMD|calc", csv_txt)

        # ISA-95 B2M JSON & readiness score
        i95 = build_isa95_model({"checked_ids": ["I95-01", "I95-02", "I95-03"]})
        self.assertEqual(i95["readiness_pct"], 50)
        self.assertEqual(i95["b2m_payload"]["schema"], "ISA-95.B2M.ProductionSchedule.v2")

        # ISA-88 Master Recipe & PackML 17-state machine
        self.assertEqual(len(PACKML_STATES), 17)
        i88 = build_isa88_recipe({"recipe_id": "MR-99", "batch_size_l": 500})
        self.assertEqual(i88["master_recipe"]["header"]["recipe_id"], "MR-99")
        self.assertEqual(step_packml_state("Stopped", "reset")["current"], "Resetting")
        with self.assertRaises(ValueError):
            step_packml_state("Stopped", "start")

        # Standards Pack ZIP bundle
        zbytes = build_standards_pack_zip({"gmp_sop": {"sop_number": "SOP-Z1"}})
        with zipfile.ZipFile(io.BytesIO(zbytes), "r") as zf:
            names = set(zf.namelist())
            self.assertIn("00_SOURCES_AND_ATTRIBUTION.json", names)
            self.assertIn("01_GMP/SOP_and_Data_Record.md", names)
            self.assertIn("02_GAMP5/VModel_Traceability_Matrix.csv", names)
            self.assertIn("03_ISA95/ISA95_Hierarchy_and_B2M.json", names)
            self.assertIn("04_ISA88_PackML/PackML_17_States.csv", names)

        # Expanded knowledge-search citations across all 4 standards
        for q, expected_doc in [
            ("ISO 5 particles HEPA 503B", "GMP-503B"),
            ("WHO status labels yellow green red", "GMP-WHO1"),
            ("GAMP 5 Category 4 CSA", "GAMP-5-2E"),
            ("ISA-95 B2M hierarchy ERP MES", "ISA-95-AG5"),
            ("PackML 17 states ISA-88", "ISA-88-PML"),
        ]:
            hits = acl_search_documents(q, role="employee")
            self.assertTrue(any(h["doc_id"] == expected_doc for h in hits), f"Expected {expected_doc} for {q}")

        # PostgresStandardsArtifactStore sets FORCE RLS context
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

        PostgresStandardsArtifactStore(lambda: _RecConn()).list_artifacts(
            actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_role="employee"
        )
        self.assertIn("set_config('app.current_user_id'", calls[0])
        self.assertIn("set_config('app.current_role'", calls[1])
        self.assertIn("FROM compliance.standards_artifacts", calls[2])

    def test_timesheet_engine_replicon_csv_and_rls(self) -> None:
        # Auto-classification rules
        self.assertEqual(classify_timesheet_row(project_code="US-BIO-104", project_name="Cooling", task_name="Design", region="USA", billable_flag="yes"), "billable_usa")
        self.assertEqual(classify_timesheet_row(project_code="AU-PLC-201", project_name="Skid", task_name="FAT", region="AUS", billable_flag="yes"), "billable_aus")
        self.assertEqual(classify_timesheet_row(project_code="INT-PROP", project_name="Proposals", task_name="RFQ Estimate", region="USA", billable_flag="no"), "overhead_presales")
        self.assertEqual(classify_timesheet_row(project_code="INT-TRN", project_name="Training", task_name="GAMP 5 Workshop", region="AUS", billable_flag="no"), "overhead_training")
        self.assertEqual(classify_timesheet_row(project_code="INT-PTO", project_name="Time Off", task_name="Annual Leave", region="AUS", billable_flag="no"), "pto_leave")
        self.assertEqual(classify_timesheet_row(project_code="INT-ADMIN", project_name="Internal Admin", task_name="Standup", region="USA", billable_flag="no"), "overhead_admin")

        # Sample CSV parsing & in-file deduplication
        sample_csv = generate_sample_csv()
        parsed = parse_replicon_csv(sample_csv)
        self.assertEqual(len(parsed["entries"]), len(SAMPLE_TIMESHEET_ROWS))
        self.assertEqual(len(parsed["invalid_rows"]), 0)

        # Duplicate row inside same CSV is skipped
        dup_csv = sample_csv + "\n" + sample_csv.splitlines()[1]
        parsed_dup = parse_replicon_csv(dup_csv)
        self.assertEqual(parsed_dup["in_file_duplicates"], 1)

        # Analytics rollup
        analytics = compute_utilization_analytics(parsed["entries"])
        self.assertGreater(analytics["kpis"]["billable_usa_hours"], 0)
        self.assertGreater(analytics["kpis"]["billable_aus_hours"], 0)
        self.assertGreater(analytics["kpis"]["utilization_pct"], 50.0)
        self.assertEqual(len(analytics["weekly_trend"]), 3)
        self.assertEqual(len(analytics["employees"]), 4)

        # Formula injection safe CSV export
        evil = [normalize_entry({"employee_name": "=CMD|calc", "employee_region": "USA", "week_start": "2026-12-07", "project_code": "US-1", "task_name": "Design", "billable": "yes", "hours": "10", "bill_rate": "100"})]
        csv_out = export_utilization_csv_safe(evil, compute_utilization_analytics(evil))
        self.assertIn("'=CMD|calc", csv_out)

        # PostgresTimesheetStore sets FORCE RLS context
        calls: list[str] = []

        class _RecCur:
            rowcount = 1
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

        PostgresTimesheetStore(lambda: _RecConn()).list_entries(
            actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_role="employee"
        )
        self.assertIn("set_config('app.current_user_id'", calls[0])
        self.assertIn("set_config('app.current_role'", calls[1])
        self.assertIn("FROM work.timesheet_entries", calls[2])

    def test_hybrid_assistant_company_data_and_web_search(self) -> None:
        # 1. Company structured data search
        hits = search_company_data("lead time PMP-100-SYN")
        self.assertTrue(any(h["doc_id"] == "PMP-100-SYN" for h in hits))
        iso_hits = search_company_data("ISO 5 cleanroom particles")
        self.assertTrue(any(h["doc_id"] == "ISO-5" for h in iso_hits))

        # 2. Safe URL validation & DDG redirect unwrapping
        self.assertEqual(_safe_http_url("javascript:alert(1)"), "")
        self.assertEqual(
            _safe_http_url("//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fisa88"),
            "https://example.com/isa88",
        )

        # 3. DDG Lite & Wikipedia parsers with stub fetchers
        fake_ddg = (
            '<a class="result-link" href="https://example.org/packml">PackML <b>Guide</b></a>'
            '<td class="result-snippet">PackML defines &amp; standardizes 17 machine states.</td>'
            '<a class="result-link" href="javascript:bad()">Bad Link</a>'
        )
        ddg_res = search_web_duckduckgo("PackML", fetch_fn=lambda _u: fake_ddg)
        self.assertEqual(len(ddg_res), 1)
        self.assertEqual(ddg_res[0]["title"], "PackML Guide")
        self.assertIn("standardizes 17", ddg_res[0]["quote"])

        fake_wiki = '{"query":{"search":[{"title":"ISA-88","snippet":"<span>ISA-88</span> is a batch control standard."}]}}'
        wiki_res = search_web_wikipedia("ISA-88", fetch_fn=lambda _u: fake_wiki)
        self.assertEqual(len(wiki_res), 1)
        self.assertTrue(wiki_res[0]["url"].startswith("https://en.wikipedia.org/wiki/ISA-88"))

        # 4. Sensitive query blocked from outbound web search
        sec = search_web_sources("what is my api_key sk-abcdefghij12345")
        self.assertEqual(sec["status"], "blocked_sensitive")
        self.assertEqual(sec["results"], [])

        # 5. Hybrid answer merges company docs + web search
        def _fake_fetch(url: str) -> str:
            return fake_wiki if "wikipedia.org" in url else fake_ddg

        comp_docs = acl_search_documents("PackML 17 states", role="employee")
        ans = build_hybrid_answer("PackML 17 states", company_docs=comp_docs, mode="hybrid", web_fetch_fn=_fake_fetch)
        self.assertEqual(ans["mode"], "hybrid")
        self.assertTrue(bool(ans["company_answer"]))
        self.assertTrue(bool(ans["web_answer"]))
        self.assertEqual(len(ans["sources_searched"]), 4)
        self.assertEqual(ans["web_status"], "searched")

        # 6. Company-only mode disables web search
        co = build_hybrid_answer("PackML 17 states", company_docs=comp_docs, mode="company", web_fetch_fn=_fake_fetch)
        self.assertEqual(co["web_status"], "disabled")
        self.assertEqual(co["web_answer"], "")

        # 7. Graceful degradation when web search raises
        def _boom(_u: str) -> str:
            raise OSError("offline")

        off = build_hybrid_answer("PackML 17 states", company_docs=comp_docs, mode="hybrid", web_fetch_fn=_boom)
        self.assertEqual(off["web_status"], "unavailable")
        self.assertTrue(bool(off["company_answer"]))

    def test_corporate_suite_models_and_rls_stores(self) -> None:
        self.assertEqual(len(DEFAULT_ONBOARDING_STEPS), 8)
        self.assertEqual(len(DEFAULT_TRAINING_TRACKS), 6)
        self.assertEqual(len(PURDUE_SYSTEMS_MAP), 4)
        self.assertEqual(len(VM_INVENTORY), 9)
        self.assertEqual(sanitize_filename("../../evil file?.md"), "evil_file_.md")

        calls: list[str] = []

        class _RecCur:
            rowcount = 1
            def execute(self, sql, _params=None):
                calls.append(" ".join(sql.split()))
            def fetchall(self):
                return []
            def fetchone(self):
                return None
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

        # Verify all 4 stores set transaction-local FORCE RLS context
        PostgresOnboardingStore(lambda: _RecConn()).get_state(actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_role="employee")
        self.assertIn("set_config('app.current_user_id'", calls[0])
        self.assertIn("work.onboarding_progress", calls[2])

        calls.clear()
        PostgresVmRequestStore(lambda: _RecConn()).list_requests(actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_role="employee")
        self.assertIn("work.vm_access_requests", calls[2])
        with self.assertRaises(PermissionError):
            PostgresVmRequestStore(lambda: _RecConn()).decide_request("r1", "approved", "", actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_username="alice", actor_role="employee")

        calls.clear()
        PostgresSharedDriveStore(lambda: _RecConn()).list_files(actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_role="employee")
        self.assertIn("work.shared_files", calls[2])

        calls.clear()
        PostgresSandboxStore(lambda: _RecConn()).list_items(actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_role="employee")
        self.assertIn("work.sandbox_items", calls[2])

    def test_fat_suite_engines_summary_exports_and_rls(self) -> None:
        self.assertEqual(len(FAT_ENGINES), 4)
        self.assertEqual(len(FAT_TEST_LIBRARY), 34)
        tests = [
            {"test_code": "PLC-01", "engine_key": "plc_controls", "title": "=CMD|x", "acceptance_criteria": "OK", "result": "pass", "actual_reading": "24V", "executed_by": "alice"},
            {"test_code": "PLC-02", "engine_key": "plc_controls", "title": "Failover", "acceptance_criteria": "OK", "result": "fail", "actual_reading": "drop", "executed_by": "alice"},
        ]
        punch = [{"test_code": "PLC-02", "severity": "critical", "description": "UPS drop", "owner_team": "controls", "status": "open", "created_by": "alice"}]
        s = compute_fat_summary(tests, punch)
        self.assertEqual(s["passed"], 1)
        self.assertEqual(s["failed"], 1)
        self.assertEqual(s["open_critical"], 1)
        self.assertFalse(s["ready_for_sat"])

        proj = {"project_code": "FAT-T1", "system_name": "Skid", "client_name": "Acme", "engines": ["plc_controls"], "status": "in_execution"}
        csv_txt = export_fat_csv_safe(proj, tests, punch)
        self.assertIn("'=CMD|x", csv_txt)
        md = build_fat_report_markdown(proj, tests, punch)
        self.assertIn("Appendix D", md)
        self.assertIn("HOLD — OPEN ITEMS", md)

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
            def close(self):
                return None

        PostgresFatStore(lambda: _RecConn()).list_projects(actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_role="employee")
        self.assertIn("set_config('app.current_user_id'", calls[0])
        self.assertIn("work.fat_projects", calls[2])

    def test_xlsx_reader_and_crm_sync_engine(self) -> None:
        # 1. Pure-Python .xlsx roundtrip into Replicon CSV parser
        sample_csv = generate_sample_csv()
        xlsx_raw = build_sample_xlsx_bytes(sample_csv)
        self.assertGreater(len(xlsx_raw), 400)
        csv_back = xlsx_bytes_to_csv(xlsx_raw)
        parsed = parse_replicon_csv(csv_back)
        self.assertEqual(len(parsed["entries"]), len(SAMPLE_TIMESHEET_ROWS))
        self.assertEqual(excel_serial_to_date_str("46373"), "2026-12-17")

        # 2. Invalid .xlsx raises ValueError
        with self.assertRaises(ValueError):
            xlsx_bytes_to_csv(b"not a zip")

        # 3. CRM summary rollup
        deals = [
            {"stage": "won", "contract_value": "100000.00", "target_margin_pct": 20},
            {"stage": "negotiation", "contract_value": "50000.00", "target_margin_pct": 30},
            {"stage": "lost", "contract_value": "99999.00", "target_margin_pct": 10},
        ]
        s = compute_crm_summary(deals)
        self.assertEqual(s["won_count"], 1)
        self.assertEqual(s["won_backlog"], "100000.00")
        self.assertEqual(s["pipeline_value"], "150000.00")
        self.assertEqual(s["avg_margin_pct"], 25.0)

        # 4. PostgresCrmStore sets FORCE RLS context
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
            def close(self):
                return None

        PostgresCrmStore(lambda: _RecConn()).list_deals_with_actuals(
            actor_user_id="11111111-1111-4111-8111-1111111111a1", actor_role="employee"
        )
        self.assertIn("set_config('app.current_user_id'", calls[0])
        self.assertIn("work.crm_deals", calls[2])


if __name__ == "__main__":
    unittest.main()
