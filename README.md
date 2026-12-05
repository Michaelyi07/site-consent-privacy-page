# Privacy Policy Page & Consent Version Management (S4-SITE-033)

Privacy policy page (`/privacy`) + consent version management for the member
space platform: form authorization checkbox with a versioned, append-only
audit trail. All content is fictional — no client name, no real personal or
company data.

## Stack

Python 3.11+ / FastAPI / SQLAlchemy 2 / Alembic / PostgreSQL 16. Frontend test
runs Playwright (chromium, headless). Configuration and secrets come
exclusively from environment variables.

## Deliverables map

| Deliverable (per the order) | Where |
|---|---|
| /privacy 页面代码 | `app/routes.py`（GET /privacy）+ `templates/privacy.html` |
| 2 张表的迁移 | `migrations/versions/0001_consent_tables.py`（site_consent_version、site_consent_record） |
| 版本接口 | `GET /api/site/consent/current`（`app/routes.py`） |
| 授权说明文案 2 套 | `docs/consent_notice_A.md`、`docs/consent_notice_B.md`（页面按 env `CONSENT_NOTICE_SET=A|B` 渲染） |
| pytest 测试 | `tests/`（4 个文件，全部在真实 PostgreSQL 16 上运行） |
| 前端测试 + 截图 | `tests/test_privacy_header.py`（Playwright）→ `docs/screenshots/privacy_header.png` |

## Schema (field names verbatim from the order)

- **site_consent_version**: `version`, `content_hash`, `effective_at`, `summary`
- **site_consent_record**: `subject_type` (enum `visit_booking` / `membership_application`), `subject_id`, `version`, `consented_at`, `ip_hash`, `user_agent_hash`
- Both tables carry the uniform business fields: `id` (UUID), `org_id`, `site_id`, `created_at`, `created_by`, `updated_at`, `deleted_at` (soft delete).
- `site_consent_record` is **append-only**: application code only INSERTs; there is no UPDATE/DELETE path. Publishing a new policy version does not modify existing consent records. (Append-only is enforced at the application layer — the single write path is `record_consent()`; database-level enforcement such as triggers/REVOKE belongs to the ops-hardening ticket.)

## Run

```bash
python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt   # Windows
export DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5433/site_consent    # required
export CONSENT_HASH_SALT=<per-deployment random salt>                             # required (secrets env-only)
export CONSENT_NOTICE_SET=A                                                       # optional: A|B consent notice set

alembic upgrade head                # apply the migration to a real PostgreSQL 16
uvicorn app.main:app --port 8000    # start the app
```

## Test (real environment: PostgreSQL 16)

Tests create and drop a dedicated database `site_consent_test_3090` on the
PostgreSQL instance given by `TEST_PG_HOST/PORT/USER` (defaults:
`127.0.0.1:5433`, user `postgres`), then run the Alembic migration — no
`create_all` shortcut. Playwright uses the chromium browser from the standard
ms-playwright cache.

```bash
pytest -v
```

Verification records (real commands + raw output + environment versions) are in
`evidence/verify_output.txt`. The AC3 screenshot is
`docs/screenshots/privacy_header.png`.

## Endpoints

| Method | Path | Behavior |
|---|---|---|
| GET | `/api/site/consent/current` | Returns `{version, effective_at, summary, content_hash}` of the currently effective policy version |
| POST | `/api/site/visit-bookings` | Body `{version, subject_id?, note?}`; stale/non-current version → **422** `{"error": "stale_version", "message": "隐私政策已更新，请刷新页面后重新勾选同意", "current_version": ...}`; success → 201 + exactly one append-only consent row |
| POST | `/api/site/membership-applications` | Same contract, `subject_type=membership_application` |
| GET | `/privacy` | Policy page; header block at the top shows version number + effective date (same source as the gate); form checkbox with the per-item authorization notice |

The stale-version check runs **before any database write**: a rejected
submission leaves `site_consent_record` untouched. A not-yet-effective (future)
version is also rejected — only the currently effective version is accepted.

`ip_hash` / `user_agent_hash` = HMAC-SHA256 keyed with the per-deployment
`CONSENT_HASH_SALT` (raw IP/UA are never stored).

## Integration points (other tickets; stubbed per the order)

1. **Content management** — `/privacy` body content comes from the CMS page
   with `page_type=privacy`. Stub: `app/content_stub.py::load_privacy_page()`.
   Replace with the CMS call, keep the returned dict shape.
2. **Booking / membership-application tickets** — submission endpoints validate
   the consent version and write the consent record; the booking/application
   record itself belongs to those tickets. `subject_id` is generated here when
   not supplied; pass the real record id once those tickets are integrated.
3. **Admin version publishing** — `app/consent_service.py::publish_version()`
   is the publishing path (insert-only). Wire it to the admin workbench ticket.
4. **Consent notice set** — `CONSENT_NOTICE_SET=A|B` selects which of the two
   legal-review copy sets renders next to the checkbox; the client's legal team
   picks the final set, no code change needed.

Scope note: the submission endpoints are public site-scoped endpoints and use
the `DEFAULT_ORG_ID` / `DEFAULT_SITE_ID` env defaults; `GET
/api/site/consent/current` additionally accepts `org_id`/`site_id` query
parameters for admin/tooling use. Multi-site submission routing is a
frontend/admin concern outside this ticket's scope.
