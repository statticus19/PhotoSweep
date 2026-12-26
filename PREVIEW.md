# PhotoSweep 0.1.0 preview

Open PhotoSweep.html in a current desktop browser. Try the sample scenes first. Swipe left or right, use the buttons, or use left/right/up/down for reject/keep/skip/undo. Library selects local files or a folder. Folder selection may show a browser upload prompt. The offline page reads files with blob URLs and sends no requests.

Review decisions and the 30-day queue exist only in this tab. Reloading or replacing the selection resets them. Selecting a filter or shuffling resets undo history. A failed preview cannot be marked keep/reject. Browser codec support varies. Live Photos appear as separate files.

## Developer build

From this directory run sh build.sh on Linux with ImageMagick (convert), tar and gzip. The unsigned SPK targets DS218+ and DS224+ on DSM 7.4.1-90080. It registers a DSM launcher and checks the package status and DSM session through authenticate.cgi. It does not request home folder permissions or run a background service. Its only package state is an enabled marker. The browser file picker reads the client device.

Run node check.js with Node 20+ for simulated DOM tests. python test.py requires Playwright, Chromium and ffmpeg for integration testing.

## Hardware validation pending

Use a test NAS or isolated DSM test environment before production. Verify Package Center installation, start/stop, launcher URL, CGI execution and authentication with an active and expired session. Check that a stopped package denies new requests. Test two accounts and a signed-out window. Do not grant access to homes for this build.

Future work includes server-side per-user library isolation, persistent decisions, HEIC previews, Live Photo grouping and a recovery workflow. No destructive worker is included.
