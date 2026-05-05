# NRF
import time
import struct
import math
import json
import board
import busio
import digitalio
import array
import gc
import adafruit_ble

from adafruit_ble.advertising.standard import ProvideServicesAdvertisement
from adafruit_ble.services import Service
from adafruit_ble.uuid import VendorUUID
from adafruit_ble.characteristics import Characteristic
from adafruit_ble.attributes import Attribute
from adafruit_lsm6ds.lsm6ds3trc import LSM6DS3TRC
from adafruit_lsm6ds import Rate
from sx1262 import SX1262

# --- GROUP IDENTITY ---
GROUP_ID = 8 # <--- STUDENTS CHANGE THIS (1 to 30)

# --- CONFIGURATION ---
FREQ_BASE = 900.0
FREQ_STEP = 1.0
MY_FREQ = FREQ_BASE + (GROUP_ID - 1) * FREQ_STEP

RECORD_SIZE = 20
IMU_UPDATE_INTERVAL = 20 # ms
LORA_UPDATE_INTERVAL = 500 # ms

SERVICE_UUID = "13172b58-0640-4150-b42d-22f30b0a0499"
TELEMETRY_UUID = "13172b58-0641-4150-b42d-22f30b0a0499"
CONFIG_UUID = "13172b58-0642-4150-b42d-22f30b0a0499"

# --- PINS ---
lora_sck = board.D8
lora_miso = board.D9
lora_mosi = board.D10
lora_nss  = board.D4 
lora_rst  = board.D2
lora_busy = board.D3
lora_dio1 = board.D1 
rf_sw_pin = board.D5 

# --- LED ---
led = digitalio.DigitalInOut(board.LED_BLUE)
led.direction = digitalio.Direction.OUTPUT
led.value = True # OFF

vibrator = digitalio.DigitalInOut(board.D6)
vibrator.direction = digitalio.Direction.OUTPUT
vibrator.value = False # OFF

imu_present = False
try:
    if hasattr(board, "IMU_PWR"):
        digitalio.DigitalInOut(board.IMU_PWR).switch_to_output(True)
        time.sleep(0.1)
    i2c = busio.I2C(board.IMU_SCL, board.IMU_SDA, frequency=1000000)
    imu = LSM6DS3TRC(i2c)
    imu.accelerometer_data_rate = Rate.RATE_52_HZ
    imu.gyro_data_rate = Rate.RATE_52_HZ
    imu_present = True
    print("IMU: OK")
except: print("IMU: Failed")

def avg(arr):
    return sum(arr) / len(arr) if len(arr) > 0 else 0.0


def normalize_angle(angle):
    return ((angle + 180.0) % 360.0) - 180.0


class ControlState:
    RUNNING = 0
    PAUSED = 1

class IMU_record():
    def __init__(self):
        
        self.ax_arr = []
        self.ay_arr = []
        self.az_arr = []
        
        self.ax = 0.0
        self.ay = 0.0
        self.az = 0.0

        self.gx = 0.0
        self.gy = 0.0
        self.gz = 0.0

        self.gx_arr = []
        self.gy_arr = []
        self.gz_arr = []
        
        self.roll = 0.0
        self.pitch = 0.0

    def update(self):
        ax, ay, az = imu.acceleration
        gx, gy, gz = imu.gyro
        self.ax_arr.append(ax)
        self.ay_arr.append(ay)
        self.az_arr.append(az)

        self.gx_arr.append(gx)
        self.gy_arr.append(gy)
        self.gz_arr.append(gz)

        if len(self.ax_arr) > RECORD_SIZE:
            self.ax_arr.pop(0)
            self.ay_arr.pop(0)
            self.az_arr.pop(0)
            self.gx_arr.pop(0)
            self.gy_arr.pop(0)
            self.gz_arr.pop(0)

        self.ax = avg(self.ax_arr)
        self.ay = avg(self.ay_arr)
        self.az = avg(self.az_arr)
        self.gx = avg(self.gx_arr)
        self.gy = avg(self.gy_arr)
        self.gz = avg(self.gz_arr)
        
        self.roll = math.atan2(self.ay, self.az) * 180 / math.pi
        self.pitch = math.atan2(-self.ax, math.sqrt(self.ay**2 + self.az**2)) * 180 / math.pi

