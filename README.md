# cdidphonecamera

STILL IN BETA! BUGS MAY OCCUR

## installation
1. Click the green "<> Code" button above, then Download ZIP
2. Unzip the project folder
3. Double-click `START.bat`.

### updates
`START.bat` checks for a new version and asks before installing it. Your link, certificates and `shots/` are kept.

To release one, raise the number in `VERSION` (like `7.3`) and push to `main`.

## on your phone
Use the same Wi-Fi as the PC. `START.bat` prints the addresses to open.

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
