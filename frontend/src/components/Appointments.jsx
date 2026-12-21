import { useEffect, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const DOCTORS = [
  { name: 'ד"ר רפאל', specialty: "רפואת משפחה" },
  { name: 'ד"ר כהן', specialty: "אורטופדיה" },
  { name: 'ד"ר לוי', specialty: "עיניים" },
];

const CLINIC_SLOTS = [
  "09:00",
  "10:00",
  "11:00",
  "12:00",
  "13:00",
  "14:00",
  "15:00",
  "16:00",
];

// Bug fix: Israel is +02 in winter and +03 in summer, so the offset depends on the date
// (a fixed "+02" saved summer appointments one hour late).
const israelOffset = (isoDate) =>
  new Intl.DateTimeFormat("en-US", { timeZone: "Asia/Jerusalem", timeZoneName: "longOffset" })
    .formatToParts(new Date(`${isoDate}T12:00:00Z`))
    .find((part) => part.type === "timeZoneName")
    .value.replace("GMT", "") || "+00:00";

// Story #128: the doctor who treats the recommended specialty (unknown -> family medicine)
const doctorForSpecialty = (specialty) =>
  (DOCTORS.find((d) => d.specialty === specialty) || DOCTORS[0]).name;

export default function Appointments({ initialSpecialty }) {
  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Doctor schedule state (#48)
  const initialDoctor = initialSpecialty ? doctorForSpecialty(initialSpecialty) : DOCTORS[0].name;
  const [selectedDoctor, setSelectedDoctor] = useState(initialDoctor);
  const [selectedDate, setSelectedDate] = useState("2026-11-25");
  const [availableSlots, setAvailableSlots] = useState([]);
  const [scheduleLoading, setScheduleLoading] = useState(false);
  const [scheduleError, setScheduleError] = useState(null);
  const [scheduleChecked, setScheduleChecked] = useState(false);

  // Book appointment state (#47)
  const [patientName, setPatientName] = useState("");
  const [bookingDoctor, setBookingDoctor] = useState(initialDoctor);
  const [nextFreeSlots, setNextFreeSlots] = useState([]);
  const [bookingDate, setBookingDate] = useState("2026-11-25");
  const [bookingTime, setBookingTime] = useState("10:00");
  const [bookingSubmitting, setBookingSubmitting] = useState(false);
  const [bookingFeedback, setBookingFeedback] = useState(null);

  // Cancel & Check-in state (#50 / #183 / #52)
  const [cancellingId, setCancellingId] = useState(null);
  const [checkingInId, setCheckingInId] = useState(null);
  const [actionFeedback, setActionFeedback] = useState(null);

  // Block unavailable slots state (#51)
  const [blockDoctor, setBlockDoctor] = useState(initialDoctor);
  const [blockDate, setBlockDate] = useState("2026-11-25");
  const [blockSlotTime, setBlockSlotTime] = useState("13:00");
  const [blockReason, setBlockReason] = useState("");
  const [blockedSlots, setBlockedSlots] = useState([]);
  const [blockSubmitting, setBlockSubmitting] = useState(false);
  const [unblockingId, setUnblockingId] = useState(null);
  const [blockFeedback, setBlockFeedback] = useState(null);

  const loadAppointments = () => {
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
  };

  const loadBlockedSlots = async (doctor, date) => {
    try {
      const params = new URLSearchParams({ doctor_name: doctor, date });
      const res = await fetch(`${API_URL}/appointments/blocked-slots?${params}`);
      if (!res.ok) return;
      const data = await res.json();
      setBlockedSlots(Array.isArray(data) ? data : []);
    } catch {
      // ignore transient error
    }
  };

  useEffect(() => {
    loadAppointments();
  }, []);

  useEffect(() => {
    loadBlockedSlots(blockDoctor, blockDate);
  }, [blockDoctor, blockDate]);

  // #128: when opened from a recommendation, show the doctor's nearest free slots first
  useEffect(() => {
    if (!initialSpecialty) return;
    const params = new URLSearchParams({ doctor_name: initialDoctor, limit: "5" });
    fetch(`${API_URL}/appointments/next-free?${params}`)
      .then((res) => (res.ok ? res.json() : { slots: [] }))
      .then((data) => setNextFreeSlots(data.slots || []))
      .catch(() => setNextFreeSlots([]));
  }, [initialSpecialty, initialDoctor]);

  const chooseNextFreeSlot = (slot) => {
    setBookingDoctor(initialDoctor);
    setBookingDate(slot.date);
    setBookingTime(slot.time);
  };

  const fetchSchedule = async (doctor, date) => {
    setScheduleLoading(true);
    setScheduleError(null);

    try {
      const params = new URLSearchParams({ doctor_name: doctor, date });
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

  const handleCheckSchedule = (e) => {
    e.preventDefault();
    fetchSchedule(selectedDoctor, selectedDate);
  };

  const handleBookAppointment = async (e) => {
    e.preventDefault();
    setBookingSubmitting(true);
    setBookingFeedback(null);

    const doctorObj = DOCTORS.find((d) => d.name === bookingDoctor) || DOCTORS[0];
    const appointmentTime = `${bookingDate} ${bookingTime}:00${israelOffset(bookingDate)}`;

    try {
      const res = await fetch(`${API_URL}/appointments`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          patient_name: patientName,
          doctor_name: bookingDoctor,
          specialty: doctorObj.specialty,
          appointment_time: appointmentTime,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "שגיאה בקביעת התור");
      }

      setBookingFeedback({
        type: "success",
        text: `התור ל-${bookingDoctor} בתאריך ${bookingDate} בשעה ${bookingTime} נקבע בהצלחה!`,
      });
      setPatientName("");
      loadAppointments();
      if (scheduleChecked && selectedDoctor === bookingDoctor && selectedDate === bookingDate) {
        fetchSchedule(selectedDoctor, selectedDate);
      }
    } catch (err) {
      setBookingFeedback({ type: "error", text: err.message });
    } finally {
      setBookingSubmitting(false);
    }
  };

  const handleCheckInAppointment = async (apt) => {
    setCheckingInId(apt.id);
    setActionFeedback(null);

    try {
      const res = await fetch(`${API_URL}/appointments/${apt.id}/check-in`, {
        method: "PATCH",
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "שגיאה בביצוע צ'ק-אין");
      }

      setActionFeedback({
        type: "success",
        text: `המטופל ${apt.patient_name} סומן כמגיע (צ'ק-אין בוצע).`,
      });
      loadAppointments();
    } catch (err) {
      setActionFeedback({ type: "error", text: err.message });
    } finally {
      setCheckingInId(null);
    }
  };

  const handleCancelAppointment = async (apt) => {
    setCancellingId(apt.id);
    setActionFeedback(null);

    try {
      const res = await fetch(`${API_URL}/appointments/${apt.id}/cancel`, {
        method: "PATCH",
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "שגיאה בביטול התור");
      }

      setActionFeedback({
        type: "success",
        text: `התור של ${apt.patient_name} בוטל והשעה שוחררה ביומן.`,
      });
      loadAppointments();
      if (scheduleChecked) {
        fetchSchedule(selectedDoctor, selectedDate);
      }
    } catch (err) {
      setActionFeedback({ type: "error", text: err.message });
    } finally {
      setCancellingId(null);
    }
  };

  const handleBlockSlot = async (e) => {
    e.preventDefault();
    setBlockSubmitting(true);
    setBlockFeedback(null);

    try {
      const res = await fetch(`${API_URL}/appointments/block-slot`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          doctor_name: blockDoctor,
          date: blockDate,
          slot_time: blockSlotTime,
          reason: blockReason,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "שגיאה בחסימת השעה");
      }

      setBlockFeedback({
        type: "success",
        text: `השעה ${blockSlotTime} עבור ${blockDoctor} בתאריך ${blockDate} נחסמה בהצלחה.`,
      });
      setBlockReason("");
      await loadBlockedSlots(blockDoctor, blockDate);
      if (scheduleChecked && selectedDoctor === blockDoctor && selectedDate === blockDate) {
        fetchSchedule(selectedDoctor, selectedDate);
      }
    } catch (err) {
      setBlockFeedback({ type: "error", text: err.message });
    } finally {
      setBlockSubmitting(false);
    }
  };

  const handleUnblockSlot = async (slotId) => {
    setUnblockingId(slotId);
    setBlockFeedback(null);

    try {
      const res = await fetch(`${API_URL}/appointments/blocked-slots/${slotId}`, {
        method: "DELETE",
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "שגיאה בביטול החסימה");
      }

      setBlockFeedback({
        type: "success",
        text: "החסימה הוסרה והשעה חזרה להיות זמינה.",
      });
      await loadBlockedSlots(blockDoctor, blockDate);
      if (scheduleChecked && selectedDoctor === blockDoctor && selectedDate === blockDate) {
        fetchSchedule(selectedDoctor, selectedDate);
      }
    } catch (err) {
      setBlockFeedback({ type: "error", text: err.message });
    } finally {
      setUnblockingId(null);
    }
  };

  if (loading) return <p>טוען תורים...</p>;
  if (error) return <p style={{ color: "red" }}>שגיאה: {error}</p>;

  return (
    <div dir="rtl">
      {initialSpecialty && (
        <section
          style={{
            marginBottom: "1.5rem",
            padding: "1.25rem",
            backgroundColor: "#f0fdf4",
            borderRadius: "10px",
            border: "1px solid #86efac",
          }}
        >
          <h2 style={{ marginTop: 0 }}>
            התורים הקרובים ב{initialSpecialty} — {initialDoctor}
          </h2>
          {nextFreeSlots.length === 0 ? (
            <p>אין שעות פנויות בשבועיים הקרובים.</p>
          ) : (
            <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
              {nextFreeSlots.map((slot) => (
                <button
                  type="button"
                  key={`${slot.date} ${slot.time}`}
                  onClick={() => chooseNextFreeSlot(slot)}
                  style={{
                    padding: "0.4rem 0.8rem",
                    backgroundColor: "#dcfce7",
                    color: "#166534",
                    border: "1px solid #86efac",
                    borderRadius: "6px",
                    fontWeight: "600",
                    cursor: "pointer",
                  }}
                >
                  {new Date(`${slot.date}T00:00`).toLocaleDateString("he-IL")} {slot.time}
                </button>
              ))}
            </div>
          )}
          <p style={{ marginBottom: 0, fontSize: "0.9rem", color: "#4b5563" }}>
            לחיצה על שעה ממלאת אותה בטופס "קביעת תור חדש" למטה.
          </p>
        </section>
      )}
      <section
        style={{
          marginBottom: "1.5rem",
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
              {DOCTORS.map((doc) => (
                <option key={doc.name} value={doc.name}>
                  {doc.name} ({doc.specialty})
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
            <strong>שעות פנויות ל-{selectedDoctor} בתאריך {selectedDate} (לחץ לבחירה):</strong>
            {availableSlots.length === 0 ? (
              <p>אין שעות פנויות בתאריך זה.</p>
            ) : (
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginTop: "0.5rem" }}>
                {availableSlots.map((slot) => (
                  <button
                    type="button"
                    key={slot}
                    onClick={() => {
                      setBookingDoctor(selectedDoctor);
                      setBookingDate(selectedDate);
                      setBookingTime(slot);
                    }}
                    style={{
                      padding: "0.4rem 0.8rem",
                      backgroundColor: "#dcfce7",
                      color: "#166534",
                      border: "1px solid #86efac",
                      borderRadius: "6px",
                      fontWeight: "600",
                      cursor: "pointer",
                    }}
                  >
                    {slot}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      <section
        style={{
          marginBottom: "1.5rem",
          padding: "1.25rem",
          backgroundColor: "#ffffff",
          borderRadius: "10px",
          border: "1px solid #e5e7eb",
        }}
      >
        <h2 style={{ marginTop: 0 }}>חסימת שעות לא זמינות לרופא</h2>
        <form
          onSubmit={handleBlockSlot}
          style={{ display: "flex", gap: "1rem", flexWrap: "wrap", alignItems: "flex-end" }}
        >
          <div>
            <label style={{ display: "block", marginBottom: "0.3rem", fontWeight: "600" }}>
              רופא
            </label>
            <select
              value={blockDoctor}
              onChange={(e) => setBlockDoctor(e.target.value)}
              style={{ padding: "0.5rem", borderRadius: "6px", border: "1px solid #d1d5db" }}
            >
              {DOCTORS.map((doc) => (
                <option key={doc.name} value={doc.name}>
                  {doc.name} ({doc.specialty})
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
              value={blockDate}
              onChange={(e) => setBlockDate(e.target.value)}
              style={{ padding: "0.5rem", borderRadius: "6px", border: "1px solid #d1d5db" }}
            />
          </div>

          <div>
            <label style={{ display: "block", marginBottom: "0.3rem", fontWeight: "600" }}>
              שעה לחסימה
            </label>
            <select
              value={blockSlotTime}
              onChange={(e) => setBlockSlotTime(e.target.value)}
              style={{ padding: "0.5rem", borderRadius: "6px", border: "1px solid #d1d5db" }}
            >
              {CLINIC_SLOTS.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label style={{ display: "block", marginBottom: "0.3rem", fontWeight: "600" }}>
              סיבה (אופציונלי)
            </label>
            <input
              type="text"
              placeholder="ישיבת צוות / חופשה"
              value={blockReason}
              onChange={(e) => setBlockReason(e.target.value)}
              style={{ padding: "0.5rem", borderRadius: "6px", border: "1px solid #d1d5db" }}
            />
          </div>

          <button
            type="submit"
            disabled={blockSubmitting}
            style={{
              padding: "0.55rem 1.2rem",
              borderRadius: "6px",
              border: "none",
              backgroundColor: blockSubmitting ? "#fca5a5" : "#b91c1c",
              color: "#fff",
              fontWeight: "bold",
              cursor: blockSubmitting ? "not-allowed" : "pointer",
            }}
          >
            {blockSubmitting ? "חוסם..." : "חסום שעה"}
          </button>
        </form>

        {blockFeedback && (
          <div
            style={{
              marginTop: "1rem",
              padding: "0.75rem 1rem",
              borderRadius: "8px",
              backgroundColor: blockFeedback.type === "success" ? "#dcfce7" : "#fee2e2",
              color: blockFeedback.type === "success" ? "#166534" : "#991b1b",
              border: `1px solid ${blockFeedback.type === "success" ? "#86efac" : "#fca5a5"}`,
            }}
          >
            {blockFeedback.text}
          </div>
        )}

        <div style={{ marginTop: "1rem" }}>
          <strong>שעות חסומות עבור {blockDoctor} בתאריך {blockDate}:</strong>
          {blockedSlots.length === 0 ? (
            <p style={{ marginBottom: 0, color: "#4b5563" }}>אין שעות חסומות לתאריך זה.</p>
          ) : (
            <ul style={{ marginTop: "0.5rem", paddingRight: "1.25rem" }}>
              {blockedSlots.map((b) => (
                <li key={b.id} style={{ marginBottom: "0.4rem" }}>
                  <span>
                    <strong>{String(b.slot_time).slice(0, 5)}</strong>
                    {b.reason ? ` — ${b.reason}` : ""}
                  </span>{" "}
                  <button
                    type="button"
                    disabled={unblockingId === b.id}
                    onClick={() => handleUnblockSlot(b.id)}
                    style={{
                      marginRight: "0.5rem",
                      padding: "0.2rem 0.6rem",
                      borderRadius: "5px",
                      border: "1px solid #d1d5db",
                      backgroundColor: "#f3f4f6",
                      color: "#111827",
                      cursor: unblockingId === b.id ? "not-allowed" : "pointer",
                    }}
                  >
                    {unblockingId === b.id ? "משחרר..." : "בטל חסימה"}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      <section
        style={{
          marginBottom: "2rem",
          padding: "1.25rem",
          backgroundColor: "#ffffff",
          borderRadius: "10px",
          border: "1px solid #e5e7eb",
        }}
      >
        <h2 style={{ marginTop: 0 }}>קביעת תור חדש</h2>
        <form
          onSubmit={handleBookAppointment}
          style={{ display: "flex", gap: "1rem", flexWrap: "wrap", alignItems: "flex-end" }}
        >
          <div>
            <label style={{ display: "block", marginBottom: "0.3rem", fontWeight: "600" }}>
              שם המטופל
            </label>
            <input
              type="text"
              required
              placeholder="ישראל ישראלי"
              value={patientName}
              onChange={(e) => setPatientName(e.target.value)}
              style={{ padding: "0.5rem", borderRadius: "6px", border: "1px solid #d1d5db" }}
            />
          </div>

          <div>
            <label style={{ display: "block", marginBottom: "0.3rem", fontWeight: "600" }}>
              רופא
            </label>
            <select
              value={bookingDoctor}
              onChange={(e) => setBookingDoctor(e.target.value)}
              style={{ padding: "0.5rem", borderRadius: "6px", border: "1px solid #d1d5db" }}
            >
              {DOCTORS.map((doc) => (
                <option key={doc.name} value={doc.name}>
                  {doc.name} ({doc.specialty})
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
              value={bookingDate}
              onChange={(e) => setBookingDate(e.target.value)}
              style={{ padding: "0.5rem", borderRadius: "6px", border: "1px solid #d1d5db" }}
            />
          </div>

          <div>
            <label style={{ display: "block", marginBottom: "0.3rem", fontWeight: "600" }}>
              שעה
            </label>
            <input
              type="time"
              required
              value={bookingTime}
              onChange={(e) => setBookingTime(e.target.value)}
              style={{ padding: "0.5rem", borderRadius: "6px", border: "1px solid #d1d5db" }}
            />
          </div>

          <button
            type="submit"
            disabled={bookingSubmitting}
            style={{
              padding: "0.55rem 1.2rem",
              borderRadius: "6px",
              border: "none",
              backgroundColor: bookingSubmitting ? "#93c5fd" : "#16a34a",
              color: "#fff",
              fontWeight: "bold",
              cursor: bookingSubmitting ? "not-allowed" : "pointer",
            }}
          >
            {bookingSubmitting ? "קובע תור..." : "קבע תור"}
          </button>
        </form>

        {bookingFeedback && (
          <div
            style={{
              marginTop: "1rem",
              padding: "0.75rem 1rem",
              borderRadius: "8px",
              backgroundColor: bookingFeedback.type === "success" ? "#dcfce7" : "#fee2e2",
              color: bookingFeedback.type === "success" ? "#166534" : "#991b1b",
              border: `1px solid ${bookingFeedback.type === "success" ? "#86efac" : "#fca5a5"}`,
            }}
          >
            {bookingFeedback.text}
          </div>
        )}
      </section>

      <h2>תורים קרובים</h2>

      {actionFeedback && (
        <div
          style={{
            marginBottom: "1rem",
            padding: "0.75rem 1rem",
            borderRadius: "8px",
            backgroundColor: actionFeedback.type === "success" ? "#dcfce7" : "#fee2e2",
            color: actionFeedback.type === "success" ? "#166534" : "#991b1b",
            border: `1px solid ${actionFeedback.type === "success" ? "#86efac" : "#fca5a5"}`,
          }}
        >
          {actionFeedback.text}
        </div>
      )}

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
              <th>פעולות</th>
            </tr>
          </thead>
          <tbody>
            {appointments.map((apt) => {
              const isCancelling = cancellingId === apt.id;
              const isCheckingIn = checkingInId === apt.id;
              const isBusy = isCancelling || isCheckingIn;
              return (
                <tr key={apt.id}>
                  <td>{apt.patient_name}</td>
                  <td>{apt.doctor_name}</td>
                  <td>{apt.specialty}</td>
                  <td>{new Date(apt.appointment_time).toLocaleString("he-IL")}</td>
                  <td>{apt.status}</td>
                  <td>
                    {apt.status === "scheduled" ? (
                      <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleCheckInAppointment(apt)}
                          style={{
                            padding: "0.35rem 0.75rem",
                            borderRadius: "6px",
                            border: "1px solid #86efac",
                            backgroundColor: isCheckingIn ? "#dcfce7" : "#15803d",
                            color: "#fff",
                            fontWeight: "600",
                            cursor: isBusy ? "not-allowed" : "pointer",
                          }}
                        >
                          {isCheckingIn ? "מבצע צ'ק-אין..." : "צ'ק-אין"}
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleCancelAppointment(apt)}
                          style={{
                            padding: "0.35rem 0.75rem",
                            borderRadius: "6px",
                            border: "1px solid #fca5a5",
                            backgroundColor: isCancelling ? "#fee2e2" : "#dc2626",
                            color: "#fff",
                            fontWeight: "600",
                            cursor: isBusy ? "not-allowed" : "pointer",
                          }}
                        >
                          {isCancelling ? "מבטל..." : "ביטול תור"}
                        </button>
                      </div>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}
