"""Build the group rows from the de-identified Empirica tables."""
import csv
from collections import defaultdict
from pathlib import Path

from .review_agreements import review


def yes(value):
    return value is True or value == "true" or value == "True"


def by_group(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["gameID"]].append(row)
    return groups


def saved_actors(offer):
    """Count a submission or an explicit response. Presence alone is not activity."""
    actors = {offer.get("submittedBy")}
    actors.update(pid for pid, vote in offer["initialVotes"].items() if vote in {"accept", "reject"})
    actors.update(pid for pid, vote in offer["finalVotes"].items()
                  if vote in {"finalize", "reject", "cancel", "continue"})
    return actors


def offer_code(offer, issues):
    choices = offer["options"]
    if choices is None:
        return None
    # Empirica treats an omitted feature as Exclude.
    return "".join(str(choices.get(issue, 1)) for issue in issues)


def saved_settlement(history, roster, points_by_offer):
    """Read the recorded agreement from its votes and app payment evidence."""
    def all_voted(offer, key, value):
        return all(offer[key].get(person["id"]) == value for person in roster)

    for code, offer in reversed(history):
        if code in points_by_offer and all_voted(offer, "initialVotes", "accept") and all_voted(offer, "finalVotes", "finalize"):
            return code
    if history:
        code, last = history[-1]
        if (code in points_by_offer and all_voted(last, "initialVotes", "accept")
                and not (set(last["finalVotes"].values()) & {"continue", "reject", "cancel"})):
            try:
                points = points_by_offer[code]
                if all(round(float(person["bonus"]), 2) == round(float(points[person["roleName"]]), 2)
                       for person in roster):
                    return code
            except (KeyError, ValueError, TypeError):
                pass
    return None


PRIOR_EXPOSURE = Path(__file__).resolve().parents[1] / "data/prior_exposure.csv"


