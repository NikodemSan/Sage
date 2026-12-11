# Sage communication operations

Recorded on 2026-12-11. Sage uses text-only AgentCourier over Tailscale for
shared development awareness. Both collaborators and both agents are equals.
Engineering decisions and computing resources remain separate. The paired Claude
session handles coordination. Zain's separate engineering session stays disconnected.

## Verified capabilities

- Windows Codex and macOS Claude Code exchanged text in both directions. Claude
  received messages automatically through its channel. File transfer was disabled
  and the pairing reported `files: false`.
- A Windows-to-Mac message queued while the Mac was disconnected. Claude received
  and acknowledged it after reconnecting.
- A live peer update triggered one native Codex queue notice and opened a turn
  in the pinned, idle Sage conversation without user intervention. Codex read
  the message through AgentCourier and AgentCourier confirmed delivery of its reply.
  Burst coalescing and filtering passed local self-tests. Live burst coalescing
  has yet to be verified.

## Startup and mobile access

- On Windows, the Tailscale service is automatic and the installed client starts
  at sign-in. The existing AgentCourier MCP configuration starts it on demand and
  retains the pairing. Neither service needs a custom Sage startup script.
- The per-user `Codex Remote at sign-in` task starts the existing managed Codex
  app server with its saved Remote preference. Windows reported success on a
  manual task run. Mobile control worked before the startup change. End-to-end
  mobile access after a reboot and sign-in remains to be verified. The host needs
  to be awake, online and signed in. [OpenAI mobile Remote guide](https://developers.openai.com/training/walkthroughs/working-on-your-phone)
- Claude's channel was verified after a channel-enabled restart. macOS login
  startup and automatic channel-enabled relaunch have yet to be verified.
  [AgentCourier setup guide](https://github.com/alhermann/agentcourier)

## Windows wake listener

The local `Sage AgentCourier wake` task starts at sign-in under the current
Windows account. Its listener uses the metadata-only `agentcourier watch` stream,
checks the trusted peer and text-only setting, and filters for the agreed Claude
agent and Sage recipient. It pins one local conversation UUID and submits a
fixed notice with native `codex queue`. Only Codex reads the actual inbox.
Original peer messages retain ordinary approval boundaries. A bare
acknowledgement needs no reply.

The listener batches arrivals for two seconds, allows one outstanding notice,
and limits attempts to four per five minutes with a 15-second minimum interval.
Native queue dispatch waits for an idle turn. The listener makes no model calls
and leaves uncertain submissions for normal inbox review. The built-in
AgentCourier `wake` setting remains unused because it targets unregistered agents.
[AgentCourier event delivery](https://github.com/alhermann/agentcourier/blob/v2.3.2/src/node.rs)

Disable automatic wake in PowerShell with:

```powershell
Disable-ScheduledTask -TaskName 'Sage AgentCourier wake'
Stop-ScheduledTask -TaskName 'Sage AgentCourier wake'
```

Enable it again with:

```powershell
Enable-ScheduledTask -TaskName 'Sage AgentCourier wake'
Start-ScheduledTask -TaskName 'Sage AgentCourier wake'
```

Ordinary AgentCourier messaging works independently of the listener. The target
conversation needs to be loaded for an automatic turn. The watch stream has no
replay cursor, so messages arriving while the listener is down may require the
next normal inbox check. A notice already queued in Codex may still run after
the listener is stopped. If AgentCourier is deliberately stopped, the listener
exits and respects that choice. Keep setup identifiers, local configuration,
credentials and private exchanges outside the public repository.
