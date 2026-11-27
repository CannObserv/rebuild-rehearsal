# rebuild-rehearsal

Two throwaway hosts for rehearsing the operator's host move end to end. Nothing here is a cohort host, and nothing here runs anywhere else.

- **`co-mvtest-app`, the "old" host:** a service that writes, a restarter, a secret file, and a recovery point.
- **`co-mvtest-web`, its dependent:** one step when the app moves, with its undo.

Both are `co-scratch` VMs from the cohort's base image, the family the knob's `rebuild-image` names. The knob, at [.skills/patching-hosts](.skills/patching-hosts), describes both, by host section.

## What the app does

`rehearsal-app.service` adds one to a counter in `/var/lib/rehearsal/state` every 10 seconds. It serves `GET /health` and `GET /state` on `localhost:8000`, and its health needs `/etc/rehearsal/token`, the secret the move carries over. `rehearsal-health.timer` restarts the app when that health fails, which makes it the knob's `restarter`. While it writes, `/run/rehearsal/busy` exists, which the knob's `inflight` counts.

**The recovery point** is `/var/lib/rehearsal/backup/state`, written by `bin/rehearsal backup` (the knob's `rebuild-sync`). `rehearsal-serve.service` serves it on port 8001. The new VM's restore fetches it from the old VM over the tailnet:
- in the rehearsal, while the new VM is `<name>-next`, from `<name>`;
- at cutover, from `<name>-old`.

That's a stand-in for a host's bucket. A real host's backup goes to object storage, and its two VMs have no edge between them. The throwaways have no bucket credentials, so the rehearsal needs one tailnet rule between its own two nodes, which hold nothing but a counter.

## Setup, before a run

**The tailnet policy** for the throwaways' tag (`tag:co-mvtest` below), in `tagOwners`, plus:
- the operator's tailnet SSH to both hosts as `exedev`, as step 6's rule gave it;
- `tag:co-mvtest` to `tag:co-mvtest:8001`, for the restore and the dependent's step.

**Each VM:**
1. Create it from the base image's `:latest` with the `co-scratch` key.
2. Join it to the tailnet as `tag:co-mvtest`, with a single-use key, under its own name, with Tailscale SSH on (`tailscale up --ssh`, or `tailscale set --ssh` afterwards): the operator reaches both hosts over tailnet SSH.
3. Clone this repo to `~/rebuild-rehearsal`.

**Then, on each VM:**
- `co-mvtest-app`: `~/rebuild-rehearsal/bin/rehearsal start`, which does the install, creates a secret, starts the units and takes a first backup;
- `co-mvtest-web`: `~/rebuild-rehearsal/bin/rehearsal install`, which installs the server the dependent's step reaches the app through.

Each pushes its inventory reading to the dev API with a dev push key.

## The two moves

1. **Move 1 completes:** seeded from this repo's `main` as it stands. Afterwards, `co-mvtest-app` is the new VM, at the old address. `/var/lib/rehearsal/restored-from` names `co-mvtest-app-old`, and `GET /state` counts on from the old VM's last value. A day later, the soak.
2. **Move 2 rolls back:** uncomment the `--fail-after-rename` check in the knob, commit, and seed from that commit. The check passes on `co-mvtest-app-next` in the rehearsal, and fails once the new VM holds the name. The operator must roll back to the old VM, at its name and address, serving.

## Teardown

Delete every VM, `-next` and `-old` included, and confirm by `ls`. Then remove the test nodes from the tailnet, revoke the dev push keys, and remove the tag and its rules.
