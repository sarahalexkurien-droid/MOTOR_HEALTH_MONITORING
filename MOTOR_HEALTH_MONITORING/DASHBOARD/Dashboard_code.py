import tkinter as tk
from tkinter import ttk, messagebox
import serial
import serial.tools.list_ports
import threading
import time
import csv
import os
import queue
import math
from datetime import datetime
from collections import deque

import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# =============== CONFIGURATION ===============

BAUD_RATE = 9600
MAX_POINTS = 60

arduino = None
running = True
serial_lock = threading.Lock()
data_queue = queue.Queue()

times = deque(maxlen=MAX_POINTS)
motor_temps = deque(maxlen=MAX_POINTS)
ambient_temps = deque(maxlen=MAX_POINTS)
humidities = deque(maxlen=MAX_POINTS)
vibrations = deque(maxlen=MAX_POINTS)
distances = deque(maxlen=MAX_POINTS)

latest = {
    "motor": 0,
    "speed": 125,
    "direction": 0,
    "status": "WAITING"
}

csv_file = None
csv_writer = None
logging_active = False

# Provisional dashboard warning thresholds
TEMP_WARNING = 35.0
VIBRATION_WARNING = 0.15
DISTANCE_WARNING = 10.0

# Stop reasons sent by the Arduino sketch
STOP_REASONS = (
    "NTC ERROR", "MOTOR TEMP", "MPU ERROR", "VIBRATION",
    "AMBIENT TEMP", "HUMIDITY", "PROXIMITY"
)

# =============== MAIN WINDOW ===============

root = tk.Tk()
root.title("Motor Health Monitoring System")
root.geometry("1200x900")
root.minsize(950, 750)
root.configure(bg="#edf2f7")

style = ttk.Style()
style.theme_use("clam")
style.configure("TButton", font=("Arial", 10), padding=6)
style.configure("TLabel", background="#edf2f7",
                font=("Arial", 10))

# =============== HEADER ===============

header = tk.Frame(root, bg="#172554", height=75)
header.pack(fill="x")

tk.Label(
    header,
    text="EMBEDDED MOTOR HEALTH MONITORING",
    bg="#172554",
    fg="white",
    font=("Arial", 19, "bold")
).pack(pady=20)

# =============== CONNECTION ===============

connection = ttk.LabelFrame(root, text="Arduino Connection")
connection.pack(fill="x", padx=15, pady=8)

port_var = tk.StringVar()
connection_status = tk.StringVar(value="Disconnected")

def refresh_ports():
    ports = [
        p.device for p in serial.tools.list_ports.comports()
    ]
    port_box["values"] = ports

    if ports and port_var.get() not in ports:
        port_var.set(ports[0])

port_box = ttk.Combobox(
    connection,
    textvariable=port_var,
    width=15,
    state="readonly"
)
port_box.pack(side="left", padx=10, pady=10)

refresh_ports()

def send_command(command, show_error=True):
    global arduino

    try:
        with serial_lock:
            if arduino and arduino.is_open:
                arduino.write((command + "\n").encode("utf-8"))
                return True

        if show_error:
            messagebox.showwarning(
                "Not connected",
                "Connect Arduino before sending commands."
            )

    except Exception as e:
        if show_error:
            messagebox.showerror("Command error", str(e))

    return False

def connect_arduino():
    global arduino

    if arduino and arduino.is_open:
        return

    if not port_var.get():
        messagebox.showwarning("Port missing", "Select a COM port.")
        return

    try:
        with serial_lock:
            arduino = serial.Serial(
                port_var.get(),
                BAUD_RATE,
                timeout=0.2
            )
            time.sleep(2)
            arduino.reset_input_buffer()

        connection_status.set("Connected")
        connect_button.config(state="disabled")
        port_box.config(state="disabled")

        send_command("STOP")

    except Exception as e:
        messagebox.showerror("Connection error", str(e))

ttk.Button(
    connection,
    text="Refresh Ports",
    command=refresh_ports
).pack(side="left", padx=5)

