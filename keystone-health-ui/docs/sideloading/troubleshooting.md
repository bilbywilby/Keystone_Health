## Verification Checklist

* [ ] **iOS & Signing Eligibility:** Confirm exact iOS/iPadOS version and hardware model before choosing a signing path or updating iOS.
* [ ] **DNS Profile State:** Verify the intended DNS profile is installed and active in Settings -> General -> VPN and Device Management, with no conflicting VPN or override active.
* [ ] **Install & Trust Cycle:** Confirm the signing app or sideloaded app launches without verification errors and its developer/enterprise trust state matches the chosen workflow.
* [ ] **Refresh Transport & Cadence:** Verify the 7-day refresh window is tracked, refresh runs over Wi-Fi rather than cellular, and SideStore uses WireGuard loopback where required.
* [ ] **Data & Limit Check:** Confirm app data backups are current before major changes and track free-account app count and App ID limits separately from container bypasses.
