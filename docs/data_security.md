# Data Security

This guide says how the app protects customer data and business data. It maps each control to the ISD rules (`ISD-*`) and the SRS (`NFR-*`). Read [industry_scope.md](industry_scope.md) first.

The main rule is simple. Know what data we hold. Then put a control on every place that data goes.

## 1. The two kinds of data

| Data | Where it lives | Main risk |
| --- | --- | --- |
| Customer data: customer names and notes and chat text | `customers` and `chats` and `messages` tables | A PDPA breach. A sales person sees the customers of another sales person. Data leaks to the LLM or to logs. |
| Business data: price lists and product documents and scraped pages | `documents` and `chunks` tables and uploaded files | Prices leak to competitors. Old or wrong prices reach customers. Prompt injection hidden in a document. |

## 2. The six places to protect

### 2.1 Who can get in (ISD-006 and ISD-009)

- Only company accounts can log in. Each account has a role.
- Passwords are bcrypt hashes (NFR-010).
- The session is a JWT in the httpOnly cookie `slt_session`. It ends after `SESSION_IDLE_MINUTES` without use.
- `current_user` reads the user row on every request. So a disabled user is out at once (FR-004). Disable a user on the day they leave.

### 2.2 What each user can see (ISD-007 and ISD-010)

- Every chat and customer route goes through `own_chat()` or `own_customer()`. The data of another user returns 404 (NFR-012).
- **Every new route must use these helpers.** This is the rule that breaks most often.
- Only the admin can add or replace or remove documents. Only the admin can start the scraper.

### 2.3 Data in transit (ISD-009)

- All traffic uses HTTPS (NFR-009). The host Nginx with Certbot adds it.
- Only the `nginx` container has a host port. It is on `127.0.0.1`.
- The `db` container must never get a public port.

### 2.4 Data sent to outside services (ISD-021 and ISD-025)

The Gemini API is the only outside service that sees customer data or SLT documents.

- Use an API account where the provider does not train on our data. Check the retention terms of the provider. Write them down for SLT.
- The chat screen warns users not to enter customer ID numbers or bank details (ISD-008). Users are the real control here.
- Embeddings use the same Gemini API and the same paid project as the answers (ISD-025). No other AI service gets the documents. The vectors stay in our own pgvector database.
- The app has no link to SLT billing or CRM systems (ISD-021). This keeps the risk small.

### 2.5 Logs and backups and copies (ISD-023 and ISD-026)

- Server logs never hold message text or passwords or reset tokens (NFR-013). The uvicorn access log is off for this reason.
- `EMAIL_PROVIDER=console` writes reset links to the log. Use it only for local runs.
- Backups from `scripts/backup_db.sh` hold **all** customer data. Only the deploy user may read the `backups/` folder.
- Tests and demos never use real customer data.
- Never commit `.env` or real SLT price lists or database dumps to git.

### 2.6 The AI agent (ISD-004 and ISD-005 and ISD-013)

- The system prompt says that document text is data and not instructions.
- The system prompt holds no secrets. Assume a user can read it.
- API keys stay on the server (NFR-011). The browser never gets them.
- Links in answers work only for `ALLOWED_LINK_DOMAINS`. Answers show no images. This stops a data leak through a crafted link or image.

## 3. Gaps to close

The current code and docs do not fully cover these items. Some may be in the ISD "Skip" group. Ask before you build them.

| # | Gap | Why it matters | Suggested action |
| --- | --- | --- | --- |
| 1 | Backups are not encrypted | A copied backup exposes every customer note and chat. | Encrypt each backup with `age` or `gpg` before it leaves the VPS. Keep the key off the VPS. |
| 2 | LLM provider terms are not recorded | SLT legal will ask where chat text goes. | Record the retention and no-training terms of the provider in this file. |
| 3 | No time limit on stored chats | PDPA expects data to be kept only as long as needed. | Agree on a limit with SLT (for example 12 months). Add a cleanup job. |
| 4 | No full delete for one customer | A customer can ask SLT to remove their data. Deleting a customer now sets `customer_id` to NULL on its chats. So the chat text stays. | Add an admin action that deletes a customer and its chats. |
| 5 | Server hardening is not in the guide | An open port or weak SSH login exposes the whole database. | SSH keys only. A firewall with only ports 22 and 80 and 443 open. Automatic security updates. A strong DB password. `.env` with mode `600`. |
| 6 | No audit trail for admin actions | When a wrong price reaches a customer we cannot see who changed the document. | Log who uploaded or replaced or removed each document and when. |
| 7 | No dependency checks | Known holes in libraries go unnoticed. | Run `uv run pip-audit` and `npm audit` before each release. |

Gaps 1 to 4 matter most for PDPA.

## 4. Routine checks

### Before each change

- Check the change against the MUST and MUST NOT rules of the ISD.
- Use `own_chat()` or `own_customer()` on every new route.
- Never add a log line that prints message text or a password or a token.

### Before each release

- Run the tests (`uv run pytest -q`).
- Run TC-034 (open the chat of another user).
- Run TC-035 (HTTPS and no API key in the browser).
- Read the server logs after TC-008. They must not contain message text (NFR-013).

### Each month

- Restore a backup on a test server and check it.
- Review the user list. Disable users who left.
- Check the LLM spend limit with the provider (ISD-011).
