# COMP4531: Robot controlled via IMU Wand

An IMU-driven control stack built around three parts:

- `nrf/code.py` reads roll and pitch from an LSM6DS3TRC IMU, exposes them over BLE, and forwards the same telemetry over LoRa.
- `imu_viewer.html` is a browser-based control panel that connects to the NRF board, shows live IMU values, and lets you pause/resume control or recenter the neutral pose.
- `esp32s3/code.py` receives the LoRa telemetry and republishes the roll/pitch data over UART.
- `esp32/esp32.ino` reads the UART stream and drives the motor/ultrasonic robot logic.

## Data Flow

1. The NRF board samples the IMU and computes roll/pitch.
2. The browser connects to the NRF over BLE and receives the same telemetry.
3. The NRF also sends compact `roll,pitch` packets over LoRa.
4. The ESP32-S3 receives LoRa packets and forwards them over UART.
5. The ESP32 sketch consumes the UART data and uses it for motion decisions.

## Project Layout

- `imu_viewer.html` - Web Bluetooth viewer and control UI
- `nrf/code.py` - CircuitPython firmware for the NRF board
- `esp32s3/code.py` - CircuitPython firmware for the ESP32-S3 LoRa relay
- `esp32/esp32.ino` - Arduino sketch for the motor controller

## Requirements

- A browser with Web Bluetooth support, such as Chrome or Edge
- A local secure context to open `imu_viewer.html` from, such as `localhost`
- NRF board running CircuitPython with the required Adafruit libraries
- ESP32-S3 running CircuitPython with the required LoRa libraries
- ESP32 running the Arduino sketch

## BLE Interface

The browser connects to this BLE service on the NRF board:

- Service UUID: `13172b58-0640-4150-b42d-22f30b0a0499`
- Telemetry characteristic: `13172b58-0641-4150-b42d-22f30b0a0499`
- Config characteristic: `13172b58-0642-4150-b42d-22f30b0a0499`

Telemetry packets can be read in two formats:

- binary `float32` roll/pitch packets
- CSV text packets in the form `roll,pitch`

The browser UI writes JSON config messages such as `{"active":true}` to pause or resume control.

## Setup

### 1. Flash the NRF firmware

Copy `nrf/code.py` to the NRF board and make sure the required libraries are installed:

- `adafruit_ble`
- `adafruit_lsm6ds`
- `sx1262`

Adjust `GROUP_ID` if your hardware uses a different LoRa channel assignment.

### 2. Flash the ESP32-S3 firmware

Copy `esp32s3/code.py` to the ESP32-S3 and install the matching CircuitPython dependencies for BLE and LoRa.

Keep the `GROUP_ID` value aligned with the NRF board so both sides use the same LoRa frequency.

### 3. Flash the ESP32 sketch

Open `esp32/esp32.ino` in the Arduino IDE or PlatformIO and upload it to the ESP32 board.

The sketch expects IMU data on `Serial1` at `115200` baud.

### 4. Open the HTML file in a Web Bluetooth capable Browser

You may need to enable the API in the flags of your browser, as Web Bluetooth is still in experimentation. For Chrome, that would be in `chrome://flags`.

Alternatively, you can also host the file. This needs to be done according to Web Bluetooth security standards, where local host and HTTPS are considered secure sources.

## Using the Viewer

- Click `Connect NRF` to connect to the NRF board.
- Use `Calibrate (neutral)` to recapture the current pose as the neutral reference.
- Press the spacebar to toggle between running and paused control.
- `Disconnect` closes the BLE connection.

When control is running, the viewer converts roll/pitch offsets into joystick-style values and displays the current packet format and telemetry values.

## Behavior Notes

- When paused, the NRF sends zeroed output and the browser joystick recenters.
- When control resumes, the neutral orientation is recaptured automatically in the browser flow.
- If LoRa is unavailable, the NRF still advertises BLE telemetry to the browser.
- The ESP32 sketch stops the motors if IMU data stops arriving for too long.

## Troubleshooting

- If `Connect NRF` fails, make sure the page is served from `localhost` or another secure origin.
- If telemetry is not updating, confirm the NRF board is advertising the custom BLE service.
- If the LoRa link is silent, verify that both CircuitPython boards use the same `GROUP_ID` and frequency.
- If the robot stops immediately, check that `Serial1` wiring and baud rate match the ESP32 sketch.
