#!/usr/bin/env python3
"""Render a structured learning plan JSON file as a standalone HTML growth map."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path


REQUIRED_TEXT = ("title", "learner", "start_state", "goal_state", "time_budget", "today_win")
REQUIRED_LISTS = (
    "methodologies",
    "diagnosis",
    "knowledge_tree",
    "task_tree",
    "final_deliverables",
    "toolbelt",
    "validation_standards",
    "review_rules",
)
REQUIRED_PHASE_TEXT = ("id", "title", "duration", "ability", "deliverable", "pass_criteria")


def validate_plan(plan: dict) -> list[str]:
    errors: list[str] = []
    if type(plan.get("schema_version")) is not int or plan.get("schema_version") != 2:
        errors.append("schema_version must be 2")
    total_days = plan.get("total_days")
    if not isinstance(total_days, int) or isinstance(total_days, bool) or total_days < 1:
        errors.append("total_days must be a positive integer")
    for key in REQUIRED_TEXT:
        if not isinstance(plan.get(key), str) or not plan[key].strip():
            errors.append(f"{key} must be a non-empty string")

    phases = plan.get("phases")
    if not isinstance(phases, list) or not 4 <= len(phases) <= 6:
        errors.append("phases must contain 4-6 items")
        phases = []
    ids: set[str] = set()
    for index, phase in enumerate(phases, 1):
        if not isinstance(phase, dict):
            errors.append(f"phase {index} must be an object")
            continue
        for key in REQUIRED_PHASE_TEXT:
            if not isinstance(phase.get(key), str) or not phase[key].strip():
                errors.append(f"phase {index}.{key} must be a non-empty string")
        phase_id = phase.get("id")
        if isinstance(phase_id, str):
            if phase_id in ids:
                errors.append(f"phase id {phase_id!r} is duplicated")
            ids.add(phase_id)
        tasks = phase.get("tasks")
        if not isinstance(tasks, list) or not tasks or not all(
            isinstance(item, str) and item.strip() for item in tasks
        ):
            errors.append(f"phase {index}.tasks must contain non-empty strings")

    for key in REQUIRED_LISTS:
        value = plan.get(key)
        if not isinstance(value, list) or not value or not all(
            isinstance(item, str) and item.strip() for item in value
        ):
            errors.append(f"{key} must contain non-empty strings")
    groups = plan.get("action_groups")
    if not isinstance(groups, list) or not groups:
        errors.append("action_groups must contain at least one group")
        groups = []
    linked = any(isinstance(group, dict) and "phase_id" in group for group in groups)
    budgeted = any(isinstance(group, dict) and "budget_minutes" in group for group in groups)
    phase_order = []
    expected_start = 1
    for index, group in enumerate(groups, 1):
        if not isinstance(group, dict):
            errors.append(f"action group {index} must be an object")
            continue
        if not isinstance(group.get("label"), str) or not group["label"].strip():
            errors.append(f"action group {index}.label must be a non-empty string")
        if linked:
            phase_id = group.get("phase_id")
            if not isinstance(phase_id, str) or phase_id not in ids:
                errors.append(f"action group {index}.phase_id must refer to a phase")
            elif not phase_order or phase_id != phase_order[-1]:
                phase_order.append(phase_id)
        start, end = group.get("start_day"), group.get("end_day")
        if not isinstance(start, int) or isinstance(start, bool) or start != expected_start:
            errors.append(f"action group {index}.start_day must be {expected_start}")
        if not isinstance(end, int) or isinstance(end, bool) or not isinstance(start, int) or end < start:
            errors.append(f"action group {index}.end_day must be at least start_day")
        elif isinstance(total_days, int) and end > total_days:
            errors.append(f"action group {index}.end_day exceeds total_days")
        if isinstance(end, int) and not isinstance(end, bool):
            expected_start = end + 1
        tasks = group.get("tasks")
        if not isinstance(tasks, list) or not tasks:
            errors.append(f"action group {index}.tasks must contain tasks")
            continue
        effort = 0
        for task_index, task in enumerate(tasks, 1):
            if not isinstance(task, dict):
                errors.append(f"action group {index} task {task_index} must be an object")
                continue
            for key in ("title", "output", "check"):
                if not isinstance(task.get(key), str) or not task[key].strip():
                    errors.append(f"action group {index} task {task_index}.{key} must be a non-empty string")
            minutes = task.get("minutes")
            if not isinstance(minutes, int) or isinstance(minutes, bool) or minutes < 1:
                errors.append(f"action group {index} task {task_index}.minutes must be positive")
            else:
                effort += minutes
        if budgeted:
            budget = group.get("budget_minutes")
            if type(budget) is not int or budget < 1:
                errors.append(f"action group {index}.budget_minutes must be a positive integer")
            elif effort > budget:
                errors.append(f"action group {index} needs {effort} minutes, exceeds budget of {budget}")
    if linked and phase_order != [p.get("id") for p in phases if isinstance(p, dict)]:
        errors.append("action groups must cover all phases in order")
    if isinstance(total_days, int) and not isinstance(total_days, bool) and expected_start != total_days + 1:
        errors.append("action_groups must cover every day through total_days")
    review = plan.get("review_questions")
    if not isinstance(review, dict) or any(not isinstance(review.get(key), str) or not review[key].strip() for key in ("daily", "weekly")):
        errors.append("review_questions must include daily and weekly questions")
    return errors


def render(plan: dict) -> str:
    data = json.dumps(plan, ensure_ascii=False).replace("<", "\\u003c")
    title = html.escape(plan["title"])
    key = json.dumps([plan["title"], plan["learner"], plan["action_groups"]],
                     ensure_ascii=False, sort_keys=True).encode()
    fingerprint = hashlib.sha256(key).hexdigest()[:24]
    template = (Path(__file__).resolve().parents[1] / "assets/growth-map.html").read_text(encoding="utf-8")
    head, tail = template.split("__DATA__", 1)
    return head.replace("__TITLE__", title) + data + tail.replace("__PROGRESS_KEY__", fingerprint)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="Learning plan JSON file")
    parser.add_argument("output", type=Path, help="Destination HTML file")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        parser.error(f"cannot read plan JSON: {exc}")
    if not isinstance(plan, dict):
        parser.error("plan JSON root must be an object")
    errors = validate_plan(plan)
    if errors:
        parser.error("invalid plan: " + "; ".join(errors))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render(plan), encoding="utf-8")
    print(args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
