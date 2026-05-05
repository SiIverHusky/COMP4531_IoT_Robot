#define TRIG_PIN 26
#define ECHO_PIN 27

#define RXD2 16
#define TXD2 17

#define pin_pwm1 25
#define pin_in1 33
#define pin_in2 32
#define pin_pwm2 5
#define pin_in3 18
#define pin_in4 19

#define THRESHOLD_DISTANCE_CM 30.0
#define THREADHOLD_IMU 30
#define THREADHOLD_UPDATE_MS 800

float roll = 0.0, pitch = 0.0;
float speed_move = 0.0, speed_rotate = 0.0;
const float alpha = 0.2; // Smoothing factor for speed changes
unsigned long lastIMUTime = 0;

float getDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);

  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH);
  return duration * 0.0343 / 2; // Convert to cm
}

float get_new_speed(float current_speed, float target_speed) {
  return alpha * current_speed + (1 - alpha) * target_speed;
}

void rotate_left(float new_speed) {
  digitalWrite(pin_in1, HIGH);
  digitalWrite(pin_in2, LOW);
  digitalWrite(pin_in3, HIGH);
  digitalWrite(pin_in4, LOW);
  speed_move = get_new_speed(speed_move, new_speed);;
  speed_rotate = 0;
  analogWrite(pin_pwm1, speed_move);
  analogWrite(pin_pwm2, speed_move);
}

void rotate_right(float new_speed) {
  digitalWrite(pin_in1, LOW);
  digitalWrite(pin_in2, HIGH);
  digitalWrite(pin_in3, LOW);
  digitalWrite(pin_in4, HIGH);
  speed_move = get_new_speed(speed_move, new_speed);
  speed_rotate = 0;
  analogWrite(pin_pwm1, speed_move);
  analogWrite(pin_pwm2, speed_move);
}

void forward(float new_speed) {
  digitalWrite(pin_in1, LOW);
  digitalWrite(pin_in2, HIGH);
  digitalWrite(pin_in3, HIGH);
  digitalWrite(pin_in4, LOW);
  speed_move = 0;
  speed_rotate = get_new_speed(speed_rotate, new_speed);
  analogWrite(pin_pwm1, speed_rotate);
  analogWrite(pin_pwm2, speed_rotate);
}

void backward(float new_speed) {
  digitalWrite(pin_in1, HIGH);
  digitalWrite(pin_in2, LOW);
  digitalWrite(pin_in3, LOW);
  digitalWrite(pin_in4, HIGH);
  speed_move = 0;
  speed_rotate = get_new_speed(speed_rotate, new_speed);
  analogWrite(pin_pwm1, speed_rotate);
  analogWrite(pin_pwm2, speed_rotate);
}

void stop() {
  digitalWrite(pin_in1, LOW);
  digitalWrite(pin_in2, LOW);
  digitalWrite(pin_in3, LOW);
  digitalWrite(pin_in4, LOW);
  speed_move = 0;
  speed_rotate = 0;
  analogWrite(pin_pwm1, 0);
  analogWrite(pin_pwm2, 0);
}

void setup() {
  Serial.begin(115200);
  
  pinMode(TRIG_PIN, OUTPUT); 
  pinMode(ECHO_PIN, INPUT);

  pinMode(pin_in1, OUTPUT);
  pinMode(pin_in2, OUTPUT);
  pinMode(pin_in3, OUTPUT);
  pinMode(pin_in4, OUTPUT);
  pinMode(pin_pwm1, OUTPUT);
  pinMode(pin_pwm2, OUTPUT);

  ledcAttach(pin_pwm1, 500, 10);
  ledcAttach(pin_pwm2, 500, 10);

  Serial1.begin(115200, SERIAL_8N1, RXD2, TXD2);
  lastIMUTime = millis();
}

void loop() {
  
  // ultrasonic distance measurement
  float distanceCm = getDistance();
  if (distanceCm == 0) {
    Serial.println("No pulse received - out of range.");
  } else {
    Serial.print("Distance: ");
    Serial.print(distanceCm);
    Serial.println(" cm");
  }

  // get imu data
  if (Serial1.available()) {
    lastIMUTime = millis();
    String data = Serial1.readStringUntil('\n');
    data.trim(); // Remove whitespace
    
    int commaIndex = data.indexOf(',');
    if (commaIndex != -1) {
      roll = data.substring(0, commaIndex).toFloat();
      pitch = data.substring(commaIndex + 1).toFloat();
      
      Serial.print("Roll: "); Serial.print(roll);
      Serial.print(" | Pitch: "); Serial.println(pitch);
    }
  }
  if (millis() - lastIMUTime > THREADHOLD_UPDATE_MS) {
    Serial.println("Warning: No IMU data received for " + String(THREADHOLD_UPDATE_MS / 1000) + " seconds!");
    stop();
    delay(100);
    return;
  }

  if (roll > THREADHOLD_IMU) {
    // left
    rotate_left(1024);
  } else if (roll < -THREADHOLD_IMU) {
    // right
    rotate_right(1024);
  } else if (pitch > THREADHOLD_IMU) {
    // backward
    backward(1024);
  } else if (pitch < -THREADHOLD_IMU) {
    // forward
    if (distanceCm < THRESHOLD_DISTANCE_CM) {
      Serial.println("Object detected within threshold!");
      stop();
      delay(1000);
      return;
    }
    forward(1024);
  } else {
    // stop
    stop();
  }

  delay(200); // Wait between readings
}