# --- 2. SETUP LORA ---
lora_present = False
try:
    digitalio.DigitalInOut(rf_sw_pin).switch_to_output(False)
    spi = busio.SPI(lora_sck, lora_mosi, lora_miso)
    lora = SX1262(spi, lora_sck, lora_mosi, lora_miso, lora_nss, lora_dio1, lora_rst, lora_busy)
    lora.begin(freq=MY_FREQ, bw=125.0, sf=7, cr=5, useRegulatorLDO=True, tcxoVoltage=1.6)
    print(f"LoRa: OK ({MY_FREQ} MHz)")
    lora_present = True
except: print("LoRa: Failed")

# --- HELPERS ---
def blink_led(times=1):
    for _ in range(times):
        led.value = False
        time.sleep(0.05)
        led.value = True
        time.sleep(0.05)

if not imu_present:
    print("No IMU detected. Exiting.")
    while True:
        time.sleep(1)


class IMUControlService(Service):
    uuid = VendorUUID(SERVICE_UUID)
    telemetry = Characteristic(
        uuid=VendorUUID(TELEMETRY_UUID),
        properties=Characteristic.READ | Characteristic.NOTIFY,
        read_perm=Attribute.OPEN,
        write_perm=Attribute.NO_ACCESS,
        max_length=8,
        fixed_length=True,
    )
    config = Characteristic(
        uuid=VendorUUID(CONFIG_UUID),
        properties=Characteristic.READ | Characteristic.WRITE | Characteristic.WRITE_NO_RESPONSE,
        read_perm=Attribute.OPEN,
        write_perm=Attribute.OPEN,
        max_length=180,
    )


ble = adafruit_ble.BLERadio()
imu_service = IMUControlService()
imu_service.telemetry = struct.pack("<ff", 0, 0)
imu_service.config = b'{"active":true}'
advertisement = ProvideServicesAdvertisement(imu_service)
ble.start_advertising(advertisement)
print("BLE: Advertising IMU service")

## main
lora_interval = LORA_UPDATE_INTERVAL // IMU_UPDATE_INTERVAL
sleep_time = IMU_UPDATE_INTERVAL / 1000.0
imu_record = IMU_record()
print("Preparing IMU data...")
for i in range(RECORD_SIZE):
    imu_record.update()

neutral_roll = imu_record.roll
neutral_pitch = imu_record.pitch
control_state = ControlState.PAUSED

print("Starting main loop...")
blink_led(times=5)
counter = 0
last_config = bytes(imu_service.config)
while True:
    imu_record.update()
    counter += 1

    # Keep advertising whenever no central is connected.
    if not ble.connected and not ble.advertising:
        ble.start_advertising(advertisement)

    current_config = bytes(imu_service.config)
    if current_config != last_config:
        last_config = current_config
        try:
            raw = current_config.decode("utf-8").replace("\x00", "").strip()
            cfg = json.loads(raw) if raw else {}
            requested_running = bool(cfg.get("active", True))

            if requested_running:
                if control_state == ControlState.PAUSED:
                    neutral_roll = imu_record.roll
                    neutral_pitch = imu_record.pitch
                    print("Control: RUNNING (neutral recaptured)")
                control_state = ControlState.RUNNING
            else:
                if control_state != ControlState.PAUSED:
                    print("Control: PAUSED")
                control_state = ControlState.PAUSED
        except Exception as error:
            print("Config parse failed:", error)

    if control_state == ControlState.PAUSED:
        output_roll = 0.0
        output_pitch = 0.0
    else:
        output_roll = normalize_angle(imu_record.roll - neutral_roll)
        output_pitch = normalize_angle(imu_record.pitch - neutral_pitch)

    # Browser sees the same values that LoRa sends.
    imu_service.telemetry = struct.pack(
        "<ff",
        output_roll,
        output_pitch,
    )

    if lora_present and counter >= lora_interval:
        counter = 0
        data = f"{output_roll:.2f},{output_pitch:.2f}"
        lora.send(bytes(data, "utf-8"))
        print(f"Roll={output_roll:.2f}, Pitch={output_pitch:.2f}")
        
    time.sleep(sleep_time)