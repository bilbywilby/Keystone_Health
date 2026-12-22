# On-device verification - 2026-12-22

Accessibility and behaviour pass on the newest v13 screens, run through the
Android Automation MCP (Shizuku shell) by reading the accessibility tree that
TalkBack consumes.

- **Device**: Pixel 10a, Android 17 (API 37)
- **Build**: `com.keystone.health.debug`, Keystone Health 1.1.0 (versionCode 3),
  commit `98976dc`, installed from Build & Test run `51090239155`
- **Method**: `android_get_ui_tree` / `android_tap` / `android_scroll`; TalkBack
  itself was not toggled (a system accessibility setting), the semantics tree
  was inspected instead.

## Results

| Check | Result |
| --- | --- |
| Tab row scrolls through all 17 destinations | Pass - row scrolls to the end (Glossary, Privacy, Comfort, Plans, RA Sheet) and back |
| RA Sheet chips | Pass - `All` + `RA1..RA9`, each with content description `Rating area N` |
| RA Sheet county data | Pass - "67 counties across 9 rating area(s)"; Adams RA7, Allegheny RA4, Armstrong RA4 match `rating_area_counties.csv` |
| RA Sheet modal | Pass - opens in place over the claim view (no navigation), tier segmented buttons Bronze/Silver/Gold, selecting Silver narrows the rows to RA1/RA2/RA3/RA9 Silver, Close returns to the view |
| Plans board | Pass - 4 tabs, 3 plan headers, metric rows, `Best` badge with content description `Best value for Monthly premium` on Independence Blue Cross |
| Comfort dashboard | Pass - live preview card, text scale segmented control (`Large` updates the label to 135%), `Español` switches the preview copy, contrast Standard/High, read-aloud switch and voice-speed slider |
| Aa control announcement | Pass - the control is its own node (`Text size: Normal`) with the `Aa` label; the header text is separate, so no double-read |
| Text-scale persistence | Pass (verified on the previous debug build) - `Large` survived HOME -> `am kill` -> Recents restore |

## Findings

None - no code change was needed.

## Notes

- The debug build is signed with a per-CI-run key, so installing a newer debug
  build requires uninstalling the previous one; its synthetic test data was
  discarded. The release app `com.keystone.health` was not touched.
- After the pass the app was left on the Comfort screen with English and
  Normal text size.
