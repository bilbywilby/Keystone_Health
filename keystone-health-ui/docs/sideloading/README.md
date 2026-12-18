## Quick-Reference Table

| Workflow / Area | Key Rule or Cadence | Primary Guardrail / Watchout | Target Doc |
| :--- | :--- | :--- | :--- |
| Method Selection | Match signing path to iOS range, PC availability, and refresh needs | TrollStore eligibility depends on iOS range; updating can lose eligibility | `methods-comparison.md` |
| Enterprise & DNS | Keep required DNS profile active; follow the before/after install cycle | Do not switch DNS to Automatic or another profile/VPN; avoid eSign | `enterprise-dns-setup.md` |
| 7-Day Refresh | Refresh on a 7-day cycle over Wi-Fi; SideStore uses WireGuard loopback | Cellular refresh does not work; refreshing does not bypass 3-app or 10-App-ID limits | `refresh-and-revocation.md` |
| Blacklist & Revocation | Below iOS 27 uses Omega path; iOS 27+ waits for a new leaked cert, resets, or switches path | Staying on the wrong DNS or leaking DNS increases revocation/blacklist exposure | `refresh-and-revocation.md` |
| Fault Triage | Check DNS state, profile/certificate trust, and refresh transport in order | Delete before reinstalling when a signed app fails verification or crashes | `troubleshooting.md` |
