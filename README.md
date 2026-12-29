# cdidphonecamera
100% Vibecoded Claude Slop

## installation
1. Click the green "<> Code" button above, then Download ZIP
2. Unzip the project folder
3. Start it:
   - **Windows:** double-click `START.bat`.
   - **Mac:** open Terminal, type `bash` and a space, drag `START.command` into the window, press Enter.

### Mac, first time only
1. If it says Python is needed, install it from the page that opens, then start again.
2. In System Settings > Privacy & Security, switch on **Terminal** under both **Accessibility** (to control the game) and **Screen Recording** (to show it on your phone).
3. Quit Terminal with Cmd+Q and start again.
4. If macOS asks whether Python may accept incoming connections, click Allow.

## on your phone
Use the same Wi-Fi as the PC or Mac. The start window prints the addresses to open.

### Android
Open the "Open on your phone" address in Chrome. On the warning, tap Advanced, then Proceed.

### iPhone
First time only, so Safari trusts your PC:
1. In **Safari**, open the address ending in `/cert`. On the warning, tap Show Details, then visit this website.
2. Tap Allow to download the profile.
3. Settings > General > VPN & Device Management > **gyro-freecam CA** > Install.
4. Settings > General > About > Certificate Trust Settings > switch on **gyro-freecam CA**.

If the download does not work, email `gyro_ca.crt` to yourself, open it on the iPhone, and carry on from step 3.

Then every time:
1. Open the "Open on your phone" address in Safari.
2. Tap GYRO and allow motion access.

To get rid of Safari's bars, make a Home Screen icon:
1. With that address open in Safari, tap Share > Add to Home Screen. If it shows "Open as Web App", leave it on.
2. Open **Freecam** from the Home Screen instead of Safari.

If your PC's IP address changes, the icon stops working: delete it and add it again.

Held upright, turn on the rotation lock in Control Center so the page does not flip when you tilt.

Never share your link, `gyro_token.txt` or `gyro_ca_key.pem`. Delete `gyro_token.txt` to get a new link. If you delete the `gyro_ca` files, do the first time steps again.
To stop trusting the PC, remove the profile in VPN & Device Management.
