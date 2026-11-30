# GUPPI

Polls the public calendar every 15 minutes and posts new/changed upcoming events
to the configured unencrypted Matrix room. First run silently seeds state.
No deployment occurs merely by adding these files.

## Provisioning

Nonsecret settings are versioned in guppi/config. Update that file rather than
editing the host directly. host-guppi.yml installs it, the isolated Python
environment, and systemd units. Token is provisioned separately as a nonempty,
root-owned 0600 /etc/guppi/matrix-token; never put it in Git or command arguments.

Using the existing Ansible inventory/access setup:

```sh
ansible-playbook -i inventory/hosts host-guppi.yml
```

This stages installation without enabling the timer (does not stop an already
enabled timer). After operator approval, invite GUPPI, verify the room and token,
and run systemctl start guppi.service on the host for a silent baseline.
Inspect journalctl -u guppi.service, then enable polling with:

```sh
ansible-playbook -i inventory/hosts host-guppi.yml -e noco_enable_guppi_timer=true
```

## Rebuild and restore

The nightly encrypted Restic backup includes /etc/guppi and
/var/lib/private/guppi when present. DynamicUser's /var/lib/guppi is a systemd
symlink into that private state directory.

Restore the token and state from a known-good backup **before starting GUPPI**.
Stage provisioning, restore events.json into the systemd-managed state directory
(preserving ownership/permissions from backup), then enable the timer.
If no token backup exists, issue a new token locally. If state is unavailable,
the first run establishes a new silent baseline, so intervening changes are not
announced. Verify a successful nightly backup after initial provisioning.

## Behavior and limitations

Stable transaction IDs deduplicate retries after partial failures. Failed runs
do not advance state. Explicit CANCELLED events are announced; disappearing
events are not inferred to be cancelled. Past events are pruned.
Recurring masters are rejected; supply expanded instances.
No reminders or encrypted-room support.

Validated against the live calendar and Matrix room: silent baseline, successful
change announcement, and enabled polling timer. Local unittest coverage includes
baseline behavior, updates, retry deduplication, and encrypted-room refusal.
Run tests with the requirements installed:
`python -m unittest discover -s guppi -v`.

The backup script changes must also be installed using host-backup.yml; deploying
host-guppi.yml alone does not update the host's backup script.