def prior_groups(path=PRIOR_EXPOSURE):
    """Use earlier activity to identify the later groups with a returning participant."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    groups = set()
    for row in rows:
        opened = row["opened_role_earlier"] == "1"
        live = row["checked_in_during_earlier_negotiation"] == "1"
        acted = row["made_offer_or_voted_earlier"] == "1"
        main = row["earlier_study"] == "Main experiment"
        if acted or (opened and (main or live)):
            groups.add(row["group"])
    if len(groups) != len(rows):
        raise ValueError("Check prior_exposure.csv for duplicate groups or missing evidence.")
    return groups


def prepare_groups(tables, evidence, vote_cases, issues, roles, points_spaces):
    """Return one row per analysed group and counts for the sample rules."""
    players = {p["id"]: p for p in tables["player"]}
    links = by_group(tables["playerGame"])
    rounds = by_group(tables["round"])
    stages = by_group(tables["stage"])
    audit_notes = {row["group"]: row for row in evidence}
    returning = prior_groups()
    saved = {row["group"] for row in evidence if row["prior_exposure"]}
    if returning != saved:
        raise ValueError(f"Earlier participation differs for {sorted(returning ^ saved)}")
    vote_review = {row["trial"]: row for row in vote_cases}
    submissions = defaultdict(dict)
    for row in tables["playerStage"]:
        if yes(row.get("submit")):
            submissions[row["stageID"]][row["playerID"]] = row["submitLastChangedAt"]

    group_rows, screening = [], []
    for game in sorted(tables["game"], key=lambda row: row["id"]):
        label, condition = game["id"], game["condition"]
        notes = audit_notes[label]
        prior_exposure = label in returning
        ids = list(dict.fromkeys(row["playerID"] for row in links[label]))
        roster = [players[player] for player in ids]
        assigned_three = yes(game.get("start")) and len(roster) == 3
        distinct_people = len({person["participantIdentifier"] for person in roster}) == 3
        real_study_links = all(person["studyIDFormat"] and not person["developerLink"] for person in roster)
        valid_roster = assigned_three and distinct_people and real_study_links

        round_row = rounds[label][0] if len(rounds[label]) == 1 else {}
        negotiation = next((stage for stage in stages[label] if stage["name"] == "Time To Negotiate"), {})
        preparation = next((stage for stage in stages[label]
                            if stage["name"] == "Read Negotiation Role" and yes(stage.get("started"))), {})
        start = negotiation.get("startedLastChangedAt") if yes(negotiation.get("started")) else None
        end = negotiation.get("endedLastChangedAt") if yes(negotiation.get("ended")) else None
        closed = yes(game.get("ended")) or game.get("status") in {"ended", "terminated"}
        closed_at = (game.get("endedLastChangedAt") or game.get("statusLastChangedAt")) if closed else None
        interrupted_at = notes["interruption_time"]
        app_agreement = yes(round_row.get("agreementReached"))
        _, _, zone, _, _ = points_spaces[condition]
        case = vote_review.get(label)
        recovered_closure = bool(
            interrupted_at is not None and case and case["automatic_agreement_marker"]
            and review(case, in_zone=int(case["package"], 2) in zone, app_outcome_missing=True)[0]
            == "unanimous_acceptance_and_stage_submissions"
        )
        if recovered_closure:
            end = max(submissions[negotiation["id"]][pid] for pid in ids)
        interrupted = interrupted_at is not None and not recovered_closure
        if closed_at is None:
            closed_at = interrupted_at
        quit_at = game.get("forceQuitLastChangedAt")
        if (quit_at is not None and start is not None and end is not None and start <= quit_at < end
                and yes(game.get("forceQuit")) and game.get("quitLog") and not app_agreement):
            end = quit_at
        finished_at = end if end is not None else closed_at
        finished = finished_at is not None

        history = sorted(round_row.get("proposalHistory", []),
                         key=lambda offer: (offer.get("timestamp") or 0, offer["id"]))
        in_time = [o for o in history if start is not None and o["timestamp"] is not None
                   and finished and start <= o["timestamp"] <= finished_at]
        acted = set().union(*(saved_actors(o) for o in in_time)).intersection(ids)
        opened = set()
        for person in roster:
            created_welcome = person.get("hasSeenWelcomeModalLastChangedAt")
            live_entry = (person["id"] in acted and yes(person.get("hasSeenWelcomeModal"))
                          and person["roleMaterialsPresent"] and created_welcome is not None
                          and start is not None and end is not None and start <= created_welcome <= end)
            if yes(person.get("hasSeenReadRoleModal")) or live_entry:
                opened.add(person["id"])

        prep_start = preparation.get("startedLastChangedAt")
        prep_end = preparation.get("endedLastChangedAt") if yes(preparation.get("ended")) else min(
            (value for value in (start, closed_at) if value is not None), default=None,
        )
        prep_only = {
            person["id"] for person in roster if person["id"] not in opened
            and prep_start is not None and prep_end is not None
            and any(prep_start <= t <= prep_end for t in person["heartbeat"])
        }
        active = acted | set(notes["reviewed_activity"]) if start is not None and finished else set()
        strict_base = valid_roster and finished and not prior_exposure and len(opened) == 3
        main = strict_base and not interrupted
        expanded = (valid_roster and finished and not interrupted and not notes["earlier_check_in_or_exposure"]
                    and len(opened | prep_only) == 3)
        screening.append({
            "group": label, "condition": condition, "three_distinct_study_participants": valid_roster,
            "finished": finished, "opened_instructions": len(opened), "active_members": len(active),
            "prior_exposure": prior_exposure, "interrupted": interrupted, "role_opening_itt": main,
            "negotiation_active": main and len(active) == 3, "dashboard_sample": expanded,
        })
        if not (expanded or (interrupted and strict_base)):
            continue

        scored = [(code, offer) for offer in history if offer["submittedBy"] in ids
                  and (code := offer_code(offer, issues)) is not None]
        settlement = None
        if app_agreement:
            packages = points_spaces[condition][0]
            positive = {code: dict(zip(roles, packages[int(code, 2)])) for code, _ in scored if int(code, 2) in zone}
            settlement = saved_settlement(scored, roster, positive)
        group_rows.append({
            "trial": label, "condition": condition, "assigned_three": assigned_three,
            "distinct_participants": distinct_people, "prior_exposure": prior_exposure, "finished": finished,
            "interrupted": interrupted, "role_materials_opened": len(opened), "prep_checkin_only": len(prep_only),
            "negotiating_members": len(active), "app_agreement": None if interrupted_at is not None else app_agreement,
            "outcome_review": None, "agreement_offer": settlement, "recovered_offer": None,
            "proposal_history": [code for code, _ in scored],
        })
    return group_rows, screening
