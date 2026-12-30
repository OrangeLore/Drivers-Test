# Road Trip Practice 1.0.3 â€” Alberta Class 7 accuracy and learning update

- Rechecked the 355 existing Alberta question records against the official Spring 2026 Alberta Driverâ€™s Guide and current evidence; existing question IDs were retained. 85 original records had wording, answer, source, or association corrections; 270 required no change. The complete outcome ledger is in `docs/QA-QUESTIONS-BASE.md` and `docs/QA-QUESTIONS-MORE.md`.
- Added 23 original, nonduplicate study questions targeting useful missing concepts. Current bank: 378 Alberta questions, including 48 picture-linked questions. These are independently authored practice questions, not actual restricted exam questions, and no passing result is promised.
- Current rules include the move-over/slow-down duty for stopped flashing roadside vehicles, school/playground times with posted/local exceptions, the urban single solid yellow exception and the dated Alberta collision-reporting threshold changing on January 1, 2027.
- Visual material uses reviewed Alberta guide crops, explicitly labelled diagrams/adaptations, stable association checks and visible source references. See `docs/SIGN-REVIEW.md` and `tools/sign_associations.json`.
- Improved quiz integrity and learning feedback; preserve existing Ontario content, device scaling, nickname profiles, local progress and rewards. The practice exam remains 30 questions, 25 needed to pass. Study remains offline.
- Added Settings > App updates: manual check, optional device-local startup check off by default, and a browser link to a validated official GitHub Android release asset. The app never installs an update or uploads learner information. Android confirms installation and checks the existing certificate and version code.

## Install privately

Install the signed 1.0.3 APK over the existing Road Trip Practice app without uninstalling or clearing app data. The app's package is `org.driverpractice.roadtrip`, versionCode 4. If Android requests permission to install unknown apps from the chosen browser/file manager, temporarily allow only that source and disable the permission after installing. Do not bypass Play Protect warnings. The update is not public until separately approved and published.

## Sources

Government of Alberta, *Driverâ€™s Guide: Cars and Light Trucks*, Spring 2026, PDF SHA-256 `44674c9522de5fc61adb3a37a45b9cad549ebb941dd526b275b226fbc4b4d7d9`: https://open.alberta.ca/dataset/387f4e8a-6c0a-456a-ab31-995aadaf1f2b/resource/5babee5c-040d-4e41-981a-04f22e839aac/download/tec-drivers-guide-2026.pdf . Contains information licensed under the Open Government Licence â€“ Alberta: https://open.alberta.ca/licence . Original practice content and diagrams are not Government of Alberta endorsement. For exact current rules, refer to the cited official government pages in the QA ledgers.

Desktop optional utilities now preserve existing generated-set files, return a real failure exit code, keep handbook and learner files out of cleanup, and default cleanup to a bytecode-only preview. Private shared web storage remains last-write-wins for simultaneous same-profile edits; the health display reports configuration, not proven local model reachability. These are known desktop limitations, not Android study requirements.
