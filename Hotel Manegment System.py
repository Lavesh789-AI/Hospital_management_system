import csv
import json
import os
from datetime import datetime
from collections import defaultdict, deque


#File paths
AUDIT_LOG = "audit.log"
BACKUP_FILE = "patients_backup.json"
PATIENT_CSV = "patients.csv"

#File handling
def create_default_patients_csv():
    if os.path.exists(PATIENT_CSV):
        return
    print("patients.csv not found — creating default file...")

    data = [
        {"id": 101, "name": "Lavesh", "diagnosis": "Diabetes", "medications": "Metformin|Insulin"},
        {"id": 102, "name": "Harsh", "diagnosis": "Hypertension", "medications": "Lisinopril"},
        {"id": 103, "name": "Om", "diagnosis": "Asthma", "medications": "Albuterol"},
        {"id": 104, "name": "Harshit", "diagnosis": "Anxiety", "medications": "Sertraline"},
    ]

    with open(PATIENT_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "name", "diagnosis", "medications"])
        writer.writeheader()
        writer.writerows(data)

    print("Default patients.csv created.")

patients = {}  
appointments = []  
rollback_queue = deque(maxlen=3)

#Function
def log_action(action: str):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"{timestamp} - {action}"

    with open(AUDIT_LOG, "a") as log:
        log.write(entry + "\n")

    rollback_queue.append(entry)


def load_patients():
    """Load patient records from patients.csv at startup."""
    try:
        with open(PATIENT_CSV, newline="") as file:
            reader = csv.DictReader(file)
            for row in reader:
                pid = int(row["id"])
                patients[pid] = {
                    "name": row["name"],
                    "diagnosis": row["diagnosis"],
                    "medications": row["medications"].split("|"),
                }
        log_action("Loaded patient records from CSV")
    except FileNotFoundError:
        print("patients.csv missing, creating default.")
        log_action("Failed loading patient CSV — file missing.")


def backup_records():
    try:
        with open(BACKUP_FILE, "w") as f:
            json.dump(patients, f, indent=4)
        log_action("Backup created successfully.")
    except Exception as e:
        log_action(f"Backup failed: {str(e)}")


def load_backup():
    try:
        with open(BACKUP_FILE) as f:
            backup_data = json.load(f)
        patients.update(backup_data)
        log_action("Backup file loaded successfully.")
    except json.JSONDecodeError:
        log_action("Backup file corrupted — load skipped.")
    except FileNotFoundError:
        log_action("Backup file missing.")


#APPOINTMENT MANAGEMENT

def appointment_conflicts(date, time, doctor):
    for appt in appointments:
        if appt[0] == date and appt[1] == time and appt[2] == doctor:
            return True
    return False


def schedule_appointment(date, time, doctor, patient_id):
    if patient_id not in patients:
        log_action(f"Failed to schedule — missing patient ID {patient_id}")
        raise ValueError("Patient ID does not exist.")
    if appointment_conflicts(date, time, doctor):
        log_action(f"Failed to schedule — time conflict for Dr. {doctor}")
        raise ValueError("Appointment conflict.")

    appt = (date, time, doctor, patient_id)
    appointments.append(appt)
    log_action(f"Appointment scheduled: {appt}")
    return appt


def cancel_appointment(patient_id, date, time):
    for appt in appointments:
        if appt[3] == patient_id and appt[0] == date and appt[1] == time:
            appointments.remove(appt)
            log_action(f"Appointment canceled for ID {patient_id}")
            return True
    log_action(f"Failed to cancel — no appointment for ID {patient_id}")
    return False


#REPORT GENERATION
def generate_treatment_report():
    report = defaultdict(list)
    for pid, info in patients.items():
        report[info["diagnosis"]].append({"id": pid, "name": info["name"]})

    log_action("Generated treatment report.")
    return dict(report)


#ROLLBACK SYSTEM
def parse_log_entry(entry: str):
    action = entry.split(" - ", 1)[1]

    if "Appointment scheduled:" in action:
        raw = action.replace("Appointment scheduled: ", "")
        return ("undo_appointment_add", eval(raw))

    if "Appointment canceled for ID" in action:
        pid = int(action.split()[-1])
        return ("undo_appointment_cancel", pid)

    return ("noop", None)


def undo_last_action(entry: str):
    action_type, payload = parse_log_entry(entry)

    if action_type == "undo_appointment_add":
        if payload in appointments:
            appointments.remove(payload)
            log_action(f"Rollback: removed appointment {payload}")

    elif action_type == "undo_appointment_cancel":
        # Cannot fully auto-restore without historical state
        pid = payload
        log_action(f"Rollback (skipped): cannot auto-restore appointment for {pid}")


def rollback_last_three_actions():
    if not rollback_queue:
        print("No actions to rollback.")
        return

    actions_to_rollback = list(rollback_queue)[-3:]

    log_action("Rollback initiated.")

    for entry in reversed(actions_to_rollback):
        undo_last_action(entry)

    log_action("Rollback completed.")


#SYSTEM STARTUP
def startup():
    create_default_patients_csv()   
    load_patients()
    load_backup()
    log_action("System initialized.")


if __name__ == "__main__":
    startup()

    try:
        schedule_appointment("2025-01-10", "09:00", "Dr. Rathi", 101)
        schedule_appointment("2025-01-10", "10:00", "Dr. Hood", 102)
        cancel_appointment(101, "2025-01-10", "09:00")

        backup_records()

        print(generate_treatment_report())

        rollback_last_three_actions()

    except Exception as e:
        print("Error:", e)

