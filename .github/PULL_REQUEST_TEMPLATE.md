## Summary
Describe the purpose of this Pull Request and link the corresponding Jira ticket (e.g., `PG-12`).

## Type of Change
- [ ] Feature / Story
- [ ] Bug Fix
- [ ] Data / ML Pipeline Update
- [ ] Security / Documentation

## Verification Checklist
- [ ] `pytest` unit and integration tests pass locally
- [ ] `ruff check src app.py tests` passes with zero errors
- [ ] `bandit -r src app.py -ll` passes with zero high/medium issues
- [ ] No raw URLs, credentials, `.env`, or large raw datasets committed
- [ ] Documentation updated if architecture, schema, or metrics changed
