"""
Phone alerts (update 50): the site's best edges are about timing (late injury news, lines that haven't moved),
so each build posts the new ones to a Discord channel the moment they appear.

Setup: Discord channel -> Edit Channel -> Integrations -> Webhooks -> New Webhook -> Copy Webhook URL, then
GitHub repo -> Settings -> Secrets and variables -> Actions -> New repository secret DISCORD_WEBHOOK. No secret
= no alerts (and nothing breaks). The URL lives only in that secret.

What gets sent (each thing once; data/alerts_state.json remembers what was sent):
  * injury news: a player newly ruled out, with the teammate plays whose lines haven't moved yet
  * a new injury-news single / parlay
  * Kalshi lagging the books: only once that tracker has earned a stake
  * a player pick that turns GOOD PRICE (carries a stake: its chance beats the price and its kind of pick has
    earned one) before its game tips; once per player / stat / side a day, all new ones in one message
  * a morning recap (first build after 9 AM CT): last night's results in units and dollars (1U = $100)
  * the site's picks (Nov 24): the 3x slip and Best 5 on Kalshi ~40 minutes before the first of their games tips,
    the 3x slip again when it locks if its legs changed since, and both results in the morning recap
  * a one-time "connected" message the first time the secret works
  * logging gaps (Nov 30): the hourly tipster logger needs the user's Mac awake. When a logger run can't reach
    the Mac it dispatches notify.yml (`python scripts/alerts.py mac_asleep`), which posts a wake-up message
    once a day. Fallback: the first build after 4 PM CT on a game day with no tipster picks logged yet and the
    first tip still ahead posts the same kind of message (once a day; skipped if the Mac alert already went out).
"""

from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parent.parent / "data"
STATE = ROOT / "alerts_state.json"
SITE = "https://llslumpll.github.io/nba-prop-board/"
CT = ZoneInfo("America/Chicago")
UNIT_USD = 100
MAX_LEN = 1900   # Discord's limit is 2000 characters per message
STAT = {"pts": "PTS", "reb": "REB", "ast": "AST", "fg3m": "3PM", "pra": "PRA", "pr": "P+R", "pa": "P+A", "ra": "R+A"}
SRC = {"prizepicks": "PrizePicks", "kalshi": "Kalshi", "fanduel": "FanDuel"}


def _url() -> str | None:
    u = (os.environ.get("DISCORD_WEBHOOK") or "").strip()
    return u if u.startswith("https://") else None


def _load() -> dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:  # noqa: BLE001
        return {"sent": {}}


def _save(st: dict, now: datetime) -> None:
    cut = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    st["sent"] = {k: v for k, v in st.get("sent", {}).items() if v[:10] >= cut}
    STATE.write_text(json.dumps(st, indent=1, sort_keys=True))


