# client/ — Compose Multiplatform app (one UI for Android + Web)

Standard Compose Multiplatform Gradle layout (see `docs/PLAN.md` §3, §6;
design mockup: `docs/design/mockup.html`):

```
client/
├── composeApp/
│   └── src/
│       ├── commonMain/    # shared UI: login, user list, user detail screens,
│       │                  #   view state, Ktor API client, theme (light/dark),
│       │                  #   BuyMeACoffee title-bar button
│       ├── androidMain/   # Android target (MainActivity, token storage)
│       └── wasmJsMain/    # Web target (Kotlin/Wasm) — build output is served
│                          #   by the FastAPI server at https://wobbly/
├── build.gradle.kts
└── settings.gradle.kts
```

Server URL is a fixed constant: `https://wobbly` (single machine, LAN only).
