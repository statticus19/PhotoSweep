# PhotoSweep 0.5.10

PhotoSweep is a native, unsigned DSM package for reviewing personal photos and videos. It uses your DSM account and runs without Docker. This experimental build targets x86-64 Synology systems running DSM 7.4.1-90080 or later. The DS218+ and DS224+ are the development targets.

> [!WARNING]
> **Reject schedules permanent deletion of the original file after 30 days.** There is no second confirmation. Cleanup can run while you are signed out. Restore mistakes in Queue before the deadline. Existing rejections keep their original dates, so overdue files can be deleted immediately after an upgrade. Deletions may propagate to synced devices. Do not rely on a recycle bin. Keep a separate backup and try disposable copies first.

## Install or upgrade

1. Download the SPK from [GitHub Releases](https://github.com/statticus19/PhotoSweep/releases). The source code ZIP is for developers.
2. Check that DSM user homes are enabled and that the reviewing account can read its own Photos folder. The backend needs Python 3 with SQLite. Install Synology's Python 3 package if needed.
3. In DSM, open **Package Center → Manual Install**. Select the SPK, review the unsigned package warning and finish installation. For upgrades, install over the existing package to retain its data.
4. Start PhotoSweep from the DSM main menu. Sign in through DSM and open **Library**. The default is your own Photos folder. Choose any additional folders within your home and select **Save folders**.
5. For unattended cleanup where the package lacks write access, follow [Signed-out cleanup](#051-signed-out-cleanup) below. Run the scheduled task as the reviewing user. Never grant broad access to all homes.

## Reinstall

Keep a copy of the SPK and back up the package data in `/var/packages/PhotoSweep/var` separately from the original photos. Uninstalling can remove the index, preferences, review history and queue. A fresh install alone cannot recover those records. Review any pending deletions before restoring old data. After reinstalling, check the existing DSM scheduled task before creating another one.

## Build from source

Use x86-64 Linux with GCC and static libc, ImageMagick (convert), Python 3 with pip, base64, gzip and tar. From the repository root run `sh build.sh`. The script downloads geographic data and builds `PhotoSweep-0.5.10.spk` in the current directory. No personal account details or API keys are needed to build the package.

## Using PhotoSweep

Launch PhotoSweep or bookmark /webman/3rdparty/PhotoSweep/index.html on your DSM origin. Library opens a NAS folder picker rooted at the authenticated home. Include or exclude subtrees, then Save folders. Photos is the initial selection. Review here scopes a session to an included directory. Remove drops a rule and reverts to inheritance. Review history is retained separately. Only indexed selections appear in the queue.

Use the Keep, Reject, Skip and Undo buttons. Expand requests the original. Reject starts a 30-day hold. After the hold, automatic deletion runs without confirmation, including for previous rejections. Session size counts reviews including skips. Shuffle starts another session. Screenshot filtering matches paths and equal sizes are only duplicate candidates. Video and HEIC support depend on available File Station previews and browser codecs.

The low-priority scanner refreshes registered libraries every 15 minutes and publishes the first 12 items before subsequent batches. The UI reads 50 at a time. Index paths, sizes, preferences and decisions are private package data. Direct scanning requires readable folders, matching home ownership or a system-owned directory, and user-owned regular media. Hidden and system entries, symlinks and hard-linked files are skipped. Partial scans report skips. If direct access fails the browser can enumerate through File Station while open. This fallback requires HTTPS and File Station permissions, uses separate decision IDs compatible with the corresponding 0.2.6 mode and rescans on launch. Do not grant blanket homes permissions. Test access with ordinary DSM accounts.

Run python3 test_gateway.py and python3 test_index.py as an ordinary Linux user and node check_v3.js for the simulated DSM UI. PhotoSweep.html and check.js are the older standalone demo. Hardware and mobile testing remain necessary.

### Bookmark sign-in
On a missing session the launcher embeds the same-origin DSM root and checks for an authenticated gateway response for up to ten minutes. If framing is blocked, use Open DSM in a new tab and return to the original tab in the same browser. Continue retries manually. No credential form is implemented in PhotoSweep. A standalone mobile window may have separate cookies from Safari.

### 0.3.2
The bundled red-winged blackbird comes from statticus19/link-in-bio. Keep decisions bridge both access modes per account on the same NAS using home-relative path, size and modification time in seconds. The next direct scan imports existing matching approvals. Renames, metadata changes and other NAS installations may cause another review. Equal path, size and timestamp can also mask a replacement. Skips are eligible again. Video adds HEAD handling, manual play and typed blob retry up to 100 MiB. No transcoding.

### 0.4.1 media details

Info displays the original filename, home-relative folder, file size, format and available metadata. The location caption and Info share metadata read from the first MiB of the original image. Embedded TIFF/EXIF support is best effort, including for HEIC. File modification time is separate from capture time. Video dimensions and duration depend on browser playback support.

### 0.4.2 GPS
Info reads embedded photo EXIF latitude, longitude and optional altitude locally. The embedded map shares coordinates with OpenStreetMap when loaded. No reverse geocoding runs on load.

### 0.5.1

Upgrading arms all dated rejections for every account on this NAS, including old preview entries. Their original deadlines are retained. Overdue files may be permanently deleted immediately. Restore cancels pending deletion. Deletions may propagate through sync. Keep independent backups. No recycle bin is guaranteed.

The worker checks about every five minutes between scans, revalidating the account, configured folders, file identity and current decisions. It unlinks matching regular files where the package can write. If the package cannot write, an open signed-in review page automatically tries File Station after scanning. File Station uses HTTPS and checks the path, size and modification second before deletion. Avoid concurrent replacements since File Station deletes by path. Restricted access, missing index entries, changed files, excluded folders and unavailable services may prevent cleanup. Check Queue for retries. No password is stored. Run python3 test_cleanup.py as an ordinary Linux user for temporary-file expiration tests.

Random sessions sample indexed items afresh. Scanners shuffle folders and entries. Early results can only include files discovered so far. Ordered filters remain available. Info includes Download original for photos and videos. Files larger than 100 MiB use browser downloads with DSM cookies instead of in-memory copies.

The fallback location is an approximation using the nearest listed settlement. Caption lookup stays local. Data from GeoNames (https://www.geonames.org/, CC BY 4.0 https://creativecommons.org/licenses/by/4.0/) via Ajay Thampi's reverse_geocoder 1.5.1. cities.py selects and sorts coordinates and locality/region names for offline use. Building requires Python 3 with pip or CITY_ARCHIVE pointing to the pinned source distribution.

### 0.5.1 signed-out cleanup

No end-user deletion toggle exists. Reject starts the existing 30-day hold. Google Maps opens with the photo coordinates only when tapped.

For homes the package cannot write, an administrator can set up DSM Control Panel → Task Scheduler → Create → Scheduled Task → User-defined script. Create one daily task per reviewing account on the NAS used for review. Choose the actual home owner as User. Use this command in Task Settings.

    /bin/sh /var/packages/PhotoSweep/target/backend/cleanup.sh

The helper runs without a DSM browser session. It refuses root, derives the account from the OS and accepts no home path or username. The package worker checks Linux local socket credentials and returns only that account's overdue entries. The helper checks the package variable directory owner against the server UID and rechecks the selected path, file identity and ownership. Old File Station tickets without paths can require a home library scan. Access is restricted to selected folders under the account's canonical home. No package-wide homes grant or stored password is needed. DSM administrators retain their existing administrative permissions outside this app.

For a diagnostic run, append a space and check to the command. It checks included folders and due entries without removing anything through the helper. A positive directory permission check cannot guarantee deletion under all DSM ACLs. Existing package and browser cleanup continue independently. Inspect task results for blocked access, connection failures or mismatched files. The package must be running. Local IPC requires a shared Linux network namespace and matching package account and var directory ownership. Run python3 test_scheduler.py as an ordinary Linux user for socket pair tests. Confirm DSM support on the target system.

### 0.5.2

Review actions use buttons only. The caption shows the nearest city and region when available, otherwise it stays blank. Photo metadata is read locally after a short delay, reusing the original image when available. Info retains the filename and adds Open folder in File Station and Copy folder path. The DSM launcher uses the current origin and personal /home alias. Link handling depends on DSM and the browser.

### 0.5.3
Info resolves the containing folder through Synology Drive's read-only Files.get API, using the signed-in user's My Drive (home). The button uses the current NAS origin, preserves large IDs and does not change sharing permissions. Requires a Drive-indexed folder and Drive access. Actual routing and mobile app handoff depend on DSM, Drive and browser configuration. File Station and Copy folder path remain available.

### 0.5.4

Caption and Info prefer the containing US Census place and full state name. Offline boundary tiles use the U.S. Census Bureau CitySDK 2019 1:500,000 place dataset for all states and DC. Boundaries are generalized and may differ from current city limits. The GeoNames nearest-settlement lookup remains for locations outside coverage. The builder downloads the Census files from github.com/uscensusbureau/citysdk or accepts PLACE_CACHE for prepacked state inputs. Run node check_places.js /path/to/extracted/ui to verify packaged place labels.

### 0.5.5
Experimental mobile Drive handoff. Desktop keeps the web link. On mobile, the Info panel reads the same-origin Drive landing page and looks for a synodrive URL containing the selected folder ID. PhotoSweep does not create shares. An explicit app button means a candidate was found. iOS falls back to the browser after a delay if the page stays visible. Android uses a package-targeted intent with a web fallback. If Drive renders the link only in JavaScript, the static lookup may find nothing. Device prompts and app support vary. Run node check_mobile.js to simulate handoff with fixture URLs.

### 0.5.6

Mobile folder links use Drive's getDriveLink and getDriveDSID literals when recognizable. iOS uses Synology's HTTPS handoff, which may send the NAS host, disk ID and folder URL to driveupdate.synology.com. Android uses the Drive package intent with browser fallback. Mobile users can also open the web folder directly. Desktop and unidentified page formats use the original browser route. No session or sharing tokens are appended.

### 0.5.7

Removed both copy buttons from Info. The filename, folder, original download and folder links remain available.

### 0.5.8

Info resolves personal Photos items using read-only folder and item lists. The timeline link uses the current DSM origin without sharing or session parameters. Native app handling is unverified. Lookup stops after 50,000 entries per folder and requires a child folder to infer the Photos root ID for loose files.

### 0.5.9

The full-width Open Synology Photos in browser link follows the Drive controls in Info.

### 0.5.10

Info loads the standard OpenStreetMap embed for GPS photos within the map latitude range. The browser sends the coordinates and IP address to OpenStreetMap when the map loads. No key is needed. The separate Google Maps link sends the coordinates to Google only when tapped. Offline users can still see the local city estimate.
