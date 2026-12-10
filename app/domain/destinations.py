from collections import defaultdict
from dataclasses import dataclass
import re
import unicodedata


def normalized(value):
    if not isinstance(value, str) or len(value) > 160:
        raise ValueError("目的地名须是短文本")
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold()))


def minute(value):
    if type(value) is not int or not 0 <= value < 1440:
        raise ValueError("分钟应在当日范围内")
    return value


def runs_at(start, end, now):
    if start <= end:
        return start <= now < end
    return now >= start or now < end


@dataclass(frozen=True)
class Intent:
    alias: str
    station: str
    line: str | None
    direction: str | None

    @classmethod
    def parse(cls, row):
        alias = normalized(row.get("alias"))
        if not alias or not isinstance(row.get("station"), str):
            raise ValueError("别名需要目的站")
        return cls(alias, row["station"], row.get("line"), row.get("direction"))


def index_aliases(policy):
    groups = defaultdict(list)
    entries = policy.get("aliases")
    if not isinstance(entries, list) or len(entries) > 2000:
        raise ValueError("词典格式无效")
    seen = set()
    for item in entries:
        entry = Intent.parse(item)
        key = (entry.alias, entry.station, entry.line, entry.direction)
        if key in seen:
            raise ValueError("重复的目的地别名规则")
        seen.add(key)
        groups[entry.alias].append(entry)
    return groups


def candidate_aliases(text, policy, records):
    entries = index_aliases(policy).get(text, [])
    aliases = [(2 + bool(entry.line) + bool(entry.direction), entry) for entry in entries]
    for stop in records:
        try:
            if text == normalized(stop.get("name")):
                aliases.append((5, Intent(text, stop["id"], None, None)))
        except ValueError:
            continue
    return aliases
