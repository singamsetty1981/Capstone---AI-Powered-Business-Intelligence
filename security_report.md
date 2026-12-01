# InsightForge Security Scan Report

**Scan date:** 2026-12-01  
**Scope:** FastAPI backend, Streamlit frontend, shared LLM/retrieval code, evaluation and data-generation scripts, dependency declarations, and `.env` file permissions. The contents of `.env` were not opened or copied into this report.  
**Overall risk:** Moderate for a local development project; not ready to expose publicly without remediation.

## Scan method and limitations

- Ran `pip-audit --path .venv --cache-dir /private/tmp/pip-audit` against the installed Python environment. Result: **No known vulnerabilities found** at scan time.
- Reviewed Python source and configuration for authentication, input bounds, secret handling, unsafe execution/deserialization, and network exposure.
- The requested security-scan skill was not present in the available plugin or skill catalog. This report uses the dependency audit and manual review; it is not a substitute for a dedicated SAST/DAST scan or deployment review.
- Dependency results apply to the currently installed environment. `requirements.txt` is not a lockfile, so another install may resolve different versions.

## Findings

### SEC-01 — `.env` is readable by other local users

**Severity: Medium**  
**Location:** `.env` file permissions

The `.env` file has mode `0644` (`-rw-r--r--`), which grants read access to group and other local users. The file contains the application’s API configuration; its values were not read or disclosed during this scan.

**Recommended action:** Restrict permissions with `chmod 600 .env`. For deployed environments, provide secrets through the deployment platform’s secret manager and prevent `.env` from entering source control or shared artifacts.

### SEC-02 — Chat endpoint has no caller authentication or rate limit

**Severity: Medium when reachable beyond the local machine**  
**Location:** `api.py`, `POST /chat`

The chat route has no authentication or request-rate control, while each accepted request can call the configured OpenAI model. Requests are individually bounded, but can include a 2,000-character question and up to 20 history messages of 4,000 characters each. The documented Uvicorn command uses the loopback default, which limits exposure during ordinary local development; binding the service to a public interface or placing it behind an open proxy would allow callers to trigger model usage.

**Recommended action:** Keep the API bound to loopback for local use. Before network exposure, add authentication and per-user rate limits, reduce the aggregate history/request-size budget, and set provider spending limits.

### SEC-03 — User-supplied chat history can influence answer integrity

**Severity: Low**  
**Location:** `insightforge.py`, `answer_question`; `api.py`, `ChatRequest`

User messages and submitted history are included in the model prompt. The system prompt asks the model to use retrieved statistics, but there is no separate prompt-injection handling. A crafted question or history may cause misleading or unsupported business answers. The current assistant has no tool execution path, which limits the impact to response quality in this codebase.

**Recommended action:** Treat the model response as untrusted, keep retrieved statistics clearly delimited, avoid carrying arbitrary user-supplied assistant history across trust boundaries, and include adversarial questions in the evaluation benchmark.

### SEC-04 — Dependency versions are not reproducibly locked

**Severity: Low**  
**Location:** `requirements.txt`

Dependencies use version ranges and there is no lockfile or hash-checked dependency set. The audit found no known vulnerabilities in the currently installed environment, but installs can resolve to different versions over time.

**Recommended action:** Generate and maintain a lockfile with hashes for deployment builds, and repeat dependency audits during updates.

## Positive controls observed

- Pydantic validates chat roles and bounds individual question/message lengths and history count.
- The backend returns a generic model-provider error to the caller and logs details server-side.
- The API key is loaded by the backend and is not sent in Streamlit’s API request payloads.
- No dynamic shell execution, Python `eval`/`exec`, or unsafe pickle deserialization was found in the reviewed Python files.
- The bundled sales data is generated synthetic data, not customer production data.

## Conclusion

No vulnerable installed packages were identified by `pip-audit`. Fix `.env` permissions and retain the loopback-only API configuration. Add authentication and rate limiting before exposing the chat API to other machines or the public internet.