connect_button = ttk.Button(
    connection,
    text="Connect",
    command=connect_arduino
)
connect_button.pack(side="left", padx=8)

ttk.Label(
    connection,
    textvariable=connection_status
).pack(side="left", padx=10)

# =============== SENSOR CARDS ===============

cards = tk.Frame(root, bg="#edf2f7")
cards.pack(fill="x", padx=15, pady=8)

sensor_vars = {}

sensor_names = [
    "Motor Temperature",
    "Ambient Temperature",
    "Humidity",
    "Vibration",
    "Distance"
]

for i, name in enumerate(sensor_names):
    card = tk.LabelFrame(
        cards,
        text=name,
        bg="white",
        fg="#172554",
        font=("Arial", 10, "bold"),
        padx=10,
        pady=12
    )

    card.grid(row=0, column=i, padx=4, sticky="nsew")
    cards.grid_columnconfigure(i, weight=1)

    sensor_vars[name] = tk.StringVar(value="--")

    tk.Label(
        card,
        textvariable=sensor_vars[name],
        bg="white",
        fg="#2563eb",
        font=("Arial", 15, "bold")
    ).pack()

# =============== MOTOR STATUS ===============

status_frame = ttk.LabelFrame(root, text="Motor Status")
status_frame.pack(fill="x", padx=15, pady=8)

motor_status = tk.StringVar(value="Motor: OFF")
direction_status = tk.StringVar(value="Direction: FWD")
speed_status = tk.StringVar(value="PWM: 125")

ttk.Label(status_frame, textvariable=motor_status).pack(
    side="left", padx=15, pady=10
)
ttk.Label(status_frame, textvariable=direction_status).pack(
    side="left", padx=15
)
ttk.Label(status_frame, textvariable=speed_status).pack(
    side="left", padx=15
)

# =============== MOTOR CONTROL ===============

control_frame = ttk.LabelFrame(root, text="Motor Control Panel")
control_frame.pack(fill="x", padx=15, pady=8)

button_row = tk.Frame(control_frame, bg="#edf2f7")
button_row.pack(pady=8)

def start_motor():
    send_command("START")

def stop_motor():
    send_command("STOP")

def forward_motor():
    send_command("DIR,FWD")

def reverse_motor():
    send_command("DIR,REV")

ttk.Button(
    button_row,
    text="START MOTOR",
    command=start_motor
).pack(side="left", padx=7)

ttk.Button(
    button_row,
    text="STOP MOTOR",
    command=stop_motor
).pack(side="left", padx=7)

ttk.Button(
    button_row,
    text="FORWARD",
    command=forward_motor
).pack(side="left", padx=7)

ttk.Button(
    button_row,
    text="REVERSE",
    command=reverse_motor
).pack(side="left", padx=7)

# =============== PWM SLIDER ===============

speed_frame = tk.Frame(control_frame, bg="#edf2f7")
speed_frame.pack(fill="x", padx=15, pady=8)

tk.Label(
    speed_frame,
    text="Motor PWM:",
    bg="#edf2f7",
    font=("Arial", 10, "bold")
).pack(side="left", padx=5)

pwm_var = tk.IntVar(value=125)

pwm_label = tk.Label(
    speed_frame,
    text="125",
    bg="#edf2f7",
    fg="#2563eb",
    font=("Arial", 11, "bold")
)
pwm_label.pack(side="left", padx=10)

def pwm_changed(value):
    pwm_label.config(text=str(int(float(value))))

def apply_pwm():
    send_command("SPEED," + str(pwm_var.get()))

pwm_slider = tk.Scale(
    speed_frame,
    from_=0,
    to=255,
    orient="horizontal",
    variable=pwm_var,
    command=pwm_changed,
    length=400,
    bg="#edf2f7",
    highlightthickness=0
)
pwm_slider.pack(side="left", padx=10)

ttk.Button(
    speed_frame,
    text="Apply Speed",
    command=apply_pwm
).pack(side="left", padx=10)

# =============== DATA LOGGING ===============

