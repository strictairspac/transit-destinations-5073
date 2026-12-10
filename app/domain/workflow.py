from .destinations import Intent, index_aliases, minute


def apply(command, payload, records, policy, context):
    index = {row["id"]: row for row in records}
    if command == "publish_alias":
        if type(payload.get("edition")) is not int or payload["edition"] != policy["edition"]:
            raise ValueError("词典已换版")
        alias = Intent.parse(payload)
        target = index.get(alias.station)
        if target is None or target.get("closed") is not False:
            raise ValueError("目的站不可用")
        if alias.line and alias.line != target.get("line") or alias.direction and alias.direction != target.get("direction"):
            raise ValueError("词条范围与目的站不一致")
        item = {"alias": alias.alias, "station": alias.station, "line": alias.line, "direction": alias.direction}
        updated = {**policy, "edition": policy["edition"] + 1, "aliases": [*policy["aliases"], item]}
        index_aliases(updated)
        return {"policy": updated, "response": {"edition": updated["edition"], "mapping": item}}
    if command not in {"close_stop", "restore_stop"}:
        raise ValueError("未知站点操作")
    key = payload.get("station")
    if not isinstance(key, str) or key not in index:
        raise ValueError("未知目的站")
    item = index[key]
    revision = item.get("revision", 1)
    if type(payload.get("revision")) is not int or payload["revision"] != revision:
        raise ValueError("站点状态已变化")
    until = minute(payload.get("effective_minute"))
    why = payload.get("reason")
    if not isinstance(why, str) or not 3 <= len(why.strip()) <= 100:
        raise ValueError("必须提供生效原因")
    closed = command == "close_stop"
    if item["closed"] is closed:
        raise ValueError("站点已处于目标状态")
    updated = {**item, "closed": closed, "revision": revision + 1, "changed_minute": until, "reason": why.strip()}
    return {"changes": [updated], "response": {"id": key, "closed": closed, "revision": updated["revision"]}}
