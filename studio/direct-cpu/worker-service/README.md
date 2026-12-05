# Forge Studio F01: outbound CPU service candidate

The current verified live Studio canary is unchanged. This service candidate
uses the existing outbound protocol and will not turn a sleeping or quota-limited
machine into a permanent host. It does not expose an inbound worker port.

## Approve a host before activating
Use a managed Linux host with systemd, outbound HTTPS to the exact approved
Forge relay, an initial budget of at least two CPU cores, 6 GiB RAM, and room
for Python wheels, the pinned 1.7 GB assets, and temporary work. The unit caps
the worker and descendants at 5 GiB. Confirm the actual architecture-specific
memory and timing with real jobs. An ARM test is not implied by a Linux x86 test.

- Render Free provides 512 MB, insufficient for this TripoSR runtime.
- Upstash Free pauses after one hour when idle and includes 5 CPU-hours/month.
  It is a fallback candidate, not an always-on guarantee.
- OCI Always Free A1 can be appropriately sized if a free eligible instance
  is available in the account's home region. Capacity and reclaim rules apply.
  No OCI host is configured by this package. Do not use paid shapes or bypass
  a provider's idle, account or quota controls. The outbound relay also needs
  capacity: its normal idle poll remains every two seconds, so review its
  hosting allowance before enabling a continuous production worker.

## Create the private worker
1. Set up a non-login system user and group `forge-worker`. Put the verified
   source checkout in `/opt/forge-worker`, readable by that user, not writable
   by it. Create `/var/lib/forge-worker` private and owned by the service user.
2. Provision the pinned TripoSR runtime into `/var/lib/forge-worker/runtime`
   with [the independent CPU installer](../../local-hybrid/README.md).
   Use a Python supported by the pinned CPU toolchain. Linux Arm64 needs an
   already provisioned CPU runtime; its systemd preflight supports check-only.
   This does not add an Arm installer. Run the same
   `launch.py --check-only --runtime ...` as the service user. Data and model
   files stay on the server, not in the source repository.
3. Install `worker.conf.example` as `/etc/forge-worker/worker.conf`, with the
   verified relay hostname. Using the host's private credential manager, set
   the distinct worker credential at `/etc/forge-worker/token` (root-owned,
   mode 0400). Its value never belongs in environment templates, shell
   history, arguments, Git, or browser code. systemd supplies it in a private
   credential directory. Protect the configuration and restrict who can deploy.
4. On the approved test host, copy the unit into `/etc/systemd/system`,
   run `systemctl daemon-reload`, then `systemctl enable --now forge-worker`.
   Check for `OUTBOUND_CONNECTED` from the system journal. A bad credential
   stops the service instead of retrying authentication indefinitely. If
   there is a transient network error it reconnects. It never automatically
   retries upload of an unconfirmed result. One job runs at once.
5. After a verified GLB, restart the process and check a different photo,
   then verify another real job after a full host reboot. Keep the old live
   route until the replacement works. Do not advertise 24/7 or physical
   Android readiness before it is measured. Stop/rollback the test with
   `systemctl disable --now forge-worker` and rotate only its private credential.

## Isolated acceptance
`restart_acceptance.py RUNTIME INPUT_BEFORE.png INPUT_AFTER.png NEW_OUTPUT_DIR`
runs loopback only with a freshly trusted test certificate, temporary independent
private tokens, the production relay and actual CPU manager. It kills the worker
after the first job. Its test supervisor restarts the worker and tests a second
photo; this is **not** proof of systemd startup or full VM reboot. It never runs
against the live Forge.
