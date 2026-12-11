# Raza Points Calculator

Calculate a para athletics score from a throw, jump or race, or enter a target score to find the required performance. The calculator includes Senior and Junior divisions and 422 combinations of event, category and sport class in the 2025–2026 World Para Athletics scoring tables.

## Android app

Download the signed [RazaPoints-1.0.0.apk](releases/RazaPoints-1.0.0.apk) and open it on Android 10 or newer. It includes the scoring tables and runs offline. Its SHA-256 is `8c742d1f16be84f62eb3ead00e12d1d1263782597ae067ffd282ae22d68933c0`.

## Run the web app locally

From the repository root, run the following command with Python 3.

```sh
python3 -m http.server 8000 --directory raza-calculator/dist
```

Open [the calculator](http://localhost:8000) in a browser. Choose **Junior** or **Senior**, select the event and sport class, and enter the performance. For example, the junior men’s F11 shot put table gives 1,000 points for 12.13 m using the senior-weight implement.

## Check the scoring results

Use Node.js 24 or later. The checks compare the calculations with the supplied workbooks and PDF parameters, including the table differences documented in the app’s scoring guide.

```sh
node check.mjs
node junior-verify.mjs
```

## Verify the bundled APK or build your own

The Android build scripts use Python 3, the Python `cryptography` package, Inkscape and OpenSSL. The following commands assume these tools are installed and you are in the repository root.

To verify the bundled APK and test the scoring code extracted from it, run:

```sh
python3 android-build/verify_release.py releases/RazaPoints-1.0.0.apk
node android-build/check-packed.mjs
```

To build from source, run:

```sh
python3 android-build/package_app.py
python3 android-build/verify_release.py
node android-build/check-packed.mjs
```

The build writes the new APK to the repository root and generates a local signing key on first use in `android-build/private-signing/`. Keep that directory private and backed up for future builds. Android requires the same signing identity to update an installed copy.

The individual font licenses are in [the assets directory](raza-calculator/dist/assets/).
