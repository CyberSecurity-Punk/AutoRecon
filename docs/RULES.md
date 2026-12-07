# AutoRecon engineering rules

## Code and behavior

- Use Python 3.12 or later, clear type hints, small modules, and readable docstrings. Run the repository's Ruff checks.
- Preserve the installed `autorecon` entry point and the `python -m autorecon` entry point. Keep command presentation, policy, storage, and reporting concerns in their owning layers.
- Extend the existing configuration loader where practical. Preserve documented precedence, keep overrides in memory, and report validation errors without printing sensitive input.
- Keep external subprocess arguments as arrays. Use timeouts and inspect exit results. Keep untrusted target input away from shell command construction.
- Add focused tests for behavior changes and failures. Keep the default suite offline and mock external processes where appropriate.
- Use structured application errors and record real coverage states. Avoid fabricated observations, histories, or report success.
- Preserve explicit authorization, scope checks, and audit requirements for any future feature that contacts a target. See [security](SECURITY.md).
- Keep local environments, credentials, logs, and assessment artifacts out of version control.

## Development and documentation

- Work within the requested phase and update status using verified evidence.
- Record design decisions in the document that owns them. Keep [TASKS](../TASKS.md) and [MEMORY](../MEMORY.md) for progress and open issues.
- Check links, commands, and phase status when updating documentation. Follow the [testing plan](TESTING.md) for verification.
