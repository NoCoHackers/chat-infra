# Upstream update PRs

The workflow runs Mondays at 09:00 UTC and can be dispatched manually on `main`. Enable **Settings → Actions → General → Allow GitHub Actions to create and approve pull requests** where organization policy allows it. On repositories where built-in-token PRs do not automatically run required checks (or require approval), approve the pending run or open an equivalent human-authored PR; the updater runs static validation itself but does not substitute for required checks.

The updater proposes MDAD's default-branch commit, the latest stable OOYE tag and commit, and the latest patch/minor release on Node 22. Review the MDAD comparison for bundled image changes, upstream migration notes, and Element icon paths. PostgreSQL is constrained to major 18 in inventory; major upgrades are separate migrations.

**Deploy Matrix** runs nightly at **2:15 a.m. Mountain Time (`America/Denver`)** on `main`. It applies merged changes only if `upstream-revision` or `ooye/versions.json` differs from the latest successful run on `main`. Unchanged pins skip the production job and backup. For an immediate rollout, a config-only change, or to establish a baseline if no successful run exists, use **Run workflow** on `main`. Any approval required by the `production` environment still applies. GitHub may start scheduled runs late.

Both scheduled and manually dispatched rollouts require a fresh offsite backup and a GLaDOS start notice before applying changes. The workflow assumes an already-bootstrapped droplet with the backup, notifier, and bridge services configured. The OOYE upgrade stages the pinned checkout and dependencies before stopping the service, and leaves its SQLite database and registration in place. If versions already match, it skips the bridge upgrade. After a rollout, check message delivery in both bridge directions and verify Element branding.

A failure is not automatically rolled back. Check the logs before retrying manually, including when reverting pins to the last successful version after a failed rollout. For OOYE recovery, identify the previous checkout with Git reflog, locate the retained runtime/dependencies under `/var/lib/.noco-ooye-previous.*`, and use the pre-deploy offsite backup if the database format changed. Remove retained files only after the upgrade has been verified.

Run `python3 scripts/check-upstream.py` from the repo to preview without changing pins. Do not reopen a closed proposal for the same exact diff automatically.
