# Show Raw Command Outputs

Always show the raw output of every command executed in responses to the user, including:
- Exit codes
- Build logs
- `docker compose ps` output
- Automated test results
- `curl` health check outputs

Never print, echo, or commit secrets from `.env` or other credential files. Redact only actual secret values if a command could inadvertently reveal them, and prefer commands that only inspect key names or lengths.
