import asyncio
from datetime import datetime, timezone
from typing import Any

from bleak import BleakScanner
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates

QINGPING_SERVICE_UUID = "0000fdcd-0000-1000-8000-00805f9b34fb"

# Put your sensor MAC here if you want to filter only one device
TARGET_MAC = None
# Example:
# TARGET_MAC = "0A:FC:D8:BE:68:AB"

HOST = "127.0.0.1"
PORT = 8000

app = FastAPI(title="Qingping Twitch Overlay")
templates = Jinja2Templates(directory="templates")

latest_reading: dict[str, Any] | None = None
scanner: BleakScanner | None = None


def parse_qingping_service_data(raw: bytes) -> dict[str, Any]:
    result: dict[str, Any] = {}

    data = b"\x00\x00\x00\x00" + raw

    if len(data) < 12:
        return result

    result["device_id"] = data[5]

    i = 14
    while i < len(data):
        if i - 2 < 0:
            break

        xdata_id = data[i - 2]
        xdata_size = data[i - 1]

        if i + xdata_size > len(data):
            break

        xdata = data[i:i + xdata_size]

        if xdata_id == 0x01 and xdata_size == 4:
            temp_raw = int.from_bytes(xdata[0:2], "little", signed=True)
            hum_raw = int.from_bytes(xdata[2:4], "little", signed=False)
            result["temperature_c"] = temp_raw / 10
            result["humidity_pct"] = hum_raw / 10

        elif xdata_id == 0x02 and xdata_size == 1:
            result["battery_pct"] = xdata[0]

        elif xdata_id == 0x07 and xdata_size == 2:
            pressure_raw = int.from_bytes(xdata, "little", signed=False)
            result["pressure_mbar"] = pressure_raw / 10

        elif xdata_id == 0x12 and xdata_size == 4:
            pm25 = int.from_bytes(xdata[0:2], "little", signed=False)
            pm10 = int.from_bytes(xdata[2:4], "little", signed=False)
            result["pm2_5_ug_m3"] = pm25
            result["pm10_ug_m3"] = pm10

        elif xdata_id == 0x13 and xdata_size == 2:
            co2 = int.from_bytes(xdata, "little", signed=False)
            result["co2_ppm"] = co2

        i += xdata_size + 2

    return result


def detection_callback(device, advertisement_data):
    global latest_reading

    if TARGET_MAC and device.address.upper() != TARGET_MAC.upper():
        return

    service_data = advertisement_data.service_data or {}
    raw = service_data.get(QINGPING_SERVICE_UUID)
    if not raw:
        return

    parsed = parse_qingping_service_data(raw)
    if not parsed:
        return

    device_name = device.name or advertisement_data.local_name or "Unknown"

    latest_reading = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "device_name": device_name,
        "device_address": device.address,
        "rssi": advertisement_data.rssi,
        "values": parsed,
    }

    # print(f"\nUpdated reading from {device_name} [{device.address}]")
    # for key, value in parsed.items():
    #     print(f"  {key}: {value}")


def build_overlay_payload() -> dict[str, Any]:
    if latest_reading is None:
        return {
            "ok": False,
            "message": "No Qingping BLE data received yet.",
            "device_name": None,
            "device_address": None,
            "rssi": None,
            "updated_at": None,
            "temperature_c": None,
            "humidity_pct": None,
            "pressure_mbar": None,
            "pm2_5_ug_m3": None,
            "pm10_ug_m3": None,
            "co2_ppm": None,
        }

    values = latest_reading.get("values", {})

    return {
        "ok": True,
        "message": "Live data available.",
        "device_name": latest_reading.get("device_name"),
        "device_address": latest_reading.get("device_address"),
        "rssi": latest_reading.get("rssi"),
        "updated_at": latest_reading.get("timestamp_utc"),
        "temperature_c": values.get("temperature_c"),
        "humidity_pct": values.get("humidity_pct"),
        "pressure_mbar": values.get("pressure_mbar"),
        "pm2_5_ug_m3": values.get("pm2_5_ug_m3"),
        "pm10_ug_m3": values.get("pm10_ug_m3"),
        "co2_ppm": values.get("co2_ppm"),
    }


@app.on_event("startup")
async def startup_event():
    global scanner
    scanner = BleakScanner(detection_callback=detection_callback)
    await scanner.start()
    print("BLE scanner started.")


@app.on_event("shutdown")
async def shutdown_event():
    global scanner
    if scanner is not None:
        await scanner.stop()
        print("BLE scanner stopped.")


@app.get("/data")
async def get_data():
    return JSONResponse(build_overlay_payload())


@app.get("/overlay")
async def overlay(request: Request):
    return templates.TemplateResponse("overlay.html", {"request": request})


@app.get("/")
async def root():
    return {
        "message": "Qingping overlay server is running.",
        "overlay_url": f"http://{HOST}:{PORT}/overlay",
        "data_url": f"http://{HOST}:{PORT}/data",
    }