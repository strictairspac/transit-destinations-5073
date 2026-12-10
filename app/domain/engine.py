from .destinations import candidate_aliases, minute, normalized, runs_at


def evaluate(query, records, policy, context):
    text = normalized(query.get("text", ""))
    direction = query.get("direction")
    if direction is not None and direction not in ("in", "out"):
        raise ValueError("方向未知")
    line = query.get("line")
    if line is not None and (not isinstance(line, str) or not line):
        raise ValueError("线路无效")
    now = minute(query.get("minute"))
    accessible = query.get("step_free", False)
    if type(accessible) is not bool:
        raise ValueError("无台阶要求须为布尔值")
    if not text:
        return {"items": [], "status": "ask_destination", "edition": policy["edition"]}
    stops = {stop["id"]: stop for stop in records}
    matched = {}
    for priority, intent in candidate_aliases(text, policy, records):
        row = stops.get(intent.station)
        if row is None or row.get("closed") is not False:
            continue
        if line and row.get("line") != line or direction and row.get("direction") != direction:
            continue
        if intent.line and row.get("line") != intent.line or intent.direction and row.get("direction") != intent.direction:
            continue
        if accessible and row.get("step_free") is not True:
            continue
        try:
            start, end = (minute(row[part]) for part in ("start", "end"))
            if not runs_at(start, end, now):
                continue
            item = {"id": row["id"], "name": row["name"], "line": row["line"],
                    "direction": row["direction"], "window": [start, end], "evidence": intent.alias}
        except (KeyError, ValueError):
            continue
        if row["id"] not in matched or priority > matched[row["id"]][0]:
            matched[row["id"]] = (priority, item)
    ordered = sorted(matched.values(), key=lambda pair: (-pair[0], pair[1]["id"]))
    if len(ordered) > 1 and ordered[0][0] == ordered[1][0]:
        options = [{"line": item["line"], "direction": item["direction"]}
                   for score, item in ordered if score == ordered[0][0]]
        return {"items": [], "status": "ask_direction", "options": options, "edition": policy["edition"]}
    return {"items": [item for _, item in ordered], "status": "resolved" if ordered else "no_service",
            "edition": policy["edition"]}
