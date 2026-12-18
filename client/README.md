# client/ — Compose Multiplatform app (one UI for Android + Web)

Scaffold of the shared UI (milestone 3), implementing `docs/design/mockup.html`:
login → user list → user detail, dark/light theme, BuyMeACoffee icon in the title bar.

**Status: written but NOT yet built/verified** — no Gradle/Android SDK was available in the
environment where this was scaffolded. Expect a first build pass to fix version/API details
(Kotlin/Compose/Ktor versions in the gradle files are starting points).

## Layout

```
client/
├── composeApp/
│   ├── build.gradle.kts                     # KMP: androidTarget + wasmJs (browser)
│   └── src/
│       ├── commonMain/kotlin/timekprapp/
│       │   ├── App.kt                       # theme, screen state, session restore
│       │   ├── Theme.kt                     # light/dark color schemes + status colors
│       │   ├── api/Api.kt                   # Ktor client, models, expect declarations
│       │   └── ui/
│       │       ├── Components.kt            # title bar (BMC icon, theme toggle), TimeMeter
│       │       └── Screens.kt               # login / user list / user detail
│       ├── androidMain/                     # MainActivity, SharedPreferences token store,
│       │                                    #   network security config (trust user CAs)
│       └── wasmJsMain/                      # ComposeViewport entry, localStorage token store
├── build.gradle.kts / settings.gradle.kts / gradle.properties
```

## Build (on a machine with JDK 17 + Android SDK)

```bash
cd client
./gradlew :composeApp:assembleDebug                      # Android APK
./gradlew :composeApp:wasmJsBrowserDistribution         # web build
```

The wasmJs output can then be served by the API server (`static_dir` in
`/etc/timekpr-api/config.yaml`, see `../deploy/setup-wobbly.md` §7).

## Notes

- Server URL is the fixed constant `https://wobbly` (single machine, LAN only).
- The Android app trusts user-installed CAs (self-signed wobbly cert); install
  `cert.pem` as a user certificate once (see `../deploy/setup-wobbly.md` §2).
- TODO before release: real BuyMeACoffee URL (`BUYMEACOFFEE_URL` in
  `ui/Components.kt`), custom-amount dialog, subtract-confirmation dialog.
