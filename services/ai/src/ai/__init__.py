"""AI service: the only part of the dashboard that calls the Claude model.

It runs the optional AI judge and the one-off transcript rewrite, keeps the judge results
and the AI cost log in its own SQLite file, and enforces the spend limits.
"""
