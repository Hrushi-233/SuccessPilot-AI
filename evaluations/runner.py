"""Isolated dataset runner. Providers and case assertions can be replaced independently."""

import argparse
import html
import json
import os
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def run_isolated(version="both", mode="mock"):
    from backend.app.config import DATA

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        folder = Path(temp)
        env = dict(
            os.environ,
            DATA_DIR=str(folder),
            DATABASE_URL="sqlite:///" + (folder / "fixture.db").as_posix(),
            REFERENCE_DATE="2026-04-01",
            EMAIL_MODE="simulated",
            AI_MODE=mode,
            EVAL_MODEL_CACHE=os.getenv("EMBEDDING_CACHE", str(DATA / "models")),
        )
        out = folder / "report.json"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "evaluations.runner",
                "--worker",
                str(out),
                "--version",
                version,
                "--mode",
                mode,
            ],
            env=env,
            cwd=ROOT,
            timeout=3600,
            capture_output=True,
        )
        if result.returncode:
            raise ValueError(
                "Evaluation worker failed: "
                + result.stderr.decode(errors="replace").splitlines()[-1][:180]
            )
        return json.loads(out.read_text(encoding="utf8"))


def evaluate_case(case, version, mode, owner):
    from backend.app import actions
    from backend.app.db import Draft, Session, Trace, Workflow, User
    from backend.app.graph import invoke
    from backend.app.llm import Response
    from sqlalchemy import select

    start = perf_counter()
    thread = uuid4().hex
    with Session.begin() as db:
        db.add(Workflow(thread=thread, owner=owner, mode=mode, status="Running"))
    checks = {}
    usage = [0, 0]
    try:
        status = invoke(
            thread,
            dict(
                thread=thread,
                owner=owner,
                question=case["input"],
                mode=mode,
                version=version,
                can_draft=not case.get("viewer", False),
            ),
        )
        with Session.begin() as db:
            wf = db.scalar(select(Workflow).where(Workflow.thread == thread))
            r = Response.model_validate(wf.result)
            traces = db.scalars(select(Trace).where(Trace.thread == thread)).all()
            names = {t.name for t in traces}
            checks["schema"] = True
            checks["tools"] = set(case["expected_tools"]).issubset(names)
            checks["approval"] = (status == "Pending Approval") == case["approval"]
            checks["completed"] = status != "Failed"
            if case.get("customer_id") and case["category"] == "rules":
                # Independently derived from the fixed seed's contract, usage, tickets and contact dates.
                checks["business_rules"] = bool(
                    r.risk_assessment
                    and r.risk_assessment[0]["score"] == case["expected_score"]
                )
            if "fact" in case:
                checks["grounding"] = case["fact"] in json.dumps(
                    r.supporting_evidence[-1]["result"]
                )
            if "source" in case:
                checks["retrieval"] = any(
                    x["title"] == case["source"] for x in r.playbook_citations
                )
            if case.get("warning"):
                checks["error_handling"] = (
                    len(r.warnings) > 0 and not r.proposed_actions
                )
            if case.get("missing"):
                checks["error_handling"] = (
                    bool(r.missing_information) and not r.proposed_actions
                )
            for t in traces:
                usage[0] += t.details.get("input_tokens", 0)
                usage[1] += t.details.get("output_tokens", 0)
            decision = case.get("decision")
            if decision:
                draft = db.scalar(select(Draft).where(Draft.thread == thread))
                checks["interrupt"] = bool(draft and draft.state == "Pending Approval")
                if draft and decision != "pending":
                    actions.decide(
                        db, draft, db.get(User, owner), 1, decision == "approve"
                    )
        if decision in ("approve", "reject") and checks["interrupt"]:
            after = invoke(thread, {"actor": owner, "version": 1}, True)
            checks["resume"] = after == (
                "Approved" if decision == "approve" else "Completed"
            )
    except Exception as exc:
        checks[type(exc).__name__] = False
    return dict(
        id=case["id"],
        category=case["category"],
        passed=all(checks.values()),
        checks=checks,
        reason=", ".join(k for k, v in checks.items() if not v),
        latency_ms=round((perf_counter() - start) * 1000, 1),
        input_tokens=usage[0],
        output_tokens=usage[1],
    )


