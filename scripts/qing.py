import asyncio
from bleak import BleakScanner

"""
Listens for BLE advertisements, checks whether they contain Qingping service data, 
if found it parses that raw byte payload and then it prints its values (temp, humidity, battery, pressure, PM2.5, PM10, CO2)
"""

# Qingping service-data UUID used in BLE advertisements
QINGPING_SERVICE_UUID = "0000fdcd-0000-1000-8000-00805f9b34fb"

# Optional: put your sensor MAC here to filter faster
TARGET_MAC = None  # example: "AA:BB:CC:DD:EE:FF"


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
            # temperature + humidity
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
    if TARGET_MAC and device.address.upper() != TARGET_MAC.upper():
        return

    service_data = advertisement_data.service_data or {}
    raw = service_data.get(QINGPING_SERVICE_UUID)
    if not raw:
        return

    parsed = parse_qingping_service_data(raw)
    if not parsed:
        return

    print(f"\nDevice: {device.name} [{device.address}]")
    for k, v in parsed.items():
        print(f"  {k}: {v}")


async def main():
    scanner = BleakScanner(detection_callback=detection_callback)
    await scanner.start()
    print("Scanning for Qingping BLE advertisements... Press Ctrl+C to stop.")
    try:
        while True:
            await asyncio.sleep(1)
    finally:
        await scanner.stop()


if __name__ == "__main__":
    asyncio.run(main())