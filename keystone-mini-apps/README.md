# Keystone Mini Apps

AntiGem mini apps (HTML/CSS/JS on the AntiGem SDK) built for the Keystone Health
patient audit workspace. Each folder is one app with its own `manifest.json`,
icon and id; install them from the Mini Apps grid.

| Folder | App id | Purpose |
|---|---|---|
| keystone-claim-check | com.keystone.claimcheck | Claim cost-share variance checker with local audit trail |
| keystone-appeal-ready | com.keystone.appealready | Dispute letter readiness checklist, statute applicability and appeal deadlines |
| keystone-rights-guide | com.keystone.rightsguide | Bilingual EN/ES consumer rights browser |
| keystone-packet-inspector | com.keystone.packetinspector | Audit JSONL / rate-filing HTML / manifest inspector with hash badges |
| keystone-export-viewer | com.keystone.exportviewer | MANIFEST.sha256 verification with on-device SHA-256 |

All apps are offline-first and declare no permissions (own storage and the
native file picker only).
