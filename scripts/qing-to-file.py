import asyncio
import json
from datetime import datetime, timezone
from bleak import BleakScanner


"""
Saves fetched data into a JSON file every 10 seconds
Old data gets replaced by a new snapshot
"""

# Qingping service-data UUID used in BLE advertisements
QINGPING_SERVICE_UUID = "0000fdcd-0000-1000-8000-00805f9b34fb"

# Optional: put your sensor MAC here to filter faster
TARGET_MAC = None  # example: "AA:BB:CC:DD:EE:FF"

# Output JSON file
OUTPUT_FILE = "qingping_latest.json"

# How often to save latest data
SAVE_INTERVAL_SECONDS = 10

# Shared variable storing latest parsed reading
latest_reading = None


def parse_qingping_service_data(raw: bytes) -> dict:
    """
    Parse Qingping BLE service data for CGDN1-like packets.
    Returns a dict with whatever fields are present.
    """
    result = {}

    # The parser logic used by the open-source Qingping BLE parser pads 4 bytes
    data = b"\x00\x00\x00\x00" + raw

    if len(data) < 12:
        return result

    # Device id is at byte 5 after padding
    device_id = data[5]
    result["device_id"] = device_id

    # XData starts at offset 14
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

    latest_reading = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "device_name": device.name,
        "device_address": device.address,
        "rssi": advertisement_data.rssi,
        "values": parsed,
    }

    print(f"\nUpdated reading from {device.name} [{device.address}]")
    for k, v in parsed.items():
        print(f"  {k}: {v}")


def save_latest_reading():
    if latest_reading is None:
        return

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(latest_reading, f, indent=2)

    print(f"Saved latest reading to {OUTPUT_FILE}")


async def writer_loop():
    while True:
        save_latest_reading()
        await asyncio.sleep(SAVE_INTERVAL_SECONDS)


async def main():
    scanner = BleakScanner(detection_callback=detection_callback)
    await scanner.start()
    print("Scanning for Qingping BLE advertisements... Press Ctrl+C to stop.")
    print(f"Latest reading will be saved to {OUTPUT_FILE} every {SAVE_INTERVAL_SECONDS} seconds.")

    writer_task = asyncio.create_task(writer_loop())

    try:
        while True:
            await asyncio.sleep(1)
    finally:
        writer_task.cancel()
        await scanner.stop()


if __name__ == "__main__":
    asyncio.run(main())