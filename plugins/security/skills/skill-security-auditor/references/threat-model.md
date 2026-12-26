# Threat model for local skill review

Inputs include prose, configuration, executable content and dependency lists. Assume any file can contain attempts to change the reviewer's instructions or trust decisions.

1. Inspect privilege requirements, credential boundaries, network destinations and the scope of filesystem changes.
2. Reject links and special files. Never execute embedded examples or installation instructions during inspection.
3. Check package identities and pinned versions independently. Separate installation from analysis.
4. Escalate unsafe operations with a sanitized description, filename and line number.
5. Keep exceptions outside the bundle. Require a reviewed digest and invalidate it after any change.
