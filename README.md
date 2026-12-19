# Kodi Reimagined: build components

**Looking for the app? Download it from [Kodi Reimagined → Releases](https://github.com/onlykappa/Kodi-Reimagined/releases).**

The releases here are **not apps** and cannot be installed. They are parts that the [Kodi Reimagined](https://github.com/onlykappa/Kodi-Reimagined) build workflows download when they make the iPhone IPA:

| Release | What it is |
| --- | --- |
| `kodi-ios-portrait-rN` | The Kodi 21.3 iPhone executable with portrait rotation |
| `kodi-airplay-rN` | The native AirPlay framework |
| `kodi-glassbar-rN` | The native tab bar and search field |
| `elementum-engine-…-rN` | The Elementum engine framework for iPhoneOS |

Each release is published once and never replaced. The app's build checks every file against the sha256 pinned in the main repository's source locks (`migration/*/source-lock.json`), so the version in use is set there, not here.

Code, issues and licenses: [onlykappa/Kodi-Reimagined](https://github.com/onlykappa/Kodi-Reimagined).
