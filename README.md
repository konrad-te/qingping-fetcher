# Qingping Twitch Overlay

This project reads live data from a Qingping sensor over Bluetooth and shows it in a small browser overlay. You can use that overlay in OBS and show your room air data on Twitch.

The app does two things at the same time. It listens for Bluetooth Low Energy advertisements from your Qingping sensor, and it also runs a small local web server on your computer. When the app receives a valid Qingping BLE packet, it tries to read values like temperature, humidity, battery, pressure, PM2.5, PM10, and CO2. It keeps only the newest reading in memory. The local web server then makes that data available in two places: one page for the visual overlay and one page with the raw JSON data.

The project structure is very simple. You should have an `app.py` file, a `requirements.txt` file, and a `templates` folder with `overlay.html` inside it.

To run the project, first open a terminal in the project folder and install the needed packages with `pip install -r requirements.txt`. After that, start the app with `uvicorn app:app --host 127.0.0.1 --port 8000`. When it starts correctly, it will start the BLE scanner and the local web server.

Then open `http://127.0.0.1:8000/overlay` in your browser. If the sensor is detected and sending valid BLE data, you should see live values on the screen. If you want to see the raw latest data, open `http://127.0.0.1:8000/data`. That page returns the newest reading as JSON.

To use it in OBS, add a new source, choose Browser Source, and set the URL to `http://127.0.0.1:8000/overlay`. A good starting size is 450 by 320. Because the overlay background is transparent, it should sit nicely on top of your stream.

If you want the app to read only one specific sensor, you can set `TARGET_MAC` inside `app.py` to your sensor’s Bluetooth address. If `TARGET_MAC` is left as `None`, the app will accept any Qingping device it finds.

If the overlay says it is waiting for data, that usually means the web part is working but no valid Qingping BLE packet has been received yet. In that case, check that Bluetooth is enabled, the sensor is turned on, the sensor is close to your computer, and the sensor is actually broadcasting BLE data that matches this parser.

One important thing to know is that this app does not connect to the sensor and ask for data directly. It only listens for BLE advertisement packets that the sensor is already broadcasting. So it will only work if your Qingping model sends readable data over BLE.