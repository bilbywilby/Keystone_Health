# Reproducible builds

Verified on 2026-12-18: two clean clones of this repository, built at different
paths with the same pinned inputs, produced **byte-identical** unsigned release
APKs.

```
0ff3d4ed94988c235a8aad586d6258a15f87e729fc790182f184dcf147c16338  build-a.apk
0ff3d4ed94988c235a8aad586d6258a15f87e729fc790182f184dcf147c16338  build-b.apk
50888019 bytes each
```

## Pinned inputs

- Gradle wrapper 8.9 (`gradle/wrapper/gradle-wrapper.properties`, with `distributionSha256Sum`)
- Android Gradle Plugin 8.7.3, Kotlin 2.0.21, Compose BOM 2025.12.00
- Chaquopy plugin 15.0.1, CPython target 3.12 (`chaquopy { defaultConfig { version } }`)
- ABIs: `arm64-v8a`, `x86_64`
- Python dependencies: none (stdlib only; no wheels to resolve)

## Procedure

```bash
REPO=~/keystone_health
SDK=<android-sdk containing platforms/build-tools>
OUT=$(mktemp -d "$TMPDIR/chaquopy-repro.XXXXXX")
trap 'rm -rf "$OUT"' EXIT
cd "$REPO"
LC_ALL=C sha256sum -c MANIFEST.sha256 --quiet
for tag in a b; do
  git clone -q "$REPO" "$OUT/src-$tag"
  printf 'sdk.dir=%s\n' "$SDK" > "$OUT/src-$tag/local.properties"
  ( cd "$OUT/src-$tag" && PYTHONDONTWRITEBYTECODE=1 \
      ./gradlew --offline --no-daemon --no-configuration-cache :app:assembleRelease )
  cp "$OUT/src-$tag"/app/build/outputs/apk/release/*unsigned.apk "$OUT/build-$tag.apk"
done
sha256sum "$OUT"/build-*.apk
cmp -s "$OUT/build-a.apk" "$OUT/build-b.apk" && echo EXACT_BYTE_MATCH || echo DIFF_DETECTED
```

## Notes

- `local.properties` (gitignored) must be recreated in each clone with `sdk.dir`.
- Unsigned APKs are compared first: v2/v3 signing blocks and timestamps differ by
  design unless signing is done deterministically.
- If a difference appears, unpack both APKs and compare `META-INF/`, `lib/<abi>/`,
  `assets/`, `res/` entry hashes to find the first diverging member.
- Chaquopy on Gradle 9.x can hit configuration-cache serialization issues on
  external Python checks; `--no-configuration-cache` keeps this recipe stable.
