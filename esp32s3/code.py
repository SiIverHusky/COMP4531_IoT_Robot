# ESP32-S3
import busio
import digitalio
import microcontroller
import board
import time
import sys
import supervisor
import _bleio
from adafruit_ble import BLERadio
from adafruit_ble.advertising.standard import Advertisement
from sx1262 import SX1262

# --- 1. GROUP IDENTITY (STUDENT EDITABLE) ---
GROUP_ID = 8  # <--- STUDENTS CHANGE THIS (1 to 30)

# --- 2. CONFIGURATION ---
FREQ_BASE = 900.0
FREQ_STEP = 1.0
MY_FREQ = FREQ_BASE + (GROUP_ID - 1) * FREQ_STEP
BW = 125.0          
SF = 7              
CR = 5              

# --- 3. PINS ---
sck_pin   = board.D8
miso_pin  = board.D9
mosi_pin  = board.D10
rst_pin   = board.D1
nss_pin   = microcontroller.pin.GPIO41
busy_pin  = microcontroller.pin.GPIO40
dio1_pin  = microcontroller.pin.GPIO39
rf_sw_pin = microcontroller.pin.GPIO38

# --- 2. SETUP LORA ---
lora_present = False
try:
    rf_switch = digitalio.DigitalInOut(rf_sw_pin)
    rf_switch.direction = digitalio.Direction.OUTPUT
    rf_switch.value = False  # Default to RX Mode!

    spi = busio.SPI(sck_pin, mosi_pin, miso_pin)

    lora = SX1262(
        spi, sck_pin, mosi_pin, miso_pin,
        nss_pin, dio1_pin, rst_pin, busy_pin
    )

    lora.begin(freq=MY_FREQ, bw=BW, sf=SF, cr=CR, useRegulatorLDO=True, tcxoVoltage=1.8, power=22)
    lora_present = True
    print(f"LoRa: OK ({MY_FREQ} MHz)")
except: print("LoRa: Failed")

def lora_send(text):
    rf_switch.value = True   # 1. Flip antenna to TX
    lora.send(text.encode('utf-8'))
    rf_switch.value = False  # 2. Flip antenna back to RX

if not lora_present:
    print("No LoRa module detected. Exiting.")
    while True:
        time.sleep(1)

## main
uart = busio.UART(board.D6, board.D7, baudrate=115200)
print("Starting main loop...")
while True:
    msg, err = lora.recv()
    if len(msg) > 0:
        data = msg.decode('utf-8')
        uart.write(bytes(data + "\n", "utf-8"))
        print(f"Sent to UART: {data}")
    time.sleep(0.01)