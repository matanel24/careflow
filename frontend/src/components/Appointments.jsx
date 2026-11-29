import { useEffect, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const DEFAULT_DOCTORS = ['ד"ר רפאל', 'ד"ר כהן', 'ד"ר לוי'];

export default function Appointments() {
  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Doctor schedule state (#48)
  const [selectedDoctor, setSelectedDoctor] = useState(DEFAULT_DOCTORS[0]);
  const [selectedDate, setSelectedDate] = useState("2026-11-25");
  const [availableSlots, setAvailableSlots] = useState([]);
  const [scheduleLoading, setScheduleLoading] = useState(false);
  const [scheduleError, setScheduleError] = useState(null);
  const [scheduleChecked, setScheduleChecked] = useState(false);

  useEffect(() => {
    fetch(`${API_URL}/appointments`)
      .then((res) => {
        if (!res.ok) throw new Error("Failed to load appointments");
        return res.json();
      })
      .then((data) => {
        setAppointments(data);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });
  }, []);

  const handleCheckSchedule = async (e) => {
    e.preventDefault();
    setScheduleLoading(true);
    setScheduleError(null);

    try {
      const params = new URLSearchParams({
        doctor_name: selectedDoctor,
        date: selectedDate,
      });
      const res = await fetch(`${API_URL}/appointments/schedule?${params}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "שגיאה בטעינת יומן רופא");
      setAvailableSlots(data.available_slots || []);
      setScheduleChecked(true);
    } catch (err) {
      setScheduleError(err.message);
    } finally {
      setScheduleLoading(false);
    }
  };

  if (loading) return <p>טוען תורים...</p>;
  if (error) return <p style={{ color: "red" }}>שגיאה: {error}</p>;

  return (
    <div dir="rtl">
      <section
        style={{
          marginBottom: "2rem",
          padding: "1.25rem",
          backgroundColor: "#ffffff",
          borderRadius: "10px",
          border: "1px solid #e5e7eb",
        }}
      >
        <h2 style={{ marginTop: 0 }}>יומן רופא — שעות פנויות</h2>
        <form
          onSubmit={handleCheckSchedule}
          style={{ display: "flex", gap: "1rem", flexWrap: "wrap", alignItems: "flex-end" }}
        >
          <div>
            <label style={{ display: "block", marginBottom: "0.3rem", fontWeight: "600" }}>
              בחר רופא
            </label>
            <select
              value={selectedDoctor}
              onChange={(e) => setSelectedDoctor(e.target.value)}
              style={{ padding: "0.5rem", borderRadius: "6px", border: "1px solid #d1d5db" }}
            >
              {DEFAULT_DOCTORS.map((doc) => (
                <option key={doc} value={doc}>
                  {doc}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label style={{ display: "block", marginBottom: "0.3rem", fontWeight: "600" }}>
              תאריך
            </label>
            <input
              type="date"
              required
              value={selectedDate}
              onChange={(e) => setSelectedDate(e.target.value)}
              style={{ padding: "0.5rem", borderRadius: "6px", border: "1px solid #d1d5db" }}
            />
          </div>

          <button
            type="submit"
            disabled={scheduleLoading}
            style={{
              padding: "0.55rem 1.2rem",
              borderRadius: "6px",
              border: "none",
              backgroundColor: "#2563eb",
              color: "#fff",
              fontWeight: "bold",
              cursor: "pointer",
            }}
          >
            {scheduleLoading ? "טוען..." : "הצג שעות פנויות"}
          </button>
        </form>

        {scheduleError && <p style={{ color: "red", marginTop: "0.75rem" }}>{scheduleError}</p>}

        {scheduleChecked && !scheduleLoading && (
          <div style={{ marginTop: "1rem" }}>
            <strong>שעות פנויות ל-{selectedDoctor} בתאריך {selectedDate}:</strong>
            {availableSlots.length === 0 ? (
              <p>אין שעות פנויות בתאריך זה.</p>
            ) : (
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginTop: "0.5rem" }}>
                {availableSlots.map((slot) => (
                  <span
                    key={slot}
                    style={{
                      padding: "0.4rem 0.8rem",
                      backgroundColor: "#dcfce7",
                      color: "#166534",
                      borderRadius: "6px",
                      fontWeight: "600",
                    }}
                  >
                    {slot}
                  </span>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      <h2>תורים קרובים</h2>
      {appointments.length === 0 ? (
        <p>אין תורים להצגה.</p>
      ) : (
        <table border="1" cellPadding="8" style={{ borderCollapse: "collapse", width: "100%" }}>
          <thead>
            <tr>
              <th>מטופל</th>
              <th>רופא</th>
              <th>התמחות</th>
              <th>מועד התור</th>
              <th>סטטוס</th>
            </tr>
          </thead>
          <tbody>
            {appointments.map((apt) => (
              <tr key={apt.id}>
                <td>{apt.patient_name}</td>
                <td>{apt.doctor_name}</td>
                <td>{apt.specialty}</td>
                <td>{new Date(apt.appointment_time).toLocaleString("he-IL")}</td>
                <td>{apt.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}