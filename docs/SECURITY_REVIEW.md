# Security review: Ashwas as an attacker sees it (2026-12-13)

Ashwas holds health data: symptoms, medicines, readings, and the phone numbers of patients and families. This review was written by trying to break the app as it stands, not by reading a checklist. Every claim here is backed by a test in `backend/tests/test_security.py` or `backend/tests/test_auth.py` unless it says otherwise.

## What I tried and what held

| Attack | Result | Proof |
|---|---|---|
| Call every API route with no session | Every route except a written list of public ones (status, referral page, sign-in, Applink webhooks) returns 401 or 403. A new route is private unless someone adds it to that list on purpose. | `test_every_route_needs_a_session_unless_listed` |
| Read another family's patient by changing the id in the URL or the body (`patient_id`, `patient_phone`) | 404, the same answer as for a patient that does not exist, so ids cannot be probed. | `test_family_a_cannot_reach_family_b_patient` |
| Sign up as a doctor and use the queue before approval, or keep using a session after being rejected | 403 in both cases; a rejected number gets no new codes. | `test_pending_or_rejected_doctor_cannot_see_the_queue` |
| Approve or escalate a case another doctor already approved or escalated | 409; the first decision stands. | `test_a_case_cannot_be_approved_twice_or_after_escalation` |
| Reach `/admin/*` APIs as a doctor or family member | 403 on every admin route. | `test_non_admins_cannot_reach_any_admin_api` |
| Open the `/admin` page without an admin session | The page is checked on the server (`web/app/admin/layout.tsx`): signed out you get the sign-in form, signed in as anyone else you get "not an admin". No admin markup or data is sent. | Checked in the browser |
| Send extra fields (`role`, `status`, `approved`, `bmdc_verified`, `user_id`, `verdict`, `amount`, `doctor_id`) | Ignored: request bodies are explicit Pydantic models. A sign-up stays a pending doctor; an approval is recorded under the signed-in doctor and the fee stays Tk 10. | `test_signup_cannot_set_role_status_or_verification`, `test_approve_body_cannot_set_verdict_status_or_price` |
| Harvest phone numbers from the dashboard APIs | Patient, family, alert and doctor numbers come back masked (`017••••0101`). The audit API no longer returns its internal `detail` field. The referral page has no phone numbers. | `test_lists_show_masked_phones_and_no_audit_internals` |
| Bad input: wrong phone format, letters in the code, script in the BMDC field, over-long names, huge bodies | 400, 422 or 413. | `test_inputs_are_validated` |
| Session fixation: plant a session cookie, wait for the victim to sign in | Every sign-in issues a new random session id and deletes the session the browser already had. Cookies are httpOnly, Secure, SameSite=Lax and expire after `SESSION_HOURS`; logout deletes the session on the server. | `test_sign_in_issues_a_new_session_and_ends_the_old_one`, `test_code_sign_in_sets_a_secure_httponly_cookie` |
| SMS pumping (request thousands of paid sign-in codes) | Limits per number (5 per hour), per IP (10 per 10 minutes) and across everyone (`OTP_GLOBAL_PER_HOUR`, default 300). Hitting the global limit logs an error with `alert=otp_global_limit`. Codes expire in 5 minutes and allow 5 tries. Cloudflare Turnstile on the code request turns on when its keys are set. | `test_global_code_limit_stops_sms_pumping_and_logs_an_alert`, `test_code_expires_after_five_minutes`, `test_turnstile_is_checked_only_when_configured`, `test_codes_are_limited_per_number`, `test_code_tries_are_limited` |
| Ask whether a number has an account | Same answer for every number; no SMS goes to unknown numbers. | `test_unknown_numbers_get_the_same_answer_and_no_sms` |
| Forge an Applink webhook (wrong app id, wrong password, wrong IP) | 401. Compares are constant-time. The refusal is logged with path and IP, never the body or the password. The mock webhooks are closed outside the sandbox. | `test_refused_webhook_is_logged_without_its_body`, `test_live_webhooks_check_app_id_password_and_ip`, `test_mock_webhooks_are_closed_outside_the_sandbox` |
| Find debug surfaces in production | No `/docs`, `/openapi.json`, `/redoc` or `/demo/*` when `APP_ENV=production`; unexpected errors return a plain message without a stack trace. | `test_production_has_no_docs_demo_or_mock_routes`, `test_errors_never_send_a_stack_trace` |
| XSS and SQL injection | No `dangerouslySetInnerHTML` anywhere. The only raw SQL is `select 1` (health check) and an advisory lock with a constant integer (`worker.py`). Everything else goes through SQLAlchemy with bound parameters. A Content-Security-Policy is sent on every page. | grep, `web/next.config.ts` |
| Leaked secrets in git history | `gitleaks git` over all commits: no leaks. No server-only value has a `NEXT_PUBLIC_` prefix (only the USSD code, the sandbox URL and the Turnstile site key, which are public by design). Nothing to rotate. | Run on 2026-12-13 |
| Known-vulnerable packages | `npm audit`: 0. `pip-audit`: none. | Run on 2026-12-13 |
| Personal data in logs | Every log line goes through a masker for phone numbers, referral tokens, passwords, codes and session cookies. Code never logs message text or health details. | `backend/app/logs.py` |
| Approve, reject or delete without a trace | Admin decisions and deletions are written to the audit log with who and when. | `test_admin_decisions_are_audited_with_who` |

## Not applicable

- **Row-level security (Supabase style):** Ashwas uses FastAPI with its own checks per record (above).
- **Storage buckets and file uploads:** Ashwas accepts no uploads.
- **Password hashing and reset:** there are no passwords; sign-in is phone + one-time code.

## What is left (needs people or infrastructure)

- **Rate limits live in one process's memory.** With several API workers or servers, each keeps its own count. The database-backed per-number and global code limits still hold; move the IP limits to Redis before scaling out.
- **Applink signs nothing.** Until `APPLINK_ALLOWED_IPS` is set from Applink's real egress list, the charging-notification webhook is guarded only by our random transaction ids.
- **The sandbox is open by design.** `/demo/outbox` shows every simulated SMS, including codes, so that people can try Ashwas without a phone. It must never run against real numbers; production refuses mock mode.
- **CSP allows `'unsafe-inline'` scripts** because Next inlines small scripts. Nonces would remove that.
- **Doctors see every case in the queue,** by design (a shared review queue), but only Kemon Achen patients of cases they reviewed.
- **No penetration test by an outsider.** Worth doing before real patients.
