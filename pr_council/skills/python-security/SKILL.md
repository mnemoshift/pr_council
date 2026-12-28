---
name: python-security
description: Security review checklist for Python code changes (subprocesses, path handling, secrets, timeouts, deserialization). Load when Python (.py) files are modified.
---

# Python Security Checklist

Check modified `.py` files specifically for:
1. **Command injection**: any `subprocess` call using `shell=True` or unvalidated strings starting with `-` passed to CLI tools (argument injection).
2. **Path traversal**: relative user/external paths joined without verifying `.resolve().is_relative_to(base_dir)`.
3. **Hardcoded secrets**: API keys, tokens, passwords, or private keys committed in code or tests.
4. **Missing timeouts**: network calls (`httpx`, `requests`, `urllib`) or `subprocess.run` without a finite `timeout`.
5. **Unsafe primitives**: `eval`, `exec`, `pickle.loads`, `yaml.load` (without `SafeLoader`), SQL string interpolation.