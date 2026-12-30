# macOS Code Signing & Notarization Runbook (`RELEASE_SIGNING.md`)

> Strictly for distributing signed `.dmg` / `.app` builds of **`islamic-reel-pl`** (`com.projuktilabs.islamic-reel-pl`). Zero telemetry, local-only.

## Prerequisites
- Apple Developer Program membership (`Developer ID Application` certificate installed in Keychain)
- App-specific password stored in Keychain profile:
  ```bash
  xcrun notarytool store-credentials "HMS_NOTARY" \
    --apple-id "<apple-id>" \
    --team-id "<TEAM_ID>" \
    --password "<app-specific-password>"
  ```

## Build, Sign, Notarize & Staple
```bash
export APPLE_SIGNING_IDENTITY="Developer ID Application: Your Name (<TEAM_ID>)"
pnpm --filter @islamic-reel-pl/desktop tauri build --target aarch64-apple-darwin

DMG="apps/desktop/src-tauri/target/aarch64-apple-darwin/release/bundle/dmg/Hadith Motion Studio_0.1.0_aarch64.dmg"
xcrun notarytool submit "$DMG" --keychain-profile "HMS_NOTARY" --wait
xcrun stapler staple "$DMG"
spctl --assess --type open --context context:primary-signature --verbose "$DMG"
```