def _post(url: str, text: str) -> bool:
    body = json.dumps({"content": text[:MAX_LEN], "username": "Prop Edge NBA", "allowed_mentions": {"parse": []}}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "User-Agent": "prop-edge-alerts"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return 200 <= r.status < 300
    except Exception as e:  # noqa: BLE001
        print(f"Alert not sent: {str(e)[:120]}")
        return False


def _ct(ts) -> str:
    d = ts if isinstance(ts, datetime) else datetime.fromisoformat(str(ts).replace(" UTC", "+00:00").replace("Z", "+00:00"))
    return d.astimezone(CT).strftime("%-I:%M %p CT")


def _money(u: float) -> str:
    return f"{u:+.2f}U ({'+' if u >= 0 else '-'}${abs(u) * UNIT_USD:,.0f})"


def news_messages(date: str, now: datetime) -> list[tuple[str, str]]:
    import news
    evs = news.load_date(date)
    news.mark_counted(evs)
    out = []
    for ev in sorted(evs.values(), key=lambda e: e["seen_at"]):
        if now >= datetime.fromisoformat(ev["tip_utc"]):
            continue
        plays = [b for b in ev["plays"] if b.get("counted", True) and not b.get("moved")]
        if not plays:
            continue
        lines = [f"🚨 **{ev['player']} ({ev['team']}) ruled {(ev.get('status') or 'OUT').upper()}** vs {ev['opp']} · tip {_ct(ev['tip_utc'])}",
                 "Teammates whose lines haven't moved yet:"]
        for b in plays[:6]:
            lines.append(f"• **{b['player']} {b['call']} {b['line']:g} {STAT.get(b['stat'], b['stat'])}** ({SRC.get(b.get('src'), b.get('src') or '')})"
                         f" — {b['bump']:+.1f} without him over {b['n_wo']} games")
        s = news.summary(None)
        lines.append(f"News plays so far: {s.get('hits', 0)}/{s.get('n', 0)}"
                     + (" · stake earned: 0.5U" if s.get("earned") else " · tracking, no stake yet"))
        lines.append(SITE)
        out.append((f"news|{ev['id']}", "\n".join(lines)))
    return out


def parlay_messages(date: str) -> list[tuple[str, str]]:
    import parlays
    out = []
    for pid, r in sorted(parlays.load_date(date).items()):
        if r["family"] != "news" or r.get("status") != "pending" or r.get("locked_at"):
            continue
        legs = "\n".join(f"• {l['label']}" + (f" ({l['news_out']} out)" if l.get("news_out") else "") for l in r["legs"])
        what = "single" if r["size"] == 1 else f"{r['size']}-leg parlay"
        stake = f"{r['stake']:g}U" if r.get("stake") else "tracking only, no stake"
        key = f"parlay|{date}|{pid}|" + "|".join(l["key"] + l.get("call", "") for l in r["legs"])
        out.append((key, f"🎟️ **New injury-news {what}** · locks {_ct(r['first_tip'])} · {stake}\n{legs}\n{SITE}parlays.html"))
    return out


def lag_messages(date: str) -> list[tuple[str, str]]:
    import market
    s = market.lag_summary(date)
    if not s.get("earned"):
        return []
    out = []
    for r in s["today"][:8]:
        if not r.get("cost"):
            continue
        books = ", ".join(f"{SRC.get(b, b)} {v:g}" for b, v in r["books"].items())
        out.append((f"lag|{r['game_id']}|{r['player']}|{r['stat']}",
                    f"📉 **Kalshi lagging: {r['label']}** — {r['bet']} at {r['cost'] * 100:.0f}% · books: {books} · tip {_ct(r['tip_utc'])} · 0.5U\n{SITE}games.html"))
    return out


def good_price_messages(res: dict | None, now: datetime) -> list[tuple[str, str]]:
    """Every open player pick carrying a stake (shown as GOOD PRICE on the site), one message for the new ones."""
    if not res:
        return []
    picks = [p for s in res.get("picks", {}).values() for p in s
             if (p.get("units") or 0) > 0 and not p.get("started") and not p.get("skip")
             and now < (p["tip_utc"] if isinstance(p["tip_utc"], datetime) else datetime.fromisoformat(str(p["tip_utc"])))]
    out = []
    for p in sorted(picks, key=lambda p: (-(p.get("units") or 0), -(p.get("chance") or 0))):
        key = f"good|{p['date']}|{p['game_id']}|{p['player']}|{p['stat']}|{p['side']}"
        need = p.get("break_even")
        out.append((key, f"• **{p['player']} {p['side']} {p['line']:g} {STAT.get(p['stat'], p['stat'].upper())}** "
                         f"({SRC.get(p.get('source'), p.get('source') or '')}) · **{p['units']:g}U** · our chance {100 * p['chance']:.0f}%"
                         + (f" vs {100 * need:.0f}% needed" if need else "")
                         + (f" · picks like this {p['rec']}" if p.get("rec") else "")
                         + f" · tip {_ct(p['tip_utc'])}"))
    return out


SITE_PICKS_LEAD = timedelta(minutes=40)


def _jload(name: str) -> dict:
    try:
        return json.loads((ROOT / "tipsters" / name).read_text())
    except Exception:  # noqa: BLE001
        return {}


def _am(p: float) -> str:
    if not p or p <= 0 or p >= 1:
        return ""
    return f"{-round(100 * p / (1 - p)):+d}" if p >= 0.5 else f"+{round(100 * (1 - p) / p)}"


def _leg(l: dict) -> str:
    return f"{l['player']} {l['rung']}+ {STAT.get(l['stat'], l['stat'])} · Kalshi {round(100 * l['ask'])}% ({_am(l['ask'])}) · {l.get('team')} vs {l.get('opp')}"


def _tipdt(l: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(str(l.get("tip")).replace("Z", "+00:00"))
    except ValueError:
        return None


def site_pick_messages(date: str, now: datetime, sent: dict) -> list[tuple[str, str]]:
    """The 3x slip + Best 5 on Kalshi, once ~40 minutes before the first of their games tips; the 3x slip again
    when it locks, only if its legs changed after that message went out."""
    tx = _jload("triple.json").get(date) or {}
    bk = _jload("bestk.json").get(date) or {}
    legs = (tx.get("legs") or []) + (bk.get("legs") or [])
    tips = [t for t in (_tipdt(l) for l in legs) if t]
    if not tips:
        return []
    first = min(tips)
    out = []
    sig = lambda ls: "|".join(sorted(f"{l['player']}:{l['stat']}:{l['rung']}" for l in ls))
    if first - SITE_PICKS_LEAD <= now < first + timedelta(minutes=30):
        lines = [f"🎯 **Tonight's site picks** · first tip {first.astimezone(CT):%-I:%M %p} CT"]
        if tx.get("legs"):
            lines.append(f"**3x slip** · about {tx['quote_est']:.1f}x on Kalshi · cashes ~{round(100 * tx['chance'])}% · 0.5U ($50) suggested")
            lines += [f"• {_leg(l)}" for l in tx["legs"]]
        if bk.get("legs"):
            lines.append("**Best 5 on Kalshi** · straight bets, 1U ($100) or less each")
            lines += [f"• {_leg(l)} · really hits ~{round(100 * l['est'])}%" for l in bk["legs"]]
        lines.append("Legs can still change until they tip: check the site before betting.")
        lines.append(f"{SITE}#triple")
        out.append((f"sitepicks|{date}", "\n".join(lines)))
        tsig = sig(tx.get("legs") or [])
        if f"sitepicks|{date}" not in sent:
            out.append((f"tripsig|{date}|{tsig}", ""))   # remember what the first message showed (not posted)
    if tx.get("locked") and tx.get("legs") and f"sitepicks|{date}" in sent:
        tsig = sig(tx["legs"])
        if not any(k.startswith(f"tripsig|{date}|") and k.endswith(tsig) for k in sent):
            lines = [f"🔒 **3x slip locked, legs changed** · about {tx['quote_est']:.1f}x on Kalshi · cashes ~{round(100 * tx['chance'])}%"]
            lines += [f"• {_leg(l)}" for l in tx["legs"]]
            lines.append(f"{SITE}#triple")
            out.append((f"triplelock|{date}", "\n".join(lines)))
    return out


def openline_messages(date: str, now: datetime, sent: dict) -> list:
    """Update 118: Game Best 5 and Best Value props as soon as the site first makes them (the opening line), since
    that's where those lists do best. One message per batch of new picks; tracking only (no stakes before ~Dec 21)."""
    import openlines as OL
    import predictions as P
    import provenpicks as PP
    allr = OL.rows(P.load_all(), P.load_all(True))
    rec = {k: PP._stat([{"hit": r["hit"], "p": r["p"]} for r in allr if r["kind"] == k and r["hit"] is not None]) for k in OL.KINDS}
    new = []
    for r in allr:
        if r["date"] != date or r["kind"] not in ("open_g5", "open_pv") or r["status"] == "graded":
            continue
        try:
            if r.get("tip") and now >= datetime.fromisoformat(str(r["tip"]).replace("Z", "+00:00")):
                continue
        except ValueError:
            pass
        k = f"openline|{r['key']}"
        if k not in sent:
            new.append((k, r))
    if not new:
        return []
    lines = ["📈 **Opening-line picks** · bet before the line moves (tracking only, no stake yet)"]
    for kind, head in (("open_g5", "Game Best 5"), ("open_pv", "Best Value props")):
        rs = [r for _, r in new if r["kind"] == kind]
        if not rs:
            continue
        s = rec[kind]
        lines.append(f"**{head}** · at the open this season {s['w']}-{s['l']}, {s['u']:+.1f}U ({s['status']})")
        for r in rs[:10]:
            lines.append(f"• {r['what']} · {r['src']} {r['odds']}" + (f" · now {r['moved']:g}" if r.get("moved") is not None else ""))
    lines.append(f"{SITE}history.html")
    return [([k for k, _ in new], "\n".join(lines))]


LOG_CHECK_HOUR_CT = 16   # after the 11:47 AM - 3:47 PM logger runs; 4:47 and 5:47 PM are still ahead
LAST_LOGGER_RUN = "5:47 PM CT"


def mac_asleep_text(date: str) -> str:
    return (f"😴 **Tipster logger can't reach your Mac** ({date}). It needs the Mac awake with the Claude app open "
            f"to read X. Wake it before the next run (hourly at :47, last at {LAST_LOGGER_RUN}). "
            "If it's later than that, open Claude and say \"log today's tipster picks\".")


def logging_gap_message(sl: dict, now: datetime, sent: dict) -> tuple[str, str] | None:
    """Fallback for a whole afternoon with nothing logged (game days only, before the first tip)."""
    date, games = sl.get("date"), sl.get("games") or []
    if not date or not games:
        return None
    date = str(date)
    local = now.astimezone(CT)
    if local.hour < LOG_CHECK_HOUR_CT or local.strftime("%Y-%m-%d") != date:
        return None
    tips = [g["tip_utc"] if isinstance(g["tip_utc"], datetime) else datetime.fromisoformat(str(g["tip_utc"])) for g in games]
    if now >= min(tips) or f"macasleep|{date}" in sent:
        return None
    try:
        picks = json.loads((ROOT / "tipsters" / "picks.json").read_text()).get("picks", [])
    except Exception:  # noqa: BLE001
        return None
    if any(str(r.get("date")) == date for r in picks):
        return None
    return (f"nolog|{date}", f"⚠️ **No tipster picks logged yet today** ({date}, first tip {_ct(min(tips))}). "
                             f"Your Mac was probably asleep during the logger runs. Wake it and keep the Claude app open "
                             f"(runs at :47 each hour, last at {LAST_LOGGER_RUN}); if it's later than that, open Claude and "
                             "say \"log today's tipster picks\".")


def mac_asleep(now: datetime | None = None) -> str:
    """notify.yml entry point: one wake-up message a day (the slate date in New York)."""
    now = now or datetime.now(timezone.utc)
    url = _url()
    if not url:
        return "no webhook"
    date = now.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    st = _load()
    sent = st.setdefault("sent", {})
    if f"macasleep|{date}" in sent:
        return "already sent today"
    if not _post(url, mac_asleep_text(date)):
        return "post failed"
    sent[f"macasleep|{date}"] = now.strftime("%Y-%m-%d %H:%M UTC")
    _save(st, now)
    return "sent"


def recap_message(now: datetime) -> tuple[str, str] | None:
    """Once a day, the first build after 9 AM CT: yesterday's slate."""
    local = now.astimezone(CT)
    if local.hour < 9:
        return None
    y = (local - timedelta(days=1)).strftime("%Y-%m-%d")
    import news
    import parlays
    import predictions
    ps = [p for p in predictions.load_date(y).values() if p.get("status") == "graded" and p.get("hit") is not None]
    pz = [r for r in parlays.load_date(y).values() if r.get("status") == "graded"]
    if not ps and not pz:
        return None
    lines = [f"🌅 **Recap {y}**"]
    if ps:
        h = sum(1 for p in ps if p["hit"])
        st = [p for p in ps if (p.get("units") or 0) > 0]
        u = sum(p["units"] * (((1 / p["break_even"]) - 1) if p["hit"] else -1) for p in st if p.get("break_even"))
        lines.append(f"Player picks: {h}/{len(ps)} ({100 * h / len(ps):.1f}%) · staked picks {_money(u)}")
    main = [r for r in pz if r["family"] != "news"]
    if main:
        u = sum(r.get("staked_units", r.get("units")) or 0 for r in main)
        lines.append(f"Parlays: {sum(1 for r in main if r['hit'])}/{len(main)} cashed · {_money(u)}")
    nz = [r for r in pz if r["family"] == "news"]
    if nz:
        lines.append(f"News parlays (tracking): {sum(1 for r in nz if r['hit'])}/{len(nz)}")
    nd = [b for ev in news.load_date(y).values() for b in ev["plays"] if b.get("result") in ("hit", "miss")]
    if nd:
        lines.append(f"News plays: {sum(1 for b in nd if b['result'] == 'hit')}/{len(nd)}")
    try:  # the user's own bets (mybets.py), in units and dollars
        mb = json.loads((ROOT / "mybets.json").read_text())
        mine = [g for g in mb.get("rows", []) if g.get("date_iso") == y and g.get("result") in ("hit", "miss")]
        if mine:
            u = sum(g["pl"] for g in mine)
            lines.append(f"**Your bets: {sum(1 for g in mine if g['result'] == 'hit')}/{len(mine)} · {_money(u)}** "
                         f"(season {mb.get('hits', 0)}/{mb.get('n', 0)} · {_money(mb.get('units', 0))})")
    except Exception:  # noqa: BLE001
        pass
    try:  # the site's picks (3x slip, Best 5 on Kalshi)
        import dataio
        import triple
        import bestk
        box = dataio.load_box()
        td = local.strftime("%Y-%m-%d")
        ts = triple.summary(box, td)
        t = next((n for n in [ts.get("last")] if n and n["date"] == y), None)
        if t:
            got = sum(l["res"] == "hit" for l in t["legs"])
            lines.append(f"**3x slip: {'CASHED ✅' if t['hit'] else 'missed ❌'}** ({got}/{len(t['legs'])} legs) · "
                         f"{_money((t['quote_est'] - 1) * 0.5 if t['hit'] else -0.5)} at 0.5U · record {ts['rec']['w']}/{ts['rec']['n']}")
        bs = bestk.summary(box, td)
        b = next((n for n in [bs.get("last")] if n and n["date"] == y), None)
        if b:
            g = [l for l in b["legs"] if l["res"] in ("hit", "miss")]
            u = sum(((1 - l["ask"]) / l["ask"]) if l["res"] == "hit" else -1 for l in g)
            lines.append(f"**Best 5 on Kalshi: {sum(l['res'] == 'hit' for l in g)}-{sum(l['res'] == 'miss' for l in g)}** · "
                         f"{_money(u)} at 1U each · season {bs['rec']['w']}-{bs['rec']['n'] - bs['rec']['w']} {_money(bs['rec']['u'])}")
    except Exception as e:  # noqa: BLE001
        print(f"Recap site picks failed: {e}")
    lines.append(SITE)
    return (f"recap|{y}", "\n".join(lines))


def run(sl: dict, now: datetime | None = None, res: dict | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    url = _url()
    if not url:
        return {"enabled": False}
    st = _load()
    sent = st.setdefault("sent", {})
    stamp = now.strftime("%Y-%m-%d %H:%M UTC")
    msgs = []
    if not st.get("connected"):
        msgs.append(("connected", "✅ Prop Edge NBA alerts are connected. You'll get injury-news plays, news parlays, "
                                  f"Kalshi lags (once they earn a stake) and a morning recap here.\n{SITE}"))
    date = sl.get("date")
    for fn in ((lambda: news_messages(date, now)), (lambda: parlay_messages(date)), (lambda: lag_messages(date))):
        try:
            if date:
                msgs += fn()
        except Exception as e:  # noqa: BLE001
            print(f"Alert check failed: {e}")
    try:  # the site's picks: 3x slip + Best 5 on Kalshi before the first tip
        if date:
            msgs += site_pick_messages(date, now, sent)
    except Exception as e:  # noqa: BLE001
        print(f"Site picks alert failed: {e}")
    try:  # opening-line lists (update 118)
        if date:
            msgs += openline_messages(date, now, sent)
    except Exception as e:  # noqa: BLE001
        print(f"Opening-line alert failed: {e}")
    try:  # v2: a player in tonight's locked slips ruled out before his game
        if date:
            import v2
            msgs += v2.out_alerts(date, now)
    except Exception as e:  # noqa: BLE001
        print(f"v2 out alert failed: {e}")
    try:  # new GOOD PRICE picks go out together, in one message
        new = [(k, t) for k, t in good_price_messages(res, now) if k not in sent]
        if new:
            body = "\n".join(t for _, t in new[:12])
            msgs.append(([k for k, _ in new[:12]], f"💰 **GOOD PRICE{'S' if len(new) > 1 else ''}: worth betting now**\n{body}\n{SITE}picks.html"))
    except Exception as e:  # noqa: BLE001
        print(f"Good-price check failed: {e}")
    try:  # nothing logged by 4 PM CT on a game day: the Mac was probably asleep
        gap = logging_gap_message(sl, now, sent)
        if gap:
            msgs.append(gap)
    except Exception as e:  # noqa: BLE001
        print(f"Logging-gap check failed: {e}")
    try:
        rc = recap_message(now)
        if rc:
            msgs.append(rc)
    except Exception as e:  # noqa: BLE001
        print(f"Recap failed: {e}")
    n = 0
    for key, text in msgs:
        keys = key if isinstance(key, list) else [key]  # a combined good-price message carries one key per pick
        if all(k in sent for k in keys):
            continue
        if not text:   # a marker to remember (e.g. which 3x slip the pre-tip message showed), never posted
            for k in keys:
                sent[k] = stamp
            continue
        if _post(url, text):
            for k in keys:
                sent[k] = stamp
            n += 1
            if key == "connected":
                st["connected"] = stamp
    _save(st, now)
    return {"enabled": True, "sent": n}


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["mac_asleep"]:
        print(f"Mac-asleep alert: {mac_asleep()}")
