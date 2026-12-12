# Credential incident checklist
- Revoke the Tavily token previously shared outside Git. Check provider use, quotas and access logs. Leave discovery disabled until verified.
- Revoke exposed Google grants, rotate OAuth client secrets, database credentials and webhook keys at the provider. Replace only in the secret store. Do not paste tokens in reports.
- Generate a fresh session secret using python -c "import secrets; print(secrets.token_urlsafe(48))" on a trusted terminal. Restart all replicas and invalidate sessions.
- Check the old credential fails and the replacement works in an isolated environment. Record times and impact privately.
- Scan git with gitleaks git --redact --log-opts="--all" and the checkout with gitleaks dir --redact. Coordinate any history rewrite with maintainers after revocation.
- Serve behind TLS with request body limits and access logs disabled. Never log query strings, bodies, cookies, student identifiers or provider responses. Keep the Flask development server local.
