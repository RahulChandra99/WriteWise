# Signing and notarizing the macOS build

Without this, the release workflow ad-hoc signs the app, so people have to right-click it and choose **Open** the first time. With it, the `.dmg` is signed with your Developer ID and notarized by Apple, and opens like any other app.

You need a paid [Apple Developer Program](https://developer.apple.com/programs/) membership.

1. In Xcode (or at developer.apple.com → Certificates), create a **Developer ID Application** certificate.
2. In Keychain Access, export it with its private key as a `.p12` file, and set a password.
3. At [appleid.apple.com](https://appleid.apple.com) → Sign-In and Security, create an **app-specific password**.
4. In the GitHub repo, go to **Settings → Secrets and variables → Actions** and add:

| Secret | Value |
|---|---|
| `MACOS_CERT_P12` | the `.p12` file as base64: `base64 -i cert.p12 \| pbcopy` |
| `MACOS_CERT_PASSWORD` | the `.p12` password |
| `MACOS_SIGN_IDENTITY` | e.g. `Developer ID Application: Your Name (TEAMID1234)` |
| `APPLE_ID` | your Apple ID email |
| `APPLE_TEAM_ID` | your 10-character team ID |
| `APPLE_APP_PASSWORD` | the app-specific password |

The next tagged release (`v*`) is then signed with the hardened runtime, notarized, and stapled automatically.
