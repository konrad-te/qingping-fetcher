import asyncio
from bleak import BleakScanner

"""
Bluetooth Low Energy sniffer
It just listens for BLE advertisements that nearby devices broadcast.

"""

def callback(device, advertisement_data):
    print("\n----------------------------")
    print(f"Name: {device.name}")
    print(f"Address: {device.address}")
    print(f"RSSI: {advertisement_data.rssi}")
    print(f"Local name: {advertisement_data.local_name}")
    print(f"Service UUIDs: {advertisement_data.service_uuids}")
    print(f"Service Data: {advertisement_data.service_data}")
    print(f"Manufacturer Data: {advertisement_data.manufacturer_data}")

async def main():
    scanner = BleakScanner(detection_callback=callback)
    await scanner.start()
    print("Listening for BLE advertisements... Press Ctrl+C to stop.")
    try:
        while True:
            await asyncio.sleep(1)
    finally:
        await scanner.stop()

asyncio.run(main())