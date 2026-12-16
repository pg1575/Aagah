# Aagah for Android (Play Store)

A Trusted Web Activity: the Play Store app opens the hosted Aagah web app full screen, with no browser bar,
using Chrome (or another browser that supports it) underneath. Push notifications, offline packs and sign-in
work as on the web. Updates to the web app reach Android users without a new release.

## Before the first upload

1. Host Aagah on HTTPS at your domain. Set `aagahHost` (your domain) and `aagahPackage` (for example
   `in.aagah.app`) in `gradle.properties`. The package name can never change after the first upload.
2. Make an upload key and keep it safe (not in this repository):
   `keytool -genkeypair -keystore aagah-upload.jks -alias upload -keyalg RSA -keysize 2048 -validity 10000`
3. Build the bundle (needs JDK 17+ and the Android SDK, `ANDROID_HOME` set):
   ```
   AAGAH_KEYSTORE=/path/aagah-upload.jks AAGAH_KEYSTORE_PASSWORD=... gradle bundleRelease
   ```
   The bundle is `app/build/outputs/bundle/release/app-release.aab`.
4. In Play Console, create the app, turn on Play App Signing, and upload the bundle to internal testing.
5. Copy the **app signing key** SHA-256 fingerprint from Play Console (Setup > App integrity), and the upload
   key's too if you install test builds outside Play. Put them on the server, comma separated:
   `ANDROID_CERT_SHA256=AB:CD:...` and `ANDROID_PACKAGE=in.aagah.app`. The server then answers
   `https://<your-domain>/.well-known/assetlinks.json`; without it the app shows a browser bar.
6. Store listing: screenshots, a privacy policy URL, the Data safety form (location for SOS and nearby help,
   phone number or email for sign-in, contacts you add, trip plans), and content rating.

Each release: raise `aagahVersionCode` by one and `aagahVersionName` as you like, then build again.
