import asyncio
import json
from contextlib import contextmanager
from time import perf_counter
from typing import TypedDict
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from sqlalchemy import select
from . import actions
from .config import DATA, DB_URL
from .db import Draft, Session, Trace, Workflow
from .llm import EvidenceSelection, pick_mock, response_from, select_live
from .tools import MCP_READ, execute


class State(TypedDict, total=False):
    thread: str
    owner: int
    question: str
    mode: str
    version: str
    mcp: bool
    messages: list
    evidence: list
    call: dict | None
    output: dict
    draft_id: int
    decision: str
    execution: dict
    error: str
    selection: dict
    repairs: int
    can_draft: bool


def trace(s, name, status, ms=0, **details):
    with Session.begin() as db:
        db.add(
            Trace(thread=s["thread"], name=name, status=status, ms=ms, details=details)
        )


def process(s):
    return {"messages": [{"role": "user", "content": s["question"]}], "evidence": []}


def reason(s):
    if len(s["evidence"]) >= 8:
        return {"call": None}
    if s["mode"] == "live":
        try:
            block, usage = select_live(s["messages"], s["version"])
            trace(s, "Claude", "Completed", usage["latency_ms"], **usage)
            if block and block["name"] == "present_evidence":
                try:
                    selection = EvidenceSelection.model_validate(block["input"])
                    count = len(s["evidence"])
                    if selection.primary_index >= count or any(
                        i < 0
                        or i >= count
                        or s["evidence"][i]["name"] != "search_playbook"
                        for i in selection.citation_indices
                    ):
                        raise ValueError("Unknown evidence reference")
                    return {"call": None, "selection": selection.model_dump()}
                except ValueError:
                    if s.get("repairs", 0) >= 1:
                        return {
                            "error": "Claude returned unsupported evidence references."
                        }
                    return {"call": block, "repairs": 1}
            return {"call": block}
        except Exception:
            return {"error": "Claude request failed. Check provider configuration."}
    choice = pick_mock(s["question"], s["evidence"])
    return {
        "call": dict(name=choice[0], input=choice[1], id="mock", type="tool_use")
        if choice
        else None
    }


def run_tool(s):
    call = s["call"]
    start = perf_counter()
    name = call["name"]
    try:
        if name == "present_evidence":
            raise ValueError(
                "Select an existing primary tool index and valid playbook indices. Retry once."
            )
        if name == "draft_outreach" and not s["can_draft"]:
            raise ValueError("Manager access required for outreach")
        if s.get("mcp") and name in MCP_READ:
            from mcp_server.client_demo import call as remote

            _, result = asyncio.run(remote(name, call["input"]))
            transport = "MCP stdio"
        else:
            result = execute(name, call["input"])
            transport = "local"
        trace(
            s, name, "Completed", (perf_counter() - start) * 1000, transport=transport
        )
    except Exception as exc:
        msg = str(exc) if type(exc) is ValueError else "Tool rejected the request"
        result = {"error": msg[:200]}
        trace(s, name, "Failed", (perf_counter() - start) * 1000)
    return {
        "evidence": [
            *s["evidence"],
            {"name": name, "args": call["input"], "result": result},
        ]
    }


def collect(s):
    return {
        "messages": [
            *s["messages"],
            {"role": "assistant", "content": [s["call"]]},
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": s["call"]["id"],
                        "content": json.dumps(s["evidence"][-1]["result"])[:26000],
                    }
                ],
            },
        ]
    }


def validate(s):
    return {
        "output": response_from(
            s["evidence"], s["question"], s.get("selection")
        ).model_dump()
    }


def prepare(s):
    return {
        "draft_id": actions.prepare(s["thread"], s["output"]["proposed_actions"][0])
    }


def review(s):
    interrupt({"review_draft": s["draft_id"]})
    with Session() as db:
        draft = db.get(Draft, s["draft_id"])
        return {"decision": draft.state}


def confirm(s):
    action = interrupt({"execute_draft": s["draft_id"]})
    return {"execution": action}


def dispatch(s):
    if s["execution"].get("cancel"):
        return {"decision": "Rejected"}
    result = actions.deliver(
        s["thread"], s["execution"]["actor"], s["execution"]["version"]
    )
    return {"decision": result}


def finish(s):
    output = dict(s.get("output", {}))
    if s.get("decision"):
        output["approval_status"] = s["decision"]
    return {"output": output}


def fail(s):
    return {
        "output": response_from([], s["question"])
        .model_copy(update={"summary": s["error"], "warnings": [s["error"]]})
        .model_dump()
    }


def build(checkpointer):
    graph = StateGraph(State)
    for name, fn in dict(
        process=process,
        reason=reason,
        tools=run_tool,
        evidence_collection=collect,
        validate=validate,
        prepare=prepare,
        review=review,
        confirm=confirm,
        execute=dispatch,
        finish=finish,
        fail=fail,
    ).items():
        graph.add_node(name, fn)
    graph.add_edge(START, "process")
    graph.add_edge("process", "reason")
    graph.add_conditional_edges(
        "reason",
        lambda s: (
            "fail" if s.get("error") else "tools" if s.get("call") else "validate"
        ),
    )
    graph.add_edge("tools", "evidence_collection")
    graph.add_conditional_edges(
        "evidence_collection",
        lambda s: "validate" if s["call"]["name"] == "draft_outreach" else "reason",
    )
    graph.add_conditional_edges(
        "validate", lambda s: "prepare" if s["output"]["proposed_actions"] else "finish"
    )
    graph.add_edge("prepare", "review")
    graph.add_conditional_edges(
        "review", lambda s: "confirm" if s["decision"] == "Approved" else "finish"
    )
    graph.add_edge("confirm", "execute")
    graph.add_edge("execute", "finish")
    graph.add_edge("finish", END)
    graph.add_edge("fail", END)
    return graph.compile(checkpointer=checkpointer)


@contextmanager
def compiled():
    if DB_URL.startswith("postgresql"):
        from langgraph.checkpoint.postgres import PostgresSaver

        with PostgresSaver.from_conn_string(
            DB_URL.replace("postgresql+psycopg", "postgresql")
        ) as saver:
            saver.setup()
            yield build(saver)
    else:
        from langgraph.checkpoint.sqlite import SqliteSaver

        with SqliteSaver.from_conn_string(str(DATA / "checkpoints.db")) as saver:
            yield build(saver)


def _run(thread, payload, resume):
    config = {"configurable": {"thread_id": thread}, "recursion_limit": 45}
    with compiled() as graph:
        for update in graph.stream(
            Command(resume=payload) if resume else payload,
            config,
            stream_mode="updates",
        ):
            for node in update:
                if node != "__interrupt__":
                    trace({"thread": thread}, node, "Completed")
        snap = graph.get_state(config)
    status = {"review": "Pending Approval", "confirm": "Approved"}.get(
        next(iter(snap.next), ""), "Completed"
    )
    if snap.values.get("error"):
        status = "Failed"
    with Session.begin() as db:
        wf = db.scalar(select(Workflow).where(Workflow.thread == thread))
        wf.status, wf.result = status, snap.values.get("output")
    return status


def invoke(thread, payload, resume=False):
    try:
        return _run(thread, payload, resume)
    except Exception:
        with Session.begin() as db:
            wf = db.scalar(select(Workflow).where(Workflow.thread == thread))
            if wf:
                wf.status = "Failed"
                actions.audit(db, wf.owner, "Workflow failed", thread)
        raise
