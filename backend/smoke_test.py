import json
from pathlib import Path
import time
import uuid
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8000/api/v1"
EMAIL = f"smoke-{uuid.uuid4().hex[:8]}@test.dev"


def call(method, path, body=None, token=None, form=None, filepath=None):
    url = BASE + path
    headers = {}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if form is not None:
        boundary = "----smokeboundary"
        parts = []
        for k, v in form.items():
            parts.append(
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
            )
        if filepath:
            fname = filepath.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
            with open(filepath, "rb") as f:
                content = f.read()
            parts.append(
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{fname}\"\r\nContent-Type: text/csv\r\n\r\n".encode()
                + content
                + b"\r\n"
            )
        parts.append(f"--{boundary}--\r\n".encode())
        data = b"".join(parts)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode() or "null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "null")


def check(name, cond, detail=""):
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name} {detail}")
    return bool(cond)


def poll_task(task_id, token, attempts=60):
    final = None
    for _ in range(attempts):
        _, st = call("GET", f"/tasks/{task_id}", token=token)
        final = st
        if isinstance(st, dict) and st.get("status") in ("SUCCESS", "FAILURE"):
            break
        time.sleep(1)
    return final


ok = True

# 1. Register
code, reg = call("POST", "/auth/register", {"email": EMAIL, "password": "SmokePass123!", "full_name": "Smoke Test"})
tok = reg.get("access_token") if isinstance(reg, dict) else None
ok &= check("register", code == 201 and tok, f"({code})")
if not tok:
    raise SystemExit("register failed, aborting")

# 1b. Login (OAuth2 form)
code, login = call("POST", "/auth/login", form={"username": EMAIL, "password": "SmokePass123!"})
ok &= check("login", code == 200 and login.get("access_token"), f"({code})")

# 2. Create project
code, proj = call("POST", "/projects/", {"name": "Smoke Project", "description": "live smoke test"}, token=tok)
pid = proj.get("id") if isinstance(proj, dict) else None
ok &= check("create project", code == 201 and pid, f"({code}) {proj.get('name') if isinstance(proj, dict) else ''}")

# 2b. List datasets on empty project
code, ds_list = call("GET", f"/projects/{pid}/datasets", token=tok)
ok &= check("list project datasets (empty)", code == 200 and ds_list == [], f"({code})")

# 3. Upload CSV
csv_path = str(Path(__file__).resolve().parents[1] / "datasets" / "synthetic" / "binary_classification.csv")
code, ds = call("POST", "/datasets/upload", form={"project_id": pid}, filepath=csv_path, token=tok)
dsid = ds.get("id") if isinstance(ds, dict) else None
ok &= check("upload dataset", code in (200, 201) and dsid, f"({code}) file={ds.get('original_filename')} status={ds.get('upload_status')}")

# 4. Trigger analysis
code, analysis = call("POST", "/analysis/", {"project_id": pid, "dataset_id": dsid}, token=tok)
task_id = analysis.get("task_id") if isinstance(analysis, dict) else None
ok &= check("trigger analysis", code == 202 and task_id, f"({code}) task={task_id}")

# 5. Poll profiling task
final = poll_task(task_id, tok, attempts=30)
ok &= check("profiling task", isinstance(final, dict) and final.get("status") == "SUCCESS", f"status={final.get('status') if isinstance(final, dict) else final}")

# 6. Dataset metadata after profiling
code, meta = call("GET", f"/datasets/{dsid}", token=tok)
ok &= check("dataset profiled", code == 200 and meta.get("upload_status") == "profiled", f"({code}) status={meta.get('upload_status')} rows={meta.get('row_count')} cols={meta.get('column_count')}")

# 7. Profile content
code, prof = call("GET", f"/datasets/{dsid}/profile", token=tok)
cols = prof.get("columns", []) if isinstance(prof, dict) else []
by_name = {c.get("name"): c for c in cols}
churn = by_name.get("Churn", {})
ok &= check("profile endpoint", code == 200 and len(cols) == 10, f"({code}) columns={len(cols)}")
ok &= check("Churn inferred boolean", churn.get("inferred_semantic_type") == "boolean", f"type={churn.get('inferred_semantic_type')}")
ok &= check("duplicate rows=30", prof.get("duplicate_rows") == 30, f"got {prof.get('duplicate_rows')}")
ok &= check("correlation matrix present", isinstance(prof.get("correlation_matrix"), dict), "")

# 8. Preview
code, prev = call("GET", f"/datasets/{dsid}/preview", token=tok)
ok &= check("preview", code == 200 and len(prev.get("data", [])) >= 3, f"({code}) rows={len(prev.get('data', []))}")

# 9. Trigger decision analysis
code, decision = call("POST", "/analysis/decision", {
    "project_id": pid,
    "dataset_id": dsid,
    "target_column": None,
    "requirement": "Prioritize interpretable churn prediction and flag fairness concerns",
}, token=tok)
decision_task_id = decision.get("task_id") if isinstance(decision, dict) else None
ok &= check("trigger decision analysis", code == 202 and decision_task_id, f"({code}) task={decision_task_id}")

# 10. Poll decision analysis task
decision_final = poll_task(decision_task_id, tok, attempts=60) if decision_task_id else None
ok &= check("decision analysis task", isinstance(decision_final, dict) and decision_final.get("status") == "SUCCESS", f"status={decision_final.get('status') if isinstance(decision_final, dict) else decision_final}")

# 11. Decision analysis result
code, result = call("GET", f"/analysis/datasets/{dsid}/result", token=tok)
result_data = result if isinstance(result, dict) else {}
recs = result_data.get("recommendations", [])
ok &= check("decision result completed", code == 200 and result_data.get("status") == "completed", f"({code}) status={result_data.get('status') if result_data else result}")
ok &= check("quality report present", isinstance(result_data.get("quality"), dict) and "overall_score" in result_data.get("quality", {}), "")
ok &= check("problem type detected", bool(result_data.get("problem_type")), f"problem={result_data.get('problem_type')}")
ok &= check("preprocessing plan present", bool(result_data.get("preprocessing_plan", {}).get("steps")), "")
ok &= check("recommendations present", len(recs) > 0, f"count={len(recs)}")
ok &= check("sensitivity present", isinstance(result_data.get("sensitivity"), dict) and result_data["sensitivity"].get("stability") in ("stable", "moderate", "volatile"), "")

# 12. Dataset metadata after decision analysis
code, meta = call("GET", f"/datasets/{dsid}", token=tok)
ok &= check("dataset analyzed", code == 200 and meta.get("upload_status") == "analyzed", f"({code}) status={meta.get('upload_status')}")

# 13. Cleanup: delete dataset then project
code, _ = call("DELETE", f"/datasets/{dsid}", token=tok)
ok &= check("delete dataset", code in (200, 204), f"({code})")
code, _ = call("DELETE", f"/projects/{pid}", token=tok)
ok &= check("delete project", code in (200, 204), f"({code})")

print("\nALL PASS" if ok else "\nSOME CHECKS FAILED")
raise SystemExit(0 if ok else 1)
