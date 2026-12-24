"""As-of inventory reconstruction using only information available at the target date."""

from __future__ import annotations

import pandas as pd


class NoSnapshotAvailable(RuntimeError):
    pass


def reconstruct_inventory_asof(
    snapshots: pd.DataFrame,
    events: pd.DataFrame | None,
    asof: pd.Timestamp,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Return stations present at ``asof`` plus a report of what was excluded.

    - Base = latest snapshot with snapshot_date <= asof. If none exists this raises: a later
      (e.g., current) snapshot must not stand in for an earlier date.
    - Events apply only if event_date <= asof AND known_at_utc is present and <= asof.
      Events without known_at_utc are excluded (counted), never assumed available.
    - Only 'opened'/'closed' change membership; attribute changes are not applied here.
    """
    asof = pd.Timestamp(asof)
    asof_utc = asof.tz_localize("UTC") if asof.tzinfo is None else asof.tz_convert("UTC")
    snaps = snapshots.copy()
    snaps["snapshot_date"] = pd.to_datetime(snaps["snapshot_date"])
    eligible = snaps[snaps["snapshot_date"] <= asof.tz_localize(None)]
    if eligible.empty:
        raise NoSnapshotAvailable(
            f"no inventory snapshot on or before {asof.date()}; a later snapshot is not a "
            f"valid substitute"
        )
    base_date = eligible["snapshot_date"].max()
    base = eligible[eligible["snapshot_date"] == base_date]
    present = set(base["station_id"])
    report = {"events_applied": 0, "events_excluded_unknown_known_at": 0,
              "events_excluded_not_yet_known": 0, "events_excluded_after_asof": 0}
    if events is not None and len(events):
        ev = events.copy()
        ev["event_date"] = pd.to_datetime(ev["event_date"])
        ev["known_at_utc"] = pd.to_datetime(ev["known_at_utc"], utc=True, errors="coerce")
        ev = ev[ev["event_date"] > base_date]
        after = ev["event_date"] > asof.tz_localize(None)
        report["events_excluded_after_asof"] = int(after.sum())
        ev = ev[~after]
        unknown = ev["known_at_utc"].isna()
        report["events_excluded_unknown_known_at"] = int(unknown.sum())
        ev = ev[~unknown]
        late = ev["known_at_utc"] > asof_utc
        report["events_excluded_not_yet_known"] = int(late.sum())
        ev = ev[~late].sort_values(["event_date", "known_at_utc"])
        for _, r in ev.iterrows():
            if r["event_type"] == "opened":
                present.add(r["station_id"])
            elif r["event_type"] == "closed":
                present.discard(r["station_id"])
            report["events_applied"] += 1
    out = base[base["station_id"].isin(present)].copy()
    out["reconstructed_from_event_only"] = False
    new_ids = sorted(present - set(base["station_id"]))
    if new_ids:  # opened after the base snapshot: membership known, attributes unknown (NaN)
        added = pd.DataFrame({"station_id": new_ids, "reconstructed_from_event_only": True})
        out = pd.concat([out, added], ignore_index=True)
    out.attrs["base_snapshot_date"] = str(base_date.date())
    return out, report
