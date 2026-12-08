"""Remove identity and calendar time from a Main-study export.

Use only inside the private archive. This step retains group, player, stage and
offer records in the supplied export scope. It does not choose analysis groups,
score offers or assign outcomes. It drops free text, URLs and direct IDs.
"""
from datetime import datetime
import json
from random import SystemRandom
import re


ROLES = {"Party A", "Party B", "Party C"}
VOTES = {"accept", "reject", "finalize", "continue", "cancel"}
RANDOM = SystemRandom()


def unpack(value, default):
    if not value:
        return default
    return json.loads(value) if isinstance(value, str) else value


def milliseconds(value):
    if not value:
        return None
    if isinstance(value, (int, float)):
        return value
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000


def random_labels(ids, prefix):
    items = sorted(set(ids))
    RANDOM.shuffle(items)
    return {value: f"{prefix}{i:05d}" for i, value in enumerate(items, 1)}


def deidentify(tables, groups, issues, condition_labels):
    """Return safe tables and a private mapping needed to attach study evidence."""
    links = [row for row in tables["playerGame"] if row["gameID"] in groups]
    people = random_labels([row["playerID"] for row in links], "P")
    players = [row for row in tables["player"] if row["id"] in people]
    subjects = random_labels(
        [row.get("participantIdentifier", "").strip().lower() for row in players if row.get("participantIdentifier")], "S",
    )
    stages = [row for row in tables["stage"] if row["gameID"] in groups]
    stage_ids = random_labels([row["id"] for row in stages], "E")
    shift = RANDOM.randrange(-1_500_000_000_000, -500_000_000_000)

    def time(value):
        at = milliseconds(value)
        return at + shift if at is not None else None

    def shape(rows, fields):
        return {key: rows[key] for key in fields if key in rows}

    def safe_window(row):
        return {key: time(row.get(key)) for key in (
            "startLastChangedAt", "endedLastChangedAt", "statusLastChangedAt",
            "startedLastChangedAt", "forceQuitLastChangedAt",
        ) if row.get(key)}

    def safe_offer(offer, local_id):
        choices = offer.get("options")
        out = {"id": local_id, "timestamp": time(offer.get("timestamp")),
               "submittedBy": people.get(offer.get("submittedBy")),
               "options": ({key: value for key, value in choices.items()
                           if key in issues and str(value) in {"0", "1"}}
                           if isinstance(choices, dict) and set(choices).issubset(issues)
                           and all(str(value) in {"0", "1"} for value in choices.values()) else None)}
        for name in ("initialVotes", "finalVotes"):
            out[name] = {people[key]: value for key, value in (offer.get(name) or {}).items()
                         if key in people and value in VOTES}
        if offer.get("agreedAt"):
            out["agreedAt"] = True
        return out

    safe_rounds = []
    for row in tables["round"]:
        if row["gameID"] not in groups:
            continue
        history = unpack(row.get("proposalHistory"), [])
        order = sorted({str(offer.get("id", "")) for offer in history})
        offer_ids = {key: num for num, key in enumerate(order)}
        safe_rounds.append({
            "gameID": groups[row["gameID"]],
            **shape(row, ("agreementReached",)),
            "proposalHistoryLastChangedAt": time(row.get("proposalHistoryLastChangedAt")),
            "proposalHistory": [safe_offer(offer, offer_ids[str(offer.get("id", ""))]) for offer in history],
        })

    safe_players = []
    for row in players:
        original_id = (row.get("participantIdentifier") or "").strip().lower()
        scorecard = unpack(row.get("roleScoresheet"), {})
        safe_players.append({
            "id": people[row["id"]], "participantIdentifier": subjects.get(original_id),
            "studyIDFormat": bool(re.fullmatch(r"[a-f0-9]{24}", original_id)),
            "developerLink": bool(unpack(row.get("urlParams"), {}).get("devKey")),
            "roleName": row.get("roleName") if row.get("roleName") in ROLES else None,
            "roleMaterialsPresent": bool(scorecard and row.get("roleNarrative")),
            "heartbeat": [time(value) for value in unpack(row.get("heartbeat"), []) if type(value) in (float, int)],
            "hasSeenWelcomeModalLastChangedAt": time(row.get("hasSeenWelcomeModalLastChangedAt")),
            **shape(row, ("hasSeenReadRoleModal", "hasSeenWelcomeModal", "bonus")),
        })

    games = []
    for row in tables["game"]:
        if row["id"] not in groups:
            continue
        settings = unpack(row.get("treatment"), {})
        games.append({
            "id": groups[row["id"]], "condition": condition_labels[row["treatmentName"]],
            "negotiateTime": settings.get("negotiateTime"),
            **shape(row, ("start", "ended", "status", "forceQuit")),
            **safe_window(row),
            "quitLog": [{"by": people.get(event.get("by")), "event": "initiated"}
                        for event in unpack(row.get("quitLog"), [])
                        if event.get("event") == "initiated" and event.get("by") in people],
        })

    output = {"game": games, "player": safe_players, "round": safe_rounds}
    output["playerGame"] = [{"gameID": groups[r["gameID"]], "playerID": people[r["playerID"]]} for r in links]
    output["stage"] = [
        {"id": stage_ids[r["id"]], "gameID": groups[r["gameID"]],
         **shape(r, ("name", "started", "ended", "duration")), **safe_window(r)}
        for r in stages if r.get("name") in {"Read Negotiation Role", "Ready To Negotiate", "Time To Negotiate"}
    ]
    output["playerStage"] = [
        {"stageID": stage_ids[r["stageID"]], "playerID": people[r["playerID"]],
         **shape(r, ("submit",)), "submitLastChangedAt": time(r.get("submitLastChangedAt"))}
        for r in tables.get("playerStage", []) if r["stageID"] in stage_ids and r["playerID"] in people
    ]
    return output, people, time