logging_frame = ttk.LabelFrame(root, text="Optional Data Logging")
logging_frame.pack(fill="x", padx=15, pady=8)

logging_status = tk.StringVar(value="Logging: OFF")

def start_logging():
    global csv_file, csv_writer, logging_active

    if logging_active:
        return

    try:
        os.makedirs("Motor_Data_Logs", exist_ok=True)

        filename = datetime.now().strftime(
            "Motor_Data_Logs/motor_log_%Y%m%d_%H%M%S.csv"
        )

        csv_file = open(filename, "w", newline="", encoding="utf-8")
        csv_writer = csv.writer(csv_file)

        csv_writer.writerow([
            "Timestamp", "Arduino Time (ms)",
            "Motor Temperature", "Ambient Temperature",
            "Humidity", "Distance", "Vibration",
            "Motor", "PWM", "Direction", "Status"
        ])

        csv_file.flush()
        logging_active = True

        logging_status.set("Logging: ON")
        start_log_button.config(state="disabled")
        stop_log_button.config(state="normal")

    except Exception as e:
        messagebox.showerror("Logging error", str(e))

def stop_logging():
    global csv_file, csv_writer, logging_active

    if csv_file:
        csv_file.close()

    csv_file = None
    csv_writer = None
    logging_active = False

    logging_status.set("Logging: OFF")

    if "start_log_button" in globals():
        start_log_button.config(state="normal")
        stop_log_button.config(state="disabled")

start_log_button = ttk.Button(
    logging_frame,
    text="START RECORDING",
    command=start_logging
)
start_log_button.pack(side="left", padx=10, pady=8)

stop_log_button = ttk.Button(
    logging_frame,
    text="STOP RECORDING",
    command=stop_logging,
    state="disabled"
)
stop_log_button.pack(side="left", padx=8)

ttk.Label(
    logging_frame,
    textvariable=logging_status
).pack(side="left", padx=10)

# =============== ALERTS ===============

alert_frame = ttk.LabelFrame(root, text="System Alerts")
alert_frame.pack(fill="x", padx=15, pady=8)

alert_text = tk.StringVar(value="Waiting for sensor data")

alert_label = tk.Label(
    alert_frame,
    textvariable=alert_text,
    bg="#edf2f7",
    fg="#166534",
    font=("Arial", 11, "bold")
)
alert_label.pack(pady=8)

def evaluate_alert(values):
    if values["status"] in STOP_REASONS:
        return "CRITICAL: MOTOR STOPPED - " + values["status"]

    if values["motor_temp"] >= TEMP_WARNING:
        return "WARNING: HIGH MOTOR TEMPERATURE"

    if values["vibration"] >= VIBRATION_WARNING:
        return "WARNING: HIGH VIBRATION INDICATOR"

    if 0 <= values["distance"] < DISTANCE_WARNING:
        return "WARNING: OBJECT DETECTED NEARBY"

    if values["status"] != "NORMAL":
        return "SYSTEM STATUS: " + values["status"]

    return "SYSTEM STATUS: NORMAL"

# =============== GRAPHS ===============

figure, axes = plt.subplots(2, 2, figsize=(10, 5))
ax1, ax2, ax3, ax4 = axes.flatten()

canvas = FigureCanvasTkAgg(figure, master=root)
canvas.get_tk_widget().pack(
    fill="both", expand=True, padx=15, pady=8
)

# =============== SERIAL READER ===============

def serial_reader():
    while running:
        try:
            line = None

            with serial_lock:
                if arduino and arduino.is_open and arduino.in_waiting:
                    line = arduino.readline().decode(
                        "utf-8", errors="ignore"
                    ).strip()

            if not line:
                time.sleep(0.02)
                continue

            parts = line.split(",")

            if len(parts) != 10:
                continue

            values = {
                "time": int(parts[0]),
                "motor_temp": float(parts[1]),
                "ambient_temp": float(parts[2]),
                "humidity": float(parts[3]),
                "distance": float(parts[4]),
                "vibration": float(parts[5]),
                "motor": int(parts[6]),
                "speed": int(parts[7]),
                "direction": int(parts[8]),
                "status": parts[9]
            }

            data_queue.put(values)

        except (ValueError, IndexError):
            continue

        except Exception:
            time.sleep(0.1)

        time.sleep(0.01)

