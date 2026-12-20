# GT-King TV Settings review

Reviewed 2026-12-18 against Evolution X's cnb branch and LineageOS 24.0.

**Partial TV adaptation.** The original ten patches applied in order to
temporary copies of the touched LineageOS sources. No Android build, SELinux
policy compilation, device test or attestation result is implied.

## Source comparison

Each row compares complete files after patching the listed LineageOS snapshot
with the same paths at the Evolution X snapshot. File counts cover the union of
paths touched by that repository's patches. Whole-file differences can include
unrelated ROM changes. Three framework resource files had no same-path result.

| Component | LineageOS snapshot | Evolution X snapshot | Identical | Different | Unavailable |
| --- | --- | --- | ---: | ---: | ---: |
| Bionic | [ff3bb04](https://github.com/LineageOS/android_bionic/tree/ff3bb041547924ac1a7504e4b3bd3ea18169ca2f) | [e715e70](https://github.com/Evolution-X/bionic/tree/e715e7054d37de1bc345242a2fc95add6a705bbf) | 14 | 1 | 0 |
| Framework | [1688fd1](https://github.com/LineageOS/android_frameworks_base/tree/1688fd18778de2d521a1727e753e049745d70df4) | [6f0684b](https://github.com/Evolution-X/frameworks_base/tree/6f0684b2c113d077e809fab67d327ee3822e86c5) | 18 | 10 | 3 |
| System security | [123cc4a](https://github.com/LineageOS/android_system_security/tree/123cc4af487922618cd99f28d05736e47eba7b00) | [0630f98](https://github.com/Evolution-X/system_security/tree/0630f98d3b7cd4970dbb54eefb0c656f241dc382) | 10 | 0 | 0 |
| SELinux policy | [d6071a6](https://github.com/LineageOS/android_device_lineage_sepolicy/tree/d6071a6cf321eb14fbab96b9c2910ea5eccb5baa) | [09a80a3](https://github.com/Evolution-X/device_evolution_sepolicy/tree/09a80a300954b0bba3177b00dc45cd88315dd5fb) | 1 | 7 | 0 |

## TV interface and safety

The [LineageOS TV Settings base](https://github.com/LineageOS/android_packages_apps_TvSettings/tree/bd2d1dba22f3c9480020c0219a6f6571eb5e6265)
uses a Java preference fragment here. [Evolver's Kotlin screen](https://github.com/Evolution-X/packages_apps_Evolver/blob/16c3623389dca65e50f4e2932cf0c781287ec501/src/org/evolution/settings/fragments/miscellaneous/Spoofing.kt)
has separate per-app and Tensor selection pages. The TV screen uses switches
instead. Reset on TV changes seven switches and leaves imported documents in
place. The TV interface does not establish feature parity with Evolver.

The second TV patch adds confirmation with Cancel focused, refreshes switches
on resume, removes duplicate preference storage, and limits document reads to
256 KiB. That cap is a local precaution. It rejects unrelated activity results
and non-content URIs and avoids logging document identifiers or parsing errors.
The patch applied with git am. Java syntax, XML parsing and local string
references passed host checks. File access is still synchronous, so a slow
provider could stall the screen. Some settings writes still ignore failure.

The software key fallback changes the trust boundary. Treat software-held keys
as software-backed. Neither a matching upstream file nor a successful build
demonstrates hardware key protection, Widevine L1 or any integrity verdict.

## Remaining verification

- Compile TvSettings, framework, native services and SELinux policy together.
- Check navigation and cancellation with a remote, including after rotation,
  returning from Settings, and changing the active Android user.
- Use non-sensitive test documents to check oversized and malformed input,
  denied access, slow providers and cancellation. Inspect logs for privacy.
- Verify that failed writes cannot leave misleading switch states or success
  messages. Confirm the device reports the actual security level of its keys.

## TV preview shell

The third TV patch groups app overrides and adds read-only previews for
per-app profiles and Tensor app selection. On a remote, press Select to
open a description and Back or Close to return. The existing switches
remain separate. Clear and Reset confirmations still focus Cancel.

To add another preview, put a plain Preference under `hub_previews` in
`spoofing_hub.xml`. Give it a unique key, a localized title and summary,
and set `android:persistent="false"`. The fragment binds each row to the
same informational dialog. Keep actions and switches outside this group.

The fourth TV patch separates device features and adds informational rows
for TrickyStore, Play Integrity Fix and Pixel Props. Together the five
previews correspond to the five detail destinations in the
[Evolver cnb screen](https://github.com/Evolution-X/packages_apps_Evolver/blob/cnb/src/org/evolution/settings/fragments/miscellaneous/Spoofing.kt).
Each opens a Close-only dialog. The TV layout retains the existing Photos
and Snapchat switches regardless of installed apps.
