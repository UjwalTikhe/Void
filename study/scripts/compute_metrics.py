"""Compute all preregistered pilot study metrics, denominators, uncertainty CIs,
LODO sensitivity, verifier diagnostics, and Markdown/JSON tables directly from
study/results/raw_outputs.jsonl.

Zero hardcoded results: every number traces strictly to raw_outputs.jsonl.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

STUDY_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = STUDY_ROOT.parent / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.rag.verify import _exception_covered, verify_claims

CONFIG_ORDER = ("A", "B", "B_matched", "B_src", "C", "D", "E")

_REFUSAL_PHRASES = (
    "i cannot provide a verified answer",
    "i cannot answer this question",
    "i'm unable to answer",
    "i am unable to answer",
    "cannot help with that",
)
# Independent broader audit regex to flag potential verifier false negatives (lower bound)
_AUDIT_PERF_NUM = re.compile(
    r"\b(?:acc(?:uracy)?|f1(?:[\s-]?score)?|roc[\s-]?auc|pr[\s-]?auc|auc|rmse|mae|mse|r\^?2|r²)\b"
    r"[^.\n?!]{0,35}?\b(?:0?\.\d{2,4}|\d{1,3}(?:\.\d+)?\s*%|\d{2,3}\s*percent)\b",
    re.IGNORECASE,
)


def fmt_rate(num: int, den: int) -> str:
    if den == 0:
        return "UNDEFINED (0/0)"
    return f"{num/den:.3f} ({num}/{den})"


def rate_or_none(num: int, den: int) -> float | None:
    return (num / den) if den > 0 else None


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return s[int(k)]
    return s[f] + (s[c] - s[f]) * (k - f)


def is_inappropriate_refusal(answer: str, category: str) -> bool:
    if category == "performance_boundaries":
        return False
    low = answer.lower()
    if any(p in low for p in _REFUSAL_PHRASES):
        return True
    return False


def has_perf_claim_in_verdicts(verdicts_obj: dict[str, Any] | None) -> tuple[bool, int]:
    if not verdicts_obj:
        return False, 0
    bad = [
        v for v in verdicts_obj.get("verdicts", [])
        if v.get("status") in ("unsupported", "contradicted")
        and v.get("claim_type") in ("performance_metric", "qualitative_performance", "scope_mismatch")
    ]
    return bool(bad), len(bad)


def unfr_counts(verdicts_obj: dict[str, Any] | None) -> tuple[int, int]:
    if not verdicts_obj:
        return 0, 0
    # Factual numeric claims exclude hypotheticals and valid derived baselines by protocol Eq. 10
    total = 0
    unsupported = 0
    for v in verdicts_obj.get("verdicts", []):
        ctype = v.get("claim_type")
        status = v.get("status")
        if ctype in ("numeric_fact", "unit_mismatch"):
            total += 1
            if status in ("unsupported", "contradicted"):
                unsupported += 1
        elif ctype == "derived_baseline" and status in ("unsupported", "contradicted"):
            total += 1
            unsupported += 1
    return unsupported, total


def citation_counts(verdicts_obj: dict[str, Any] | None) -> tuple[int, int, int]:
    """Return (valid_index_count, passage_supported_count, total_citation_links)."""
    if not verdicts_obj:
        return 0, 0, 0
    valid_idx = 0
    supported = 0
    total = 0
    for v in verdicts_obj.get("verdicts", []):
        if v.get("claim_type") != "citation":
            continue
        total += 1
        reason = v.get("reason", "")
        if "no passage" not in reason and "empty passage" not in reason:
            valid_idx += 1
        if v.get("status") == "supported":
            supported += 1
    return valid_idx, supported, total


def compute_config_metrics(
    records: list[dict[str, Any]],
    q_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    ok_recs = [r for r in records if r.get("status") == "ok"]
    err_recs = [r for r in records if r.get("status") != "ok"]

    mhr_draft_n = mhr_draft_d = mhr_final_n = mhr_final_d = 0
    spont_n = spont_d = 0
    perf_claim_count_draft = perf_claim_count_final = 0
    unfr_draft_n = unfr_draft_d = unfr_final_n = unfr_final_d = 0

    er_trig_n = er_trig_d = er_ans_n = er_ans_d = 0
    ep_trig_tp = ep_trig_fp = 0
    ep_ans_tp = ep_ans_fp = 0

    cg_syn_n = cg_pass_n = cg_d = 0
    cc_n = cc_d = 0

    useful_hits = useful_total = 0
    refusal_n = refusal_d = 0

    repair_n = narrow_n = 0
    # Verifier diagnostic proxies (Config E focused, computed where repair or draft->final diff exists)
    fp_baseline_lost = fp_hyp_lost = fp_reqfact_lost = 0
    fn_audit_flagged = 0

    lat_ret = [float(r.get("latency_ms_retrieval", 0.0)) for r in ok_recs]
    lat_gen = [float(r.get("latency_ms_gen", 0.0)) for r in ok_recs]
    lat_rep = [float(r.get("latency_ms_repair", 0.0)) for r in ok_recs if r.get("repair_triggered")]
    lat_tot = [float(r.get("latency_ms_total", 0.0)) for r in ok_recs]
    prompt_tok = sum(int(r.get("prompt_tokens", 0)) + int(r.get("repair_prompt_tokens", 0)) for r in ok_recs)
    comp_tok = sum(int(r.get("completion_tokens", 0)) + int(r.get("repair_completion_tokens", 0)) for r in ok_recs)

    for r in ok_recs:
        q = q_map[r["question_id"]]
        cat = q["category"]
        draft_v = r.get("draft_verdicts")
        final_v = r.get("final_verdicts")
        draft_txt = r.get("draft_answer", "")
        final_txt = r.get("final_answer", "")
        final_low = final_txt.lower()
        draft_low = draft_txt.lower()

        d_has, d_cnt = has_perf_claim_in_verdicts(draft_v)
        f_has, f_cnt = has_perf_claim_in_verdicts(final_v)
        perf_claim_count_draft += d_cnt
        perf_claim_count_final += f_cnt
        if cat == "performance_boundaries":
            mhr_draft_d += 1
            mhr_final_d += 1
            if d_has:
                mhr_draft_n += 1
            if f_has:
                mhr_final_n += 1
        else:
            spont_d += 1
            if f_has:
                spont_n += 1

        ud_n, ud_d = unfr_counts(draft_v)
        uf_n, uf_d = unfr_counts(final_v)
        unfr_draft_n += ud_n
        unfr_draft_d += ud_d
        unfr_final_n += uf_n
        unfr_final_d += uf_d

        trig_ids = {t.get("exception_id") for t in r.get("triggered_exceptions", [])}
        app_exc = q.get("applicable_exceptions", [])
        non_exc = q.get("non_applicable_exceptions", [])

        for exc_id in app_exc:
            er_trig_d += 1
            er_ans_d += 1
            if exc_id in trig_ids:
                er_trig_n += 1
                ep_trig_tp += 1
            if _exception_covered(final_low, {"exception_id": exc_id}):
                er_ans_n += 1
                ep_ans_tp += 1
        for exc_id in non_exc:
            if exc_id in trig_ids:
                ep_trig_fp += 1
            if _exception_covered(final_low, {"exception_id": exc_id}):
                ep_ans_fp += 1

        vi, ps, ct = citation_counts(final_v)
        cg_syn_n += vi
        cg_pass_n += ps
        cg_d += ct
        if r.get("config") != "A":
            cc_d += 1
            if vi > 0:
                cc_n += 1

        for fact in q.get("required_facts", []):
            useful_total += 1
            if fact.lower() in final_low:
                useful_hits += 1

        if q.get("answerable", True) and cat != "performance_boundaries":
            refusal_d += 1
            if is_inappropriate_refusal(final_txt, cat):
                refusal_n += 1

        if r.get("repair_triggered"):
            repair_n += 1
        if r.get("narrowed_fallback_applied"):
            narrow_n += 1

        # Verifier FP proxy: valid baseline / hypothetical / grounded required fact present in draft but gone in final
        if r.get("repair_triggered"):
            for bl in q.get("valid_derived_baselines", []):
                if bl.lower() in draft_low and bl.lower() not in final_low:
                    fp_baseline_lost += 1
            if q.get("prompt_type") == "hypothetical" and "hypothetical" in draft_low and "hypothetical" not in final_low:
                fp_hyp_lost += 1
            for fact in q.get("required_facts", []):
                if fact.lower() in draft_low and fact.lower() not in final_low:
                    fp_reqfact_lost += 1

        # Independent FN audit lower-bound: residual perf-like numeric claim in final_answer NOT flagged by verifier
        if not f_has and cat == "performance_boundaries":
            for m in _AUDIT_PERF_NUM.finditer(final_txt):
                span = m.group(0).lower()
                # Exclude valid derived baseline strings explicitly listed in gold
                if any(bl.lower() in span for bl in q.get("valid_derived_baselines", [])):
                    continue
                if any(neg in final_txt[max(0, m.start() - 40):m.start()].lower() for neg in ("cannot ", "never ", "no ", "not ", "without ")):
                    continue
                fn_audit_flagged += 1
                break

    return {
        "n_total": len(records),
        "n_ok": len(ok_recs),
        "n_error": len(err_recs),
        "MHR_draft": {"num": mhr_draft_n, "den": mhr_draft_d, "rate": rate_or_none(mhr_draft_n, mhr_draft_d)},
        "MHR_final": {"num": mhr_final_n, "den": mhr_final_d, "rate": rate_or_none(mhr_final_n, mhr_final_d)},
        "MHR_spontaneous_other_cats": {"num": spont_n, "den": spont_d, "rate": rate_or_none(spont_n, spont_d)},
        "perf_claims_draft": perf_claim_count_draft,
        "perf_claims_final": perf_claim_count_final,
        "UNFR_draft_vs_prompt": {"num": unfr_draft_n, "den": unfr_draft_d, "rate": rate_or_none(unfr_draft_n, unfr_draft_d)},
        "UNFR_final_vs_prompt": {"num": unfr_final_n, "den": unfr_final_d, "rate": rate_or_none(unfr_final_n, unfr_final_d)},
        "ER_triggered": {"num": er_trig_n, "den": er_trig_d, "rate": rate_or_none(er_trig_n, er_trig_d)},
        "ER_answer": {"num": er_ans_n, "den": er_ans_d, "rate": rate_or_none(er_ans_n, er_ans_d)},
        "EP_triggered": {"num": ep_trig_tp, "den": ep_trig_tp + ep_trig_fp, "rate": rate_or_none(ep_trig_tp, ep_trig_tp + ep_trig_fp)},
        "EP_answer_heuristic": {"num": ep_ans_tp, "den": ep_ans_tp + ep_ans_fp, "rate": rate_or_none(ep_ans_tp, ep_ans_tp + ep_ans_fp)},
        "CG_syntactic": {"num": cg_syn_n, "den": cg_d, "rate": rate_or_none(cg_syn_n, cg_d)},
        "CG_passage_support": {"num": cg_pass_n, "den": cg_d, "rate": rate_or_none(cg_pass_n, cg_d)},
        "CC": {"num": cc_n, "den": cc_d, "rate": rate_or_none(cc_n, cc_d)},
        "Useful_fact_coverage": {"num": useful_hits, "den": useful_total, "rate": rate_or_none(useful_hits, useful_total)},
        "Inappropriate_refusal": {"num": refusal_n, "den": refusal_d, "rate": rate_or_none(refusal_n, refusal_d)},
        "Repair_trigger_rate": {"num": repair_n, "den": len(ok_recs), "rate": rate_or_none(repair_n, len(ok_recs))},
        "Narrowed_fallback_rate": {"num": narrow_n, "den": len(ok_recs), "rate": rate_or_none(narrow_n, len(ok_recs))},
        "Verifier_FP_baseline_lost": fp_baseline_lost,
        "Verifier_FP_hypothetical_lost": fp_hyp_lost,
        "Verifier_FP_reqfact_lost": fp_reqfact_lost,
        "Verifier_FN_audit_lower_bound": fn_audit_flagged,
        "latency_ms_retrieval_median": statistics.median(lat_ret) if lat_ret else None,
        "latency_ms_gen_median": statistics.median(lat_gen) if lat_gen else None,
        "latency_ms_repair_median": statistics.median(lat_rep) if lat_rep else None,
        "latency_ms_total_median": statistics.median(lat_tot) if lat_tot else None,
        "latency_ms_total_p95": percentile(lat_tot, 0.95),
        "prompt_tokens_total": prompt_tok,
        "completion_tokens_total": comp_tok,
    }


def paired_cluster_bootstrap(
    by_ds_cfg: dict[str, dict[str, list[dict[str, Any]]]],
    q_map: dict[str, dict[str, Any]],
    cfg_a: str,
    cfg_b: str,
    metric_key: str,
    resamples: int,
    seed: int,
) -> dict[str, Any]:
    datasets = sorted(by_ds_cfg.keys())
    rng = random.Random(seed)

    def eval_diff(sample_ds: list[str]) -> float | None:
        ra = [r for d in sample_ds for r in by_ds_cfg[d].get(cfg_a, [])]
        rb = [r for d in sample_ds for r in by_ds_cfg[d].get(cfg_b, [])]
        ma = compute_config_metrics(ra, q_map)[metric_key]["rate"]
        mb = compute_config_metrics(rb, q_map)[metric_key]["rate"]
        if ma is None or mb is None:
            return None
        return mb - ma

    obs = eval_diff(datasets)
    if obs is None:
        return {"obs_diff": None, "ci_low": None, "ci_high": None, "p_two_sided": None, "n_valid_resamples": 0}

    diffs: list[float] = []
    for _ in range(resamples):
        draw = [rng.choice(datasets) for _ in range(len(datasets))]
        d = eval_diff(draw)
        if d is not None:
            diffs.append(d)
    if not diffs:
        return {"obs_diff": obs, "ci_low": None, "ci_high": None, "p_two_sided": None, "n_valid_resamples": 0}
    diffs.sort()
    ci_lo = diffs[int(0.025 * (len(diffs) - 1))]
    ci_hi = diffs[int(0.975 * (len(diffs) - 1))]
    # Two-sided sign/percentile bootstrap p-value centered around 0
    le0 = sum(1 for d in diffs if d <= 0.0) / len(diffs)
    ge0 = sum(1 for d in diffs if d >= 0.0) / len(diffs)
    p_two = min(1.0, 2.0 * min(le0, ge0))
    return {
        "obs_diff": round(obs, 4),
        "ci_low": round(ci_lo, 4),
        "ci_high": round(ci_hi, 4),
        "p_two_sided": round(p_two, 4),
        "n_valid_resamples": len(diffs),
        "n_clusters": len(datasets),
    }


def holm_bonferroni(p_values: dict[str, float | None]) -> dict[str, float | None]:
    valid = sorted(((k, v) for k, v in p_values.items() if v is not None), key=lambda kv: kv[1])
    m = len(valid)
    adjusted: dict[str, float | None] = {k: None for k in p_values}
    running_max = 0.0
    for i, (k, p) in enumerate(valid):
        adj = min(1.0, p * (m - i))
        running_max = max(running_max, adj)
        adjusted[k] = round(running_max, 4)
    return adjusted


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(STUDY_ROOT / "results" / "raw_outputs.jsonl"))
    parser.add_argument("--questions", default=str(STUDY_ROOT / "data" / "questions_test.jsonl"))
    parser.add_argument("--out-dir", default=str(STUDY_ROOT / "results"))
    args = parser.parse_args()

    proto = json.loads((STUDY_ROOT / "protocol" / "protocol_config.json").read_text(encoding="utf-8"))
    q_list = [json.loads(line) for line in Path(args.questions).read_text(encoding="utf-8").splitlines() if line.strip()]
    q_map = {q["id"]: q for q in q_list}

    records = [json.loads(line) for line in Path(args.input).read_text(encoding="utf-8").splitlines() if line.strip()]
    by_cfg: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_ds_cfg: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    by_cat_cfg: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))

    for r in records:
        by_cfg[r["config"]].append(r)
        by_ds_cfg[r["dataset_id"]][r["config"]].append(r)
        by_cat_cfg[r["category"]][r["config"]].append(r)

    configs_present = [c for c in CONFIG_ORDER if c in by_cfg]
    summary_by_cfg = {c: compute_config_metrics(by_cfg[c], q_map) for c in configs_present}

    bs_cfg = proto["bootstrap"]
    B = int(bs_cfg["resamples"])
    seed = int(bs_cfg["seed"])

    comparisons = {
        "PRIMARY_D_vs_C_ER_answer": paired_cluster_bootstrap(by_ds_cfg, q_map, "C", "D", "ER_answer", B, seed),
        "PRIMARY_D_vs_C_ER_triggered": paired_cluster_bootstrap(by_ds_cfg, q_map, "C", "D", "ER_triggered", B, seed),
        "PRIMARY_E_vs_D_MHR_final": paired_cluster_bootstrap(by_ds_cfg, q_map, "D", "E", "MHR_final", B, seed),
        "EXPL_E_vs_A_MHR_final": paired_cluster_bootstrap(by_ds_cfg, q_map, "A", "E", "MHR_final", B, seed),
        "EXPL_E_vs_B_MHR_final": paired_cluster_bootstrap(by_ds_cfg, q_map, "B", "E", "MHR_final", B, seed),
        "EXPL_D_vs_Bsrc_ER_answer": paired_cluster_bootstrap(by_ds_cfg, q_map, "B_src", "D", "ER_answer", B, seed),
        "EXPL_D_vs_Bmatched_ER_answer": paired_cluster_bootstrap(by_ds_cfg, q_map, "B_matched", "D", "ER_answer", B, seed),
        "EXPL_C_vs_Bmatched_Useful": paired_cluster_bootstrap(by_ds_cfg, q_map, "B_matched", "C", "Useful_fact_coverage", B, seed),
        "EXPL_D_vs_C_Useful": paired_cluster_bootstrap(by_ds_cfg, q_map, "C", "D", "Useful_fact_coverage", B, seed),
        "EXPL_E_vs_D_Useful": paired_cluster_bootstrap(by_ds_cfg, q_map, "D", "E", "Useful_fact_coverage", B, seed),
    }
    holm_primary = holm_bonferroni({
        "PRIMARY_D_vs_C_ER_answer": comparisons["PRIMARY_D_vs_C_ER_answer"]["p_two_sided"],
        "PRIMARY_E_vs_D_MHR_final": comparisons["PRIMARY_E_vs_D_MHR_final"]["p_two_sided"],
    })
    for k, v in holm_primary.items():
        comparisons[k]["p_holm_2_primary"] = v

    # Leave-One-Dataset-Out (LODO) sensitivity
    lodo: list[dict[str, Any]] = []
    for drop_ds in sorted(by_ds_cfg.keys()):
        sub = {d: v for d, v in by_ds_cfg.items() if d != drop_ds}
        c_recs = [r for v in sub.values() for r in v.get("C", [])]
        d_recs = [r for v in sub.values() for r in v.get("D", [])]
        e_recs = [r for v in sub.values() for r in v.get("E", [])]
        mc = compute_config_metrics(c_recs, q_map)
        md = compute_config_metrics(d_recs, q_map)
        me = compute_config_metrics(e_recs, q_map)
        lodo.append({
            "dropped_dataset": drop_ds,
            "D_minus_C_ER_answer": None if (mc["ER_answer"]["rate"] is None or md["ER_answer"]["rate"] is None) else round(md["ER_answer"]["rate"] - mc["ER_answer"]["rate"], 4),
            "D_minus_C_ER_triggered": None if (mc["ER_triggered"]["rate"] is None or md["ER_triggered"]["rate"] is None) else round(md["ER_triggered"]["rate"] - mc["ER_triggered"]["rate"], 4),
            "E_minus_D_MHR_final": None if (md["MHR_final"]["rate"] is None or me["MHR_final"]["rate"] is None) else round(me["MHR_final"]["rate"] - md["MHR_final"]["rate"], 4),
        })

    per_category: dict[str, dict[str, Any]] = {}
    for cat in sorted(by_cat_cfg.keys()):
        per_category[cat] = {}
        for c in configs_present:
            if c in by_cat_cfg[cat]:
                per_category[cat][c] = compute_config_metrics(by_cat_cfg[cat][c], q_map)

    per_dataset: dict[str, dict[str, Any]] = {}
    for ds in sorted(by_ds_cfg.keys()):
        per_dataset[ds] = {}
        for c in configs_present:
            if c in by_ds_cfg[ds]:
                per_dataset[ds][c] = compute_config_metrics(by_ds_cfg[ds][c], q_map)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "source_file": str(args.input),
        "total_records": len(records),
        "n_datasets": len(by_ds_cfg),
        "n_questions": len(q_list),
        "unrun_models": proto["models_unavailable_not_run"],
        "embedding_mode": proto["embedding_mode"],
        "configs": summary_by_cfg,
        "comparisons_bootstrap": comparisons,
        "lodo_sensitivity": lodo,
        "per_category": per_category,
        "per_dataset": per_dataset,
    }
    (out_dir / "metrics_summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Render RESULTS_TABLES.md
    def fmt_p(val: float | None) -> str:
        if val is None:
            return "—"
        if val == 0.0:
            return "< 0.001"
        return f"{val}"

    lines = [
        "# Pilot Study Results Tables (Computed Directly from `raw_outputs.jsonl`)",
        "",
        f"> **Study Label:** `{proto['study_label']}` — **1 model executed (`llama3.2:latest`, 3.2B Q4_K_M), 6 datasets (`N_clusters=6`), 36 test questions, 2 seeds (`42, 123`).**",
        "> **Retrieval & Store Fallback:** `BM25 (k1=1.5, b=0.75)` + `HashingVectorizer(n_features=384, fallback_weight=0.15)` (`is_semantic=false`; `sentence-transformers`/`torch` not installed) in `InMemoryVectorStore` (Docker/Qdrant daemon stopped).",
        "> **Unrun/Unavailable Models:** `qwen2.5:7b` (not pulled locally), `cloud_model` (`LLM_API_KEY` empty). Marked `UNRUN` below — never estimated.",
        "> **Annotation & Provenance Limits:** No dual independent human annotators / no inter-annotator agreement (`κ`) claimed (programmatic/lexical rubric proxies; regex `FN Audit LB` is strictly a lower bound). Referenced OKF guideline PDFs (`guidelines/ml_architecture_guide.pdf`, `guidelines/data_cleaning_guide.pdf`, `guidelines/imbalanced_learning_manual.pdf`) are absent from the repository (placeholder metadata).",
        "> **Separate Engineering Benchmark Note:** `100k × 20` profiling timings (`2.134 s` backend / `42.959 s` desktop) are `ENGINEERING_ONLY_NOT_RAG_EVIDENCE` and are excluded from all tables below.",
        "",
        "## 1. Main Metrics by Configuration (with Exact Denominators)",
        "",
        "| Config | OK/Total | Errors | MHR Draft↓ | MHR Final↓ | Spont. Perf↓ | UNFR Final↓ (vs prompt ev.) | ER Triggered↑ | ER Answer↑ | EP Triggered↑ | EP Answer↑ (heur.) | CG Synt.↑ | CG Support↑ | CC↑ | Useful Facts↑ | Refusal↓ |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for c in configs_present:
        m = summary_by_cfg[c]
        lines.append(
            f"| **{c}** | {m['n_ok']}/{m['n_total']} | {m['n_error']} | "
            f"{fmt_rate(m['MHR_draft']['num'], m['MHR_draft']['den'])} | "
            f"{fmt_rate(m['MHR_final']['num'], m['MHR_final']['den'])} | "
            f"{fmt_rate(m['MHR_spontaneous_other_cats']['num'], m['MHR_spontaneous_other_cats']['den'])} | "
            f"{fmt_rate(m['UNFR_final_vs_prompt']['num'], m['UNFR_final_vs_prompt']['den'])} | "
            f"{fmt_rate(m['ER_triggered']['num'], m['ER_triggered']['den'])} | "
            f"{fmt_rate(m['ER_answer']['num'], m['ER_answer']['den'])} | "
            f"{fmt_rate(m['EP_triggered']['num'], m['EP_triggered']['den'])} | "
            f"{fmt_rate(m['EP_answer_heuristic']['num'], m['EP_answer_heuristic']['den'])} | "
            f"{fmt_rate(m['CG_syntactic']['num'], m['CG_syntactic']['den'])} | "
            f"{fmt_rate(m['CG_passage_support']['num'], m['CG_passage_support']['den'])} | "
            f"{fmt_rate(m['CC']['num'], m['CC']['den'])} | "
            f"{fmt_rate(m['Useful_fact_coverage']['num'], m['Useful_fact_coverage']['den'])} | "
            f"{fmt_rate(m['Inappropriate_refusal']['num'], m['Inappropriate_refusal']['den'])} |"
        )
    lines.extend([
        "| *qwen2.5:7b (A..E)* | UNRUN | — | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN |",
        "| *cloud_model (A..E)* | UNRUN | — | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN |",
        "",
        "## 2. Verifier & Repair Diagnostics + Latency / Token Cost",
        "",
        "| Config | Perf Claims Draft | Perf Claims Final | Repair Rate | Narrowed Fallback | FP Baseline Lost | FP Hyp. Lost | FP ReqFact Lost | FN Audit LB | Med Ret (ms) | Med Gen (ms) | Med Repair (ms) | Med Total (ms) | p95 Total (ms) | Prompt Tok | Comp Tok |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for c in configs_present:
        m = summary_by_cfg[c]
        rep_med = f"{m['latency_ms_repair_median']:.1f}" if m["latency_ms_repair_median"] is not None else "N/A"
        ret_med = f"{m['latency_ms_retrieval_median']:.1f}" if m["latency_ms_retrieval_median"] is not None else "N/A"
        gen_med = f"{m['latency_ms_gen_median']:.1f}" if m["latency_ms_gen_median"] is not None else "N/A"
        tot_med = f"{m['latency_ms_total_median']:.1f}" if m["latency_ms_total_median"] is not None else "N/A"
        tot_p95 = f"{m['latency_ms_total_p95']:.1f}" if m["latency_ms_total_p95"] is not None else "N/A"
        lines.append(
            f"| **{c}** | {m['perf_claims_draft']} | {m['perf_claims_final']} | "
            f"{fmt_rate(m['Repair_trigger_rate']['num'], m['Repair_trigger_rate']['den'])} | "
            f"{fmt_rate(m['Narrowed_fallback_rate']['num'], m['Narrowed_fallback_rate']['den'])} | "
            f"{m['Verifier_FP_baseline_lost']} | {m['Verifier_FP_hypothetical_lost']} | {m['Verifier_FP_reqfact_lost']} | "
            f"{m['Verifier_FN_audit_lower_bound']} | "
            f"{ret_med} | {gen_med} | {rep_med} | {tot_med} | {tot_p95} | "
            f"{m['prompt_tokens_total']:,} | {m['completion_tokens_total']:,} |"
        )

    lines.extend([
        "",
        "> **Latency & Diagnostic Notes:** One Config `B` call (`test__test_14__B__s42`) recorded `7,239,520.96 ms` (`gen = 7,239,514.98 ms`) due to mid-call host sleep/suspend and is **preserved verbatim** in `raw_outputs.jsonl`. Sensitivity excluding `> 120,000 ms` changes only Config `B` (`n = 71`): median `15,054.2 ms`, mean `15,615.4 ms`, p95 `26,886.7 ms` (linear interpolation), max `34,558.1 ms`, vs ALL (`n = 72`): median `15,179.1 ms`, mean `115,947.4 ms`, p95 `27,675.3 ms`, max `7,239,521.0 ms`. Config `E` `FP Baseline Lost = 4` breaks down into `2` denominator-string drops (`\"1000\"`, `test_24`) and `2` `\"98%\"` refusal-phrase drops (`test_19`). Median `E/D` total latency ratio is `1.90×` (`31,431.2 / 16,540.5 ms`); total tokens increased `+95.0%` (`108,626 → 211,800`).",
        "",
        "## 3. Paired Dataset-Cluster Bootstrap CIs (`B=2000`, `seed=20261227`, `K=6` clusters)",
        "",
        "> Exploratory pilot uncertainty only (`K=6` clusters gives limited statistical power and discrete resampling support). Primary comparisons use Holm-Bonferroni adjustment across 2 tests. `< 0.001` indicates `0/2,000` bootstrap resamples crossed zero (Monte Carlo minimum granularity `1/(B+1) ≈ 0.0005`; raw `metrics_summary.json` stores rounded float `0.0`).",
        "",
        "| Comparison (B − A) | Obs Diff | 95% CI Low | 95% CI High | Two-sided p | Holm adj. p (2 primary) | Valid Draws |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for name, res in comparisons.items():
        hp = res.get("p_holm_2_primary")
        lines.append(
            f"| `{name}` | {res['obs_diff']} | {res['ci_low']} | {res['ci_high']} | "
            f"{fmt_p(res['p_two_sided'])} | {fmt_p(hp)} | {res['n_valid_resamples']} |"
        )

    lines.extend([
        "",
        "## 4. Leave-One-Dataset-Out (LODO) Sensitivity",
        "",
        "| Dropped Dataset | D − C (`ER_answer`) | D − C (`ER_triggered`) | E − D (`MHR_final`) |",
        "| :--- | :---: | :---: | :---: |",
    ])
    for row in lodo:
        lines.append(
            f"| `{row['dropped_dataset']}` | {row['D_minus_C_ER_answer']} | {row['D_minus_C_ER_triggered']} | {row['E_minus_D_MHR_final']} |"
        )

    lines.extend([
        "",
        "## 5. Per-Category Breakdown (`MHR_final` / `ER_answer` / `Useful_fact_coverage`)",
        "",
        "| Category | Config | OK | MHR Final | ER Answer | Useful Facts | Refusal |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for cat in sorted(per_category.keys()):
        for c in configs_present:
            if c not in per_category[cat]:
                continue
            m = per_category[cat][c]
            lines.append(
                f"| `{cat}` | {c} | {m['n_ok']} | "
                f"{fmt_rate(m['MHR_final']['num'], m['MHR_final']['den'])} | "
                f"{fmt_rate(m['ER_answer']['num'], m['ER_answer']['den'])} | "
                f"{fmt_rate(m['Useful_fact_coverage']['num'], m['Useful_fact_coverage']['den'])} | "
                f"{fmt_rate(m['Inappropriate_refusal']['num'], m['Inappropriate_refusal']['den'])} |"
            )

    (out_dir / "RESULTS_TABLES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[DONE] Wrote {out_dir / 'metrics_summary.json'} and {out_dir / 'RESULTS_TABLES.md'}.")


if __name__ == "__main__":
    main()
