# Accessibility checklist

Target: WCAG 2.2 AA plus Android/Compose accessibility guidance. The people who
need this app most skew older and more disabled than typical Android users, so
these are release gates, not polish.

## Release gates (P0 -- block release)

- [ ] Every interactive element has a TalkBack label and role.
- [ ] Every icon-only button has a `contentDescription`; decorative images use `null`.
- [ ] Nothing is conveyed by color alone (pair with shape, icon and text).
- [ ] Touch targets are at least 48dp (`Modifier.minimumInteractiveComponentSize()`).
- [ ] Text scales to 200% without clipping, overlap or hidden controls.
- [ ] Text contrast >= 4.5:1; icons and graphical boundaries >= 3:1.
- [ ] Focus order matches visual order; dialogs and sheets trap focus and restore it on close.
- [ ] No content depends on motion; animations respect the system animator scale.
- [ ] Charts expose a text summary or data table.

## Global Compose rules

```kotlin
// Decorative icon
Icon(Icons.Default.Info, contentDescription = null)

// Section heading
Text("Deadlines", modifier = Modifier.semantics { heading() })

// Toggle with state announced
Modifier.toggleable(value = checked, role = Role.Checkbox, onValueChange = ...)

// Status text announced when it changes
Text(status, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })

// Progress must not rely on the wave animation
LinearProgressIndicator(
    progress = { ratio },
    modifier = Modifier.semantics {
        progressBarRangeInfo = ProgressBarRangeInfo(ratio, 0f..1f)
    },
)
```

Rules:

- Use `sp` for text, never fixed `dp` heights that clip at large font scales.
- Prefer `Modifier.semantics(mergeDescendants = true)` for compound rows so
  TalkBack reads one coherent label.
- Announce errors with `error("...")` on the field and a visible message.
- Bottom sheets and dialogs need a title and a dismiss action.
- Keep a static fallback for every animated indicator.
- Support dark mode, high-contrast mode and RTL layout direction.

## Screen-specific notes

### Coverage-type router (#63)

- Use `SingleChoiceSegmentedButtonRow`/`ToggleButton` with
  `Modifier.selectableGroup()` on the parent and `Role.RadioButton` semantics.
- Announce the selection ("Medicaid, selected, 1 of 5").
- The choice must be changeable later; do not lock the member into a wrong plan
  type.
- Show, in text, which deadlines/process each choice changes.

### Biometric case vault (#66)

- `BiometricPrompt` supplies its own accessible UI; do not draw a second one.
- Request `BIOMETRIC_STRONG or DEVICE_CREDENTIAL` so members without enrolled
  biometrics can still unlock with the device credential.
- Set `FLAG_SECURE` on the Activity and hide content in the recents thumbnail.
- The wipe action needs re-authentication, a typed confirmation, and a TalkBack
  dialog that states exactly what is deleted (database, WAL/SHM, cache, key).
- `USE_BIOMETRIC` is a normal permission; no runtime prompt.

### Deadline clock (#64)

- The ring/wave is decorative: expose `progressBarRangeInfo` plus a text label
  ("12 of 60 days remaining").
- Reminders must be reachable without notifications (in-app banner and list).

### Morphing case-status badge (#65)

- Semantics label includes the state ("Case filed"); shape is reinforcement only.
- Ensure the morph respects reduced motion (cross-fade instead).

### Letter scanner (#61)

- Camera preview (if in-app) needs a description and a shutter button label.
- Each extracted field is a labelled `OutlinedTextField`; low confidence is
  shown with text and an icon, not only a warning color.
- The "Explain" sheet gets focus on open and returns focus to the trigger.

## Material 3 component notes

- Progress indicators: `LinearProgressIndicator` already exposes
  `progressBarRangeInfo`; never let the wave/animation be the only signal.
- Morphing badges: put the state in the semantics label; respect reduced motion
  by cross-fading instead of morphing.
- Wavy progress: keep a static fallback for reduced-motion and low-power modes.
- `SearchBar`: its API changed across Material 3 releases -- pin the version and
  re-check semantics (expanded/collapsed states) after an upgrade.
- Filter chips: the selected state must be conveyed by text or icon, not only by
  container color.
- Every add-on in `docs/M3_ADDONS.md` must pass the P0 gates at the top of this
  file before release.

## Verification

Automated (instrumented; requires a device/emulator):

```kotlin
@get:Rule
val composeRule = createAndroidComposeRule<MainActivity>()

init {
    composeRule.activityRule.scenario.onActivity {
        AccessibilityChecks.enable().setRunChecksFromRootView(true)
    }
}
```

Manual script (every release):

1. Enable TalkBack; swipe through each screen; confirm order, labels and actions.
2. Set font scale to 200%; confirm nothing clips or disappears.
3. Enable high-contrast text and dark mode; re-check contrast.
4. Rotate the device; confirm state survives.
5. Test with the screen reader only (no visual reference).

These checks need an Android device/emulator and cannot run in this workspace
(no Android SDK). They are specified here so CI and manual review can enforce
them.
