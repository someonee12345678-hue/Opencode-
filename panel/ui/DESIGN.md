# Panel design

The six bottom tabs—Nodes, Queue, Approvals, Usage, Logs and Morning report—
stay in a fixed bar within thumb reach. At 360 pixels wide, all six fit in one
row without sideways scrolling. Buttons and the sample-data control have at least
48 pixels of height. The bar leaves room for the phone's bottom safe area;
content wraps instead of scrolling sideways.
Projects, Bots, Fix-it, Conductor, Health, Context and Flows remain available
from a separate More menu outside the six-tab bottom bar.

Cards put attention, problems and unseen nodes before quiet successes where
the available data allows it. The same colours mean OK, attention, problem and
unknown throughout; words remain visible, so colour is never the only clue.
Light and dark colours follow the phone setting and are chosen for readable
contrast. The usage bar shows used and left values; an empty outlined bar and
"unknown" mean there is no usable measurement, not zero usage.

Approval cards show the request kind, requester and effect. The current API
does not supply the requester or effect, so the panel says they are unknown
rather than guessing. Approve and Decline are separated, and sample mode cannot
submit a decision. The morning report begins with counts (or unknown), followed
by the existing details and the mark-read button.

The panel uses system fonts and local assets only. It keeps the existing data
sources, refresh and approval behavior; the rendering changes only how the
available data is presented.
