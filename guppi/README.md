# GUPPI

Checks the calendar every ~15 minutes. Sends one reminder when an event starts
within the next 48 hours. New groups and bulk edits to more distant events stay
quiet. For events already announced, sends follow-ups only for start-time,
location, or status changes (including cancellation). If rescheduled beyond
48 hours, announces that move once, then suppresses all further updates until
sending a fresh reminder at the new 48-hour window. Follow-ups resume after that
reminder. Title, description, and link edits alone do not trigger messages.
Explicit cancellations only: disappearance from the feed is not cancellation.
Cancelled events that were never announced stay quiet.

Existing legacy state migrates silently for events currently inside the window;
those are treated as already announced to avoid duplicate posts. More distant
events become eligible when they enter the window. A fresh install or missing
state sends reminders for all noncancelled events currently within 48 hours.
Announcement history is retained for a year, including temporarily missing events.
Date-only and floating times are interpreted in America/Denver. No encrypted-room
support or recurring-master expansion; feed must supply individual instances.

## Provisioning

Nonsecret settings are versioned in guppi/config. host-guppi.yml installs the
configuration, dependencies and systemd units. Separately provision a nonempty,
root-owned 0600 /etc/guppi/matrix-token. Never put tokens in Git or command arguments.
Invite GUPPI and ensure it has joined the unencrypted destination room.

Stage without enabling a new timer (does not stop an existing timer):

```
ansible-playbook -i inventory/hosts host-guppi.yml
```

Enable after approval:

```
ansible-playbook -i inventory/hosts host-guppi.yml -e noco_enable_guppi_timer=true
```

Manual check: systemctl start guppi.service. This may send reminders.
Inspect journalctl -u guppi.service. Do not run concurrent standalone instances.

## Backup and rebuild

The backup script installed by host-backup.yml includes /etc/guppi and
/var/lib/private/guppi when present. /var/lib/guppi is the DynamicUser-managed
symlink to private state. Stage provisioning and restore token and state from a
known-good encrypted Restic backup before starting the service. Preserve backup
ownership and permissions. Missing state may cause repeated reminders.
If no token backup exists, issue a new token locally.

## Tests

With requirements installed: python -m unittest discover -s guppi -v.
Window boundaries, quiet cosmetic edits, material follow-ups, migration and
retained-history deduplication have local unit coverage. Reminder-policy changes
have not yet been deployed or live-tested.
