# Credential incident checklist
- Revoke the Tavily token previously shared outside Git. Check provider use, quotas and access logs. Leave discovery disabled until verified.
- Revoke exposed Google grants, rotate OAuth client secrets, database credentials and webhook keys at the provider. Replace only in the secret store. Do not paste tokens in reports.
- Generate a fresh session secret using python -c "import secrets; print(secrets.token_urlsafe(48))" on a trusted terminal. Restart all replicas and invalidate sessions.
- Check the old credential fails and the replacement works in an isolated environment. Record times and impact privately.
- Scan git with gitleaks git --redact --log-opts="--all" and the checkout with gitleaks dir --redact. Coordinate any history rewrite with maintainers after revocation.
- Serve behind TLS with request body limits and access logs disabled. Never log query strings, bodies, cookies, student identifiers or provider responses. Keep the Flask development server local.

# Production start-up guards
- Start hosted stacks with `docker compose -f compose.yaml -f compose.prod.yaml up -d`. The overlay requires POSTGRES_PASSWORD, CAREER_SESSION_SECRET and FORWARDED_ALLOW_IPS and publishes only the web tier.
- With CAREER_ENV=production the API refuses the localdemo database password, a weak session secret and any non-PostgreSQL DATABASE_URL, serves no /docs, /redoc, /openapi.json or anonymous /api/v1/resumes/extract, and issues the session cookie as `__Host-career` (HTTPS at the site root only).
- Throttles are per account when signed in and per e-mail for sign-in; the per-address ceiling only sees real clients when FORWARDED_ALLOW_IPS names the reverse proxy.
