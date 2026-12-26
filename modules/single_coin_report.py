#!/usr/bin/env python3
"""گزارش کامل single_coin_aggregated به تفکیک استراتژی × تایم‌فریم × کوین + ماه‌به‌ماه.
همه‌ی محاسبات و جدول‌ها از توابع calculators.py (همان گزارش loop) گرفته می‌شوند."""
import os, re, sys, csv, argparse, logging
from collections import defaultdict
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calculators as C

TF_RE = re.compile(r'^(.*)_(1m|5m|15m|30m|1h|4h|24h)$')


def make_record(strategy, tf, symbol, trades, mp, enc):
    s = C._compute_stats_block(trades, mp, f"{enc}::{symbol}")
    score, rating = C._score(s["ext"])
    unit = f"{strategy}_{tf}"
    rec = {
        "folder_name": f"{unit}_{symbol}", "file_name": f"{unit}_{symbol}",
        "group": "aggregated", "period_name": unit, "symbol": symbol,
        "strategy": strategy, "timeframe": tf,
        "total_trades": s["total"], "win_trades": s["win"], "loss_trades": s["loss"],
        "win_rate": s["win_rate"], "max_consecutive_loss": s["max_cons_loss"],
        "max_consecutive_count": s["max_cons_count"], "max_drawdown": s["max_drawdown"],
        "profit_loss_ratio": s["pl_ratio"], "sharpe_ratio": s["sharpe"],
        "special_rounded_return": s["special"], "compound_return": s["compound"],
        "risk_reward_overall": s["rr_overall"],
        "risk_reward_profit_months": s["rr_profit_months"],
        "risk_reward_loss_months": s["rr_loss_months"],
        "is_inverse": False, "score": score, "rating": rating,
        "_move_percents": mp, "_stop_loss": None,
        "_max_move": max(mp) if mp else None,
        "monthly_breakdown": s["monthly_breakdown"],
    }
    rec.update(s["ext"])
    return rec


def month_row(m):
    return [m["month"], m["total_trades"], m["win_trades"], m["loss_trades"],
            round(m["win_rate"], 2), round(m["special_rounded_return"], 4),
            round(m["compound_return"], 4), round(m["max_drawdown"], 4),
            round(m["max_consecutive_loss"], 4)]


def write_csv(path, header, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    password = os.environ.get("RESULTS_PASSWORD") or os.environ.get("DATA_PASSWORD", "")

    records, failed = [], []
    for unit in sorted(os.listdir(a.input)):
        enc = os.path.join(a.input, unit, f"{unit}_trades.enc")
        m = TF_RE.match(unit)
        if unit.startswith("_") or not m or not os.path.isfile(enc):
            continue
        strategy, tf = m.groups()
        try:
            data = C.load_aggregated_data(enc, password)
        except Exception as e:
            print(f"❌ {unit}: {str(e)[:200]}")
            failed.append(unit)
            continue
        mp = data["metadata"].get("move_percents") or []
        n = 0
        for coin, trades in sorted(C.group_by_symbol(data["trades"]).items()):
            trades = sorted(trades, key=lambda t: C._trade_datetime(t) or datetime.min)
            records.append(make_record(strategy, tf, coin, trades, mp, enc))
            n += 1
        print(f"✅ {unit}: {len(data['trades'])} معامله، {n} کوین")

    if not records:
        sys.exit("❌ هیچ معامله‌ای برای گزارش پیدا نشد.")
    records.sort(key=lambda r: r["score"], reverse=True)
    os.makedirs(a.output, exist_ok=True)

    fields = ["total_trades", "win_trades", "loss_trades", "win_rate", "special_rounded_return",
              "compound_return", "max_drawdown", "max_consecutive_loss", "max_consecutive_count",
              "profit_loss_ratio", "sharpe_ratio", "risk_reward_overall",
              "risk_reward_profit_months", "risk_reward_loss_months", "score", "rating"]
    titles = ["کل_معاملات", "معاملات_برد", "معاملات_باخت", "وین_ریت(%)", "بازده_ویژه(%)",
              "بازده_مرکب(%)", "حداکثر_افت(%)", "بیشترین_باخت_متوالی(%)", "تعداد_باخت_متوالی",
              "نسبت_سود_به_ضرر", "شارپ", "ریسک_ریوارد", "ریسک_ریوارد_ماه_سود",
              "ریسک_ریوارد_ماه_ضرر", "امتیاز", "رتبه"]
    ext = C.EXT_STATS_FIELDS
    write_csv(os.path.join(a.output, "خلاصه_کل.csv"),
              ["استراتژی", "تایم_فریم", "کوین"] + titles + C._ext_headers(ext),
              [[r["strategy"], r["timeframe"], r["symbol"]] + [r[f] for f in fields] + C._ext_row(r, ext)
               for r in records])

    all_months = []
    for r in records:
        rows = [month_row(m) for m in r["monthly_breakdown"]]
        write_csv(os.path.join(a.output, "به_تفکیک", r["strategy"], r["timeframe"], r["symbol"] + ".csv"),
                  C.COMBO_MONTHLY_HEADER, rows)
        all_months += [[r["strategy"], r["timeframe"], r["symbol"]] + row for row in rows]
    all_months.sort(key=lambda x: x[:4])
    write_csv(os.path.join(a.output, "ماهانه_کل.csv"),
              ["استراتژی", "تایم_فریم", "کوین"] + C.COMBO_MONTHLY_HEADER, all_months)

    # همان گزارش‌های loop
    C._global_report(records, a.output)
    C._comparison_tables(records, a.output)

    print(f"✅ {len(records)} ردیف گزارش")
    if failed:
        sys.exit(f"❌ خوانده نشد: {', '.join(failed)}")


if __name__ == "__main__":
    main()