# =============== DASHBOARD UPDATE ===============

def update_dashboard():

    while not data_queue.empty():
        values = data_queue.get()

        times.append(values["time"] / 1000)
        motor_temps.append(values["motor_temp"])
        ambient_temps.append(values["ambient_temp"])
        humidities.append(values["humidity"])
        vibrations.append(values["vibration"])
        distances.append(values["distance"])

        latest["motor"] = values["motor"]
        latest["speed"] = values["speed"]
        latest["direction"] = values["direction"]
        latest["status"] = values["status"]

        if logging_active and csv_writer:
            csv_writer.writerow([
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                values["time"],
                values["motor_temp"],
                values["ambient_temp"],
                values["humidity"],
                values["distance"],
                values["vibration"],
                "ON" if values["motor"] else "OFF",
                values["speed"],
                "REV" if values["direction"] else "FWD",
                values["status"]
            ])
            csv_file.flush()

    if times:

        mt = motor_temps[-1]
        at = ambient_temps[-1]
        rh = humidities[-1]
        vib = vibrations[-1]
        dist = distances[-1]

        sensor_vars["Motor Temperature"].set(
            f"{mt:.1f} °C" if mt != -999 else "ERROR"
        )

        sensor_vars["Ambient Temperature"].set(
            f"{at:.1f} °C" if math.isfinite(at) else "--"
        )

        sensor_vars["Humidity"].set(
            f"{rh:.1f} %" if math.isfinite(rh) else "--"
        )

        sensor_vars["Vibration"].set(
            f"{vib:.3f} g" if vib >= 0 else "--"
        )

        sensor_vars["Distance"].set(
            f"{dist:.1f} cm" if dist >= 0 else "--"
        )

        motor_status.set(
            "Motor: " + ("ON" if latest["motor"] else "OFF")
        )

        direction_status.set(
            "Direction: " +
            ("REV" if latest["direction"] else "FWD")
        )

        speed_status.set("PWM: " + str(latest["speed"]))

        alert = evaluate_alert({
            "motor_temp": mt,
            "vibration": vib,
            "distance": dist,
            "status": latest["status"]
        })

        alert_text.set(alert)

        if "CRITICAL" in alert or "ERROR" in alert:
            alert_label.config(fg="#dc2626")
        elif "WARNING" in alert:
            alert_label.config(fg="#d97706")
        else:
            alert_label.config(fg="#166534")

        x = list(range(len(times)))

        datasets = [
            (ax1, motor_temps, "Motor Temperature", "°C"),
            (ax2, ambient_temps, "Ambient Temperature", "°C"),
            (ax3, vibrations, "Vibration", "g"),
            (ax4, distances, "Distance", "cm")
        ]

        for ax, data, title, ylabel in datasets:
            ax.clear()

            y = list(data)

            if title == "Distance":
                y = [
                    v if v >= 0 else float("nan")
                    for v in y
                ]

            ax.plot(x, y, marker=".", linewidth=1.5)
            ax.set_title(title)
            ax.set_ylabel(ylabel)
            ax.set_xlabel("Recent samples")
            ax.grid(True)

        figure.tight_layout(pad=2)
        canvas.draw_idle()

    root.after(500, update_dashboard)

# =============== CLOSE APPLICATION ===============

def close_app():
    global running, arduino

    running = False

    # Request stop before closing the serial connection.
    send_command("STOP", show_error=False)

    stop_logging()

    with serial_lock:
        if arduino and arduino.is_open:
            arduino.close()

    root.destroy()

root.protocol("WM_DELETE_WINDOW", close_app)

threading.Thread(
    target=serial_reader,
    daemon=True
).start()

root.after(500, update_dashboard)
root.mainloop()