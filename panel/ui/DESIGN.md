# Panel design

The four bottom tabs — Catch-up, Map, Problems and Work — stay in a fixed
bar within thumb reach. At 360 pixels wide they fit on one row, with at least
48-pixel tap targets and room for the phone's bottom safe area. Content wraps.
The group view buttons expose existing views without removing their controls:
Catch-up: report and pending approvals together; Map: Nodes, Job tree, Flows and Conductor;
Problems: Fix-it; Work: Queue, Projects, Bots and Usage. The ⋮ menu contains
Logs, Health and Context. A job tree starts folded; tap a job's plain summary
to see details and its helpers. A current stall count is visible on every tab
and links to Problems; cached or unavailable status is marked as such.
The existing polling and event connection remain active, including flow stall
and health events.

Cards put attention, problems and unseen nodes before quiet successes where
the available data allows it. The same colours mean OK, attention, problem and
unknown throughout; words remain visible, so colour is never the only clue.
Light and dark colours follow the phone setting and are chosen for readable
contrast. The usage bar shows used and left values; an empty outlined bar and
"unknown" mean there is no usable measurement, not zero usage.

Approval cards show the request kind, requester and effect. The current API
does not supply the requester or effect, so the panel says they are unknown
rather than guessing. Approve and Decline are separated, and sample mode cannot
submit a decision. Catch-up begins with 8-hour or 2-day report counts and the actual
window, followed by recorded activity, pending approvals and mark-read.
Mark-read retains the original browser checkpoint; automatic recovery
is marked unknown until its own verified read source exists. Routine
routing logs stay in Logs. The write-access settings remain available
under an expandable control. Completed approvals stay in Conductor
action outcomes when recorded, not in the pending-answer list.

The panel uses system fonts and local assets only. It keeps the existing data
sources, refresh and approval behavior; the rendering changes only how the
available data is presented.

Work puts Research, Building, Legal engine, Training and Uncategorised jobs
in groups, using recorded batch IDs, parent jobs, projects or lanes. Each
group shows completed jobs versus recorded jobs (not a prediction). A
missing automatic-run setting or finish estimate remains unknown. A
deadline is not a finish estimate. Existing pause, resume and steering
controls remain inside expandable jobs; the panel does not run or bypass
the batch scheduler. Lanes show authenticated public routing decisions
and agree/disagree actions; a safe disagreement needs fresh approval.
These decisions are never cached or queued offline. Sample feedback is
read-only.
