#include <Wire.h>
#include <DHT.h>
#include <math.h>

// ============ PIN CONFIGURATION ============
#define DHTPIN 2
#define DHTTYPE DHT11
DHT dht(DHTPIN, DHTTYPE);

#define TRIG_PIN 3
#define ECHO_PIN 4

// DRV8833 wiring
#define MOTOR_IN1 5
#define MOTOR_IN2 6
#define MOTOR_SLEEP 7   // EEP / SLP pin

#define LCD_DATA 10
#define LCD_CLOCK 11
#define LCD_LATCH 12

#define NTC_PIN A0
#define MPU_ADDRESS 0x68

// ============ SETTINGS ============
// 6V battery, 3V motor
const int DEFAULT_SPEED = 125;   // about 3V average from 6V
const int MAX_SPEED = 125;       // limit for the 3V motor
const int KICK_SPEED = 180;      // short starting push
const int KICK_TIME = 150;       // milliseconds
const bool AUTO_START = true;    // false = wait for START from dashboard

const float MOTOR_TEMP_WARN = 35.0, MOTOR_TEMP_STOP = 40.0;
const float VIB_WARN = 0.15,        VIB_STOP = 0.30;
const float AMBIENT_WARN = 35.0,    AMBIENT_STOP = 40.0;
const float HUMIDITY_WARN = 70.0,   HUMIDITY_STOP = 85.0;
const float DISTANCE_WARN = 15.0,   DISTANCE_STOP = 10.0;

const float DISTANCE_CLEAR = 12.0;            // must be this far to restart
const unsigned long RESTART_DELAY = 2000;     // and stay clear for 2 seconds

// ============ VARIABLES ============
bool proximityHold = false;
bool resumeWhenClear = false;
unsigned long clearSince = 0;
int motorSpeed = DEFAULT_SPEED;
bool motorEnabled = false;
bool reverseDirection = false;
bool safetyTrip = false;
bool startPending = AUTO_START;

const char *stopReason = "NONE";
const char *lastTrip = "NONE";

float motorTemp = -999.0;
float ambientTemp = NAN;
float humidity = NAN;
float distanceCm = -1.0;
float vibration = -1.0;
bool mpuOK = false;

byte lcdState = 0;
byte lcdPage = 0;
unsigned long lastLCD = 0;
const unsigned long LCD_INTERVAL = 2500;

// ============ LCD DRIVER (74HC595) ============
void shiftWrite(byte value) {
  digitalWrite(LCD_LATCH, LOW);
  shiftOut(LCD_DATA, LCD_CLOCK, MSBFIRST, value);
  digitalWrite(LCD_LATCH, HIGH);
}

void lcdWrite4(byte value) {
  lcdState = (lcdState & 0xC3) | ((value & 0x0F) << 2);
  shiftWrite(lcdState);
  shiftWrite(lcdState | 0x02);   // E high
  delayMicroseconds(2);
  shiftWrite(lcdState);          // E low
  delayMicroseconds(100);
}

void lcdSend(byte value, bool isData) {
  if (isData) lcdState |= 0x01;
  else        lcdState &= 0xFE;
  lcdWrite4(value >> 4);
  lcdWrite4(value & 0x0F);
}

void lcdCommand(byte value) {
  lcdSend(value, false);
  if (value == 0x01 || value == 0x02) delay(3);
}

void lcdInit() {
  delay(100);
  lcdState = 0;
  shiftWrite(0);
  lcdWrite4(0x03); delay(5);
  lcdWrite4(0x03); delay(1);
  lcdWrite4(0x03); delay(1);
  lcdWrite4(0x02); delay(1);
  lcdCommand(0x28);
  lcdCommand(0x08);
  lcdCommand(0x01);
  lcdCommand(0x06);
  lcdCommand(0x0C);
}

// Writes exactly 16 characters, padding with spaces
void lcdPrintLine(byte row, const char *message) {
  lcdCommand(row == 0 ? 0x80 : 0xC0);
  bool ended = false;
  for (byte i = 0; i < 16; i++) {
    if (!ended && message[i] == '\0') ended = true;
    lcdSend(ended ? ' ' : message[i], true);
  }
}

// ============ MOTOR ============
void updateMotor() {
  static bool wasRunning = false;
  static bool wasReverse = false;

  if (!motorEnabled || safetyTrip) {
    analogWrite(MOTOR_IN1, 0);
    analogWrite(MOTOR_IN2, 0);
    wasRunning = false;
    return;
  }

  int drivePin = reverseDirection ? MOTOR_IN2 : MOTOR_IN1;
  int lowPin = reverseDirection ? MOTOR_IN1 : MOTOR_IN2;
  analogWrite(lowPin, 0);

  if ((!wasRunning || wasReverse != reverseDirection) && motorSpeed > 0) {
    analogWrite(drivePin, KICK_SPEED);
    delay(KICK_TIME);
    wasRunning = true;
    wasReverse = reverseDirection;
  }
  analogWrite(drivePin, motorSpeed);
}

void stopMotor() {
  motorEnabled = false;
  updateMotor();
}

// ============ MPU6050 ============
bool writeMPU(byte reg, byte value) {
  Wire.beginTransmission(MPU_ADDRESS);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

bool initMPU() {
  if (!writeMPU(0x6B, 0x00)) return false;
  delay(100);
  return writeMPU(0x1C, 0x00) && writeMPU(0x1B, 0x00) && writeMPU(0x1A, 0x03);
}

float readVibration() {
  Wire.beginTransmission(MPU_ADDRESS);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0 ||
      Wire.requestFrom((uint8_t)MPU_ADDRESS, (uint8_t)6) != 6) {
    mpuOK = false;
    return -1.0;
  }
  mpuOK = true;

  float sum = 0;
  for (byte i = 0; i < 3; i++) {
    byte high = Wire.read();
    byte low = Wire.read();
    float g = (int16_t)((high << 8) | low) / 16384.0;
    sum += g * g;
  }
  return fabs(sqrt(sum) - 1.0);
}

// ============ NTC and DISTANCE ============
// Wiring: 5V -- 10k resistor -- A0 -- NTC -- GND
float readMotorTemperature() {
  int adc = analogRead(NTC_PIN);
  if (adc <= 0 || adc >= 1023) return -999.0;
  float resistance = 10000.0 * adc / (1023.0 - adc);
  float tempK = 1.0 / ((1.0 / 298.15) + (log(resistance / 10000.0) / 3950.0));
  return tempK - 273.15;
}

float readDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);
  unsigned long duration = pulseIn(ECHO_PIN, HIGH, 25000);
  if (duration == 0) return -1.0;
  return duration * 0.0343 / 2.0;
}

// ============ SERIAL COMMANDS ============
void readCommands() {
  if (!Serial.available()) return;
  String command = Serial.readStringUntil('\n');
  command.trim();

  if (command == "START") {
    if (!safetyTrip && mpuOK) {
      motorEnabled = true;
      lastTrip = "NONE";
    }
  } else if (command == "STOP") {
    startPending = false;
    resumeWhenClear = false;
    stopMotor();
  } else if (command == "DIR,FWD") {
    reverseDirection = false;
  } else if (command == "DIR,REV") {
    reverseDirection = true;
  } else if (command.startsWith("SPEED,")) {
    motorSpeed = constrain(command.substring(6).toInt(), 0, MAX_SPEED);
  }
  updateMotor();
}

// ============ SAFETY ============
void checkSafety() {
  stopReason = "NONE";

  if (distanceCm >= 0 && distanceCm < DISTANCE_STOP) {
    if (motorEnabled) resumeWhenClear = true;
    proximityHold = true;
    clearSince = 0;
  } else if (proximityHold) {
    if (distanceCm >= DISTANCE_CLEAR) {
      if (clearSince == 0) clearSince = millis();
      else if (millis() - clearSince >= RESTART_DELAY) proximityHold = false;
    } else {
      clearSince = 0;
    }
  }

  if (motorTemp == -999.0)                     stopReason = "NTC ERROR";
  else if (motorTemp >= MOTOR_TEMP_STOP)       stopReason = "MOTOR TEMP";
  else if (!mpuOK)                             stopReason = "MPU ERROR";
  else if (vibration >= VIB_STOP)              stopReason = "VIBRATION";
  else if (ambientTemp >= AMBIENT_STOP)        stopReason = "AMBIENT TEMP";
  else if (humidity >= HUMIDITY_STOP)          stopReason = "HUMIDITY";
  else if (proximityHold)                      stopReason = "PROXIMITY";

  safetyTrip = strcmp(stopReason, "NONE") != 0;

  if (safetyTrip) {
    if (motorEnabled) lastTrip = stopReason;
    stopMotor();
    // Any other fault cancels the automatic restart
    if (strcmp(stopReason, "PROXIMITY") != 0) resumeWhenClear = false;
  } else if (resumeWhenClear) {
    motorEnabled = true;
    resumeWhenClear = false;
  }
}

// ============ LCD PAGES ============
void updateLCD() {
  char line1[17] = "";
  char line2[17] = "";
  char num[12];

  if (safetyTrip) {
    lcdPrintLine(0, "MOTOR STOPPED");
    lcdPrintLine(1, stopReason);
    return;
  }

  switch (lcdPage) {
    case 0:
      snprintf(line1, 17, "MOTOR: %s", motorEnabled ? "RUNNING" : "STOPPED");
      snprintf(line2, 17, "%s PWM:%03d", reverseDirection ? "REV" : "FWD",
               motorEnabled ? motorSpeed : 0);
      break;

    case 1:
      dtostrf(motorTemp, 4, 1, num);
      snprintf(line1, 17, "Motor: %s C", num);
      if (isnan(ambientTemp)) strcpy(line2, "Ambient: ERROR");
      else {
        dtostrf(ambientTemp, 4, 1, num);
        snprintf(line2, 17, "Ambient:%s C", num);
      }
      break;

    case 2:
      dtostrf(vibration, 5, 3, num);
      snprintf(line1, 17, "Vibration:%s", num);
      if (isnan(humidity)) strcpy(line2, "Humidity: ERROR");
      else {
        dtostrf(humidity, 4, 1, num);
        snprintf(line2, 17, "Humidity:%s%%", num);
      }
      break;

    case 3:
      if (distanceCm < 0) {
        strcpy(line1, "Distance:");
        strcpy(line2, "NO ECHO");
      } else {
        dtostrf(distanceCm, 5, 1, num);
        snprintf(line1, 17, "Distance:%scm", num);
        strcpy(line2, distanceCm < DISTANCE_WARN ? "OBJECT NEAR" : "AREA CLEAR");
      }
      break;

    case 4:
      strcpy(line1, "LAST TRIP:");
      snprintf(line2, 17, "%s", lastTrip);
      break;
  }

  lcdPrintLine(0, line1);
  lcdPrintLine(1, line2);
}

// ============ SETUP ============
void setup() {
  Serial.begin(9600);
  Serial.setTimeout(30);

  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  pinMode(MOTOR_IN1, OUTPUT);
  pinMode(MOTOR_IN2, OUTPUT);
  pinMode(LCD_DATA, OUTPUT);
  pinMode(LCD_CLOCK, OUTPUT);
  pinMode(LCD_LATCH, OUTPUT);

  stopMotor();
  pinMode(MOTOR_SLEEP, OUTPUT);
  digitalWrite(MOTOR_SLEEP, HIGH);   // wake the driver

  Wire.begin();
  dht.begin();
  lcdInit();
  lcdPrintLine(0, "MOTOR HEALTH");
  lcdPrintLine(1, "INITIALIZING");
  delay(2000);                    // DHT11 needs time to start

  if (!initMPU()) {
    lcdPrintLine(0, "MPU I2C ERROR");
    lcdPrintLine(1, "CHECK CONNECTION");
    while (true) delay(100);
  }
  mpuOK = true;
}

// ============ MAIN LOOP ============
void loop() {
  readCommands();

  static unsigned long lastUpdate = 0;
  if (millis() - lastUpdate < 500) return;
  lastUpdate = millis();

  motorTemp = readMotorTemperature();
  ambientTemp = dht.readTemperature();
  humidity = dht.readHumidity();
  distanceCm = readDistance();
  vibration = readVibration();

  checkSafety();

  if (startPending && !safetyTrip) {
    motorEnabled = true;
    startPending = false;
  }
  updateMotor();

  const char *status = "NORMAL";
  if (safetyTrip) status = "STOPPED";
  else if (distanceCm >= 0 && distanceCm < DISTANCE_WARN) status = "NEAR";
  else if (motorTemp >= MOTOR_TEMP_WARN) status = "TEMP_WARN";
  else if (vibration >= VIB_WARN) status = "VIB_WARN";
  else if (ambientTemp >= AMBIENT_WARN) status = "AMBIENT_WARN";
  else if (humidity >= HUMIDITY_WARN) status = "HUMIDITY_WARN";

  if (safetyTrip || millis() - lastLCD >= LCD_INTERVAL) {
    if (millis() - lastLCD >= LCD_INTERVAL) {
      lastLCD = millis();
      lcdPage = (lcdPage + 1) % 5;
    }
    updateLCD();
  }

  // Ten CSV fields - same order as before, for Python
  Serial.print(millis());             Serial.print(",");
  Serial.print(motorTemp, 2);         Serial.print(",");
  Serial.print(ambientTemp, 2);       Serial.print(",");
  Serial.print(humidity, 2);          Serial.print(",");
  Serial.print(distanceCm, 2);        Serial.print(",");
  Serial.print(vibration, 3);         Serial.print(",");
  Serial.print(motorEnabled ? 1 : 0); Serial.print(",");
  Serial.print(motorSpeed);           Serial.print(",");
  Serial.print(reverseDirection ? 1 : 0); Serial.print(",");
  Serial.println(status);
} 