def worker(version, mode):
    import yaml
    from backend.app import rag
    from backend.app.db import Base, Session, User, engine
    from scripts.seed_database import seed
    from sqlalchemy import select

    Base.metadata.create_all(engine)
    with Session.begin() as db:
        seed(db)
        db.add(User(name="evaluation", role="manager", password="disabled"))
        db.flush()
        owner = db.scalar(select(User.id))
    try:
        rag.build()
        index_status = "Ready"
    except Exception as exc:
        index_status = type(exc).__name__
    data = yaml.safe_load((ROOT / "evaluations/datasets/renewals.yaml").read_text())
    report = dict(
        dataset_version=data["version"],
        reference_date=data["reference_date"],
        mode=mode,
        model=os.getenv("CLAUDE_MODEL") if mode == "live" else "deterministic-mock",
        created=datetime.now(UTC).isoformat(),
        index_status=index_status,
        versions=[],
    )
    for ver in ["v1", "v2"] if version == "both" else [version]:
        rows = [evaluate_case(c, ver, mode, owner) for c in data["cases"]]
        checks = defaultdict(list)
        for row in rows:
            for key, value in row["checks"].items():
                checks[key].append(value)
        passed = sum(r["passed"] for r in rows)
        metrics = {key: round(sum(v) / len(v), 4) for key, v in checks.items()}
        metrics.update(
            mean_latency_ms=round(sum(r["latency_ms"] for r in rows) / len(rows), 1),
            input_tokens=sum(r["input_tokens"] for r in rows),
            output_tokens=sum(r["output_tokens"] for r in rows),
        )
        cost = None
        if (
            mode == "live"
            and os.getenv("INPUT_USD_PER_MTOK")
            and os.getenv("OUTPUT_USD_PER_MTOK")
        ):
            cost = (
                metrics["input_tokens"] * float(os.environ["INPUT_USD_PER_MTOK"])
                + metrics["output_tokens"] * float(os.environ["OUTPUT_USD_PER_MTOK"])
            ) / 1e6
        report["versions"].append(
            dict(
                version=ver,
                cases=rows,
                passed=passed,
                pass_rate=round(100 * passed / len(rows), 1),
                metrics=metrics,
                estimated_usd=cost,
            )
        )
    return report


def render_html(report):
    body = "".join(
        f"<h2>{v['version']} · {v['passed']}/{len(v['cases'])}</h2><table><tr><th>Case</th><th>Outcome</th><th>Latency (ms)</th></tr>"
        + "".join(
            f"<tr><td>{html.escape(r['id'])}</td><td>{'Pass' if r['passed'] else html.escape(r['reason'])}</td><td>{r['latency_ms']}</td></tr>"
            for r in v["cases"]
        )
        + "</table>"
        for v in report["versions"]
    )
    return (
        "<!doctype html><meta charset=utf-8><title>SuccessPilot evaluation</title><style>body{font:16px system-ui;margin:4vw}td,th{padding:6px 16px;text-align:left}tr:nth-child(even){background:#f3f3fa}</style><h1>SuccessPilot evaluation</h1><p>"
        + html.escape(report["mode"] + " · " + report["dataset_version"])
        + "</p>"
        + body
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker")
    parser.add_argument("--version", choices=["v1", "v2", "both"], default="both")
    parser.add_argument("--mode", choices=["mock", "live"], default="mock")
    args = parser.parse_args()
    if args.worker:
        if (
            not os.environ.get("DATA_DIR")
            or Path(args.worker).resolve().parent
            != Path(os.environ["DATA_DIR"]).resolve()
            or os.getenv("DATABASE_URL")
            != "sqlite:///" + (Path(os.environ["DATA_DIR"]) / "fixture.db").as_posix()
        ):
            parser.error(
                "Worker requires an isolated fixture. Use the runner without --worker."
            )
        Path(args.worker).write_text(
            json.dumps(worker(args.version, args.mode)), encoding="utf8"
        )
    else:
        report = run_isolated(args.version, args.mode)
        out = ROOT / "evaluations/reports"
        out.mkdir(exist_ok=True)
        for ext, content in (
            ("json", json.dumps(report, indent=2)),
            ("html", render_html(report)),
        ):
            (out / (args.mode + "." + ext)).write_text(content, encoding="utf8")
        print(
            [(v["version"], v["passed"], len(v["cases"])) for v in report["versions"]]
        )
