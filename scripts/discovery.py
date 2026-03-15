import asyncio
from bleak import BleakScanner

"""
Simpler sniffer
Runs for 10sec and prints out all BT devices nearby and theirs MAC address
"""

async def main():
    print("Scanning for nearby BLE devices for 10 seconds...\n")
    devices = await BleakScanner.discover(timeout=10.0)

    for d in devices:
        print(f"Name: {d.name} | Address: {d.address}")

asyncio.run(main())