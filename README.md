⚙️ Embedded Motor Health Monitoring & Intelligent Protection System

🚀 Smart Monitoring | Real-Time Analysis | Automatic Fault Protection

An Arduino-based embedded system designed to monitor the health and operating conditions of a DC motor in real time. By integrating multiple sensors with intelligent protection logic, the system detects abnormal operating conditions and automatically stops the motor when predefined safety limits are exceeded.

Sensor readings are displayed on a **16×2 LCD** and a **Python-based dashboard**, providing real-time monitoring, data visualisation, and motor status updates.


🌟 Key Features

- **Motor Temperature Monitoring:** Tracks motor temperature using an NTC thermistor.
- **Vibration Monitoring:** Uses the MPU6050 accelerometer to detect changes in motor vibration.
- **Environmental Monitoring:** Measures ambient temperature and humidity using the DHT11 sensor.
- **Proximity Detection:** Uses an ultrasonic sensor to monitor nearby objects.
- **Intelligent Motor Protection:** Automatically stops the motor when critical safety thresholds are crossed.
- **LCD Status Display:** Displays motor status, sensor readings, and fault alerts.
- **Live Python Dashboard:** Visualises sensor readings through real-time graphs and status indicators.

🔧 Hardware Components

| Component | Purpose |
|---|---|
| Arduino Uno | Main controller |
| DRV8833 Motor Driver | DC motor control |
| 3V DC Motor | Motor under monitoring |
| MPU6050 | Acceleration and vibration monitoring |
| NTC Thermistor | Motor temperature monitoring |
| DHT11 | Ambient temperature and humidity |
| HC-SR04 | Distance measurement |
| 16×2 LCD | Local status display |
| 74HC595 Shift Register | LCD interface expansion |
| 6V Battery Supply | Motor power source |

🛡️ Safety Thresholds

The system uses predefined warning and shutdown limits to identify abnormal operating conditions.

| Parameter | Warning Level | Motor Shutdown |
|---|---:|---:|
| Motor Temperature | 35°C | ≥ 40°C |
| Vibration | 0.15 g | ≥ 0.30 g |
| Ambient Temperature | 35°C | ≥ 40°C |
| Humidity | 70% | ≥ 85% |
| Distance | Below 15 cm | Below 10 cm |

**Additional Protection:**
- A failed NTC thermistor reading triggers a motor stop.
- A failed MPU6050 reading triggers a motor stop.
- DHT11 and ultrasonic sensor reading failures do not independently trigger shutdown.

*Note: These are demonstration thresholds and should be validated against the actual motor and sensor calibration before practical safety-critical use.*

⚙️ How It Works

1. The Arduino continuously collects readings from all connected sensors.
2. The NTC thermistor monitors motor temperature, while the MPU6050 measures acceleration changes used as a vibration indicator.
3. The DHT11 measures surrounding air temperature and humidity.
4. The ultrasonic sensor calculates the distance to nearby objects.
5. The controller compares sensor readings against predefined safety thresholds.
6. If a critical limit is crossed, the motor is stopped and the fault reason is displayed on the LCD.
7. Sensor data is transmitted to the Python dashboard for real-time visualisation.
8. The LCD automatically cycles through different information screens, displaying motor status, temperature, vibration, humidity, and distance.
9. The motor can restart after a distance-related stop when the detected distance returns to the permitted range. Other safety stops remain latched until the fault is cleared and the system is reset or restarted.

 🎥 Project Demonstrations

**Demo 1:**  
https://youtu.be/vM2sFxTtBqA

**Demo 2:**  
https://youtu.be/uIGX-bdmxnA

💻 Software & Technologies

| Technology | Application |
|---|---|
| Arduino C/C++ | Embedded programming and motor control |
| Arduino IDE | Code development and uploading |
| Python | Dashboard development |
| Tkinter | Graphical user interface |
| Matplotlib | Real-time graph visualisation |
| Serial Communication | Arduino–Python communication |

🎯 Key Takeaways & Project Outcomes

- Successfully integrated multiple sensors into a single embedded monitoring system.
- Implemented real-time monitoring of motor and environmental parameters.
- Developed threshold-based fault detection and automatic motor shutdown functionality.
- Integrated an LCD for local status updates and fault notifications.
- Developed a Python dashboard for live sensor data visualisation.
- Established serial communication between the Arduino and Python dashboard.
- Gained practical experience in embedded programming, sensor interfacing, motor control, hardware integration, and software development.

👩‍💻 Developer

**Sarah Alex Kurien**

*Electronics & Communication Engineering | Embedded Systems Enthusiast*

---

*Designed and developed as an embedded systems project to explore intelligent motor monitoring, sensor integration, and automated protection mechanisms.